"""
Medicine Recommendation Engine.
Core logic: symptom matching, scoring, profile filtering, disease search.
Queries MongoDB Atlas for medicine recommendations.
"""

from db import get_medicines_collection # type: ignore
from rapidfuzz import fuzz # type: ignore
import joblib # type: ignore
import json
import os

MODEL_PATH = os.path.join(os.path.dirname(__file__), "disease_model.pkl")
METRICS_PATH = os.path.join(os.path.dirname(__file__), "ml_metrics.json")

try:
    disease_model = joblib.load(MODEL_PATH)
except Exception:
    disease_model = None

try:
    with open(METRICS_PATH, "r") as f:
        ml_metrics = json.load(f)
except Exception:
    ml_metrics = []


# All 10 symptoms available in the dataset
AVAILABLE_SYMPTOMS = [
    "Fever", "Headache", "Cough", "Pain", "Nausea",
    "Fatigue", "Rash", "Body Pain", "Sore Throat", "Inflammation"
]

# Age group normalization
AGE_GROUP_MAP = {
    "child": ["Pediatric", "Adults, Pediatric", "Adults, Pediatric, Geriatric", "Pediatric, Geriatric"],
    "adult": ["Adults", "Adults, Pediatric", "Adults, Pediatric, Geriatric", "General"],
    "elderly": ["Geriatric", "Pediatric, Geriatric", "Adults, Pediatric, Geriatric", "General"],
    "general": ["General", "Adults", "Adults, Pediatric", "Adults, Pediatric, Geriatric",
                 "Pediatric", "Geriatric", "Pediatric, Geriatric"],
}


def recommend_by_symptoms(symptoms, age_group="general", conditions=None, weight="", gender="", page=1, per_page=20):
    """
    Find medicines matching the given symptoms.
    
    Args:
        symptoms: list of symptom strings (e.g., ["Fever", "Headache"])
        age_group: "child", "adult", "elderly", or "general"
        conditions: list of pre-existing conditions to check warnings against
        weight: string patient weight
        gender: string patient gender
        page: pagination page number
        per_page: results per page
    
    Returns:
        dict with results, total count, and metadata
    """
    collection = get_medicines_collection()

    if not symptoms:
        return {"results": [], "total": 0, "message": "No symptoms provided"}

    # Normalize symptom names
    symptoms = [s.strip().title() for s in symptoms]

    # Query: find medicines that match ANY of the symptoms
    query = {"common_symptoms": {"$in": symptoms}}

    # Age group filter
    age_key = age_group.lower() if age_group else "general"
    valid_age_groups = AGE_GROUP_MAP.get(age_key, AGE_GROUP_MAP["general"])
    query["age_group"] = {"$in": valid_age_groups}

    # Get total count
    total = collection.count_documents(query)

    # Fetch medicines
    skip = (page - 1) * per_page
    medicines = list(
        collection.find(query, {"_id": 0, "disease_treated_raw": 0, "side_effects_raw": 0})
        .skip(skip)
        .limit(per_page * 3)  # Fetch extra for scoring/sorting
    )

    # Score each medicine
    scored = []
    for med in medicines:
        med_symptoms = med.get("common_symptoms", [])
        matched = [s for s in symptoms if s in med_symptoms]
        symptom_ratio = len(matched) / len(symptoms) if len(symptoms) > 0 else 0
        base_score = symptom_ratio * 70.0

        # Context Match: 0 to 30 points based on text similarity of the indication to the user's symptoms
        indication = med.get("indication", "")
        context_score = 0.0
        if indication and symptoms:
            query_str = " ".join(symptoms).lower()
            # fuzzy match the symptoms against the indication text
            sim = fuzz.token_set_ratio(query_str, indication.lower())
            context_score = (sim / 100.0) * 30.0
            
        match_score = base_score + context_score
        if match_score > 98.9:
            match_score = 98.9  # Cap slightly below 100 for realism

        # Check condition warnings
        warnings = []
        if conditions:
            med_warnings = med.get("conditions_warnings", [])
            for cond in conditions:
                for warn in med_warnings:
                    if cond.lower() in warn.lower(): # type: ignore
                        warnings.append(f"Caution: {warn} (you indicated {cond})")

        # Check gender logic
        if gender:
            g_notes = med.get("gender_notes", "N/A")
            if g_notes and g_notes != "N/A" and g_notes != "General/Unspecified":
                warnings.append(f"Gender Precaution: {g_notes}")

        scored.append({
            **med,
            "match_score": round(match_score, 1), # type: ignore
            "matched_symptoms": matched,
            "warnings": warnings,
        })

    # Sort by match score (descending), then by name
    scored.sort(key=lambda x: (-x["match_score"], x.get("name", "")))

    # Predict diseases using the ML model
    predicted_diseases = []
    if disease_model and symptoms:
        feature_vector = []
        symps_lower = [s.lower() for s in symptoms]
        for known_symp in AVAILABLE_SYMPTOMS:
            if known_symp.lower() in symps_lower:
                feature_vector.append(1)
            else:
                feature_vector.append(0)
        
        try:
            pred = disease_model.predict([feature_vector])[0]
            predicted_diseases = [pred]
        except Exception:
            predicted_diseases = []

    # Paginate
    results = scored[:per_page] # type: ignore

    return {
        "results": results,
        "total": total,
        "page": page,
        "per_page": per_page,
        "symptoms_searched": symptoms,
        "predicted_diseases": predicted_diseases,
        "ml_metrics": ml_metrics,
    }


def search_by_disease(keyword, age_group="general", weight="", gender="", page=1, per_page=20):
    """
    Search medicines by disease keyword.
    
    Args:
        keyword: disease name or keyword (e.g., "diabetes", "arthritis")
        age_group: age group filter
        weight: patient weight
        gender: patient gender
        page: pagination
        per_page: results per page
    
    Returns:
        dict with matched medicines
    """
    collection = get_medicines_collection()

    if not keyword or len(keyword.strip()) < 2:
        return {"results": [], "total": 0, "message": "Keyword too short"}

    keyword = keyword.strip().lower()

    # Search in disease_keywords array
    query = {"disease_keywords": keyword}

    # Also try partial/fuzzy match on the keywords
    # First try exact match on disease_keywords
    total = collection.count_documents(query)

    if total == 0:
        # Fallback: regex search on disease_keywords
        query = {"disease_keywords": {"$regex": keyword, "$options": "i"}}
        total = collection.count_documents(query)

    if total == 0:
        # Final fallback: search in indication text
        query = {"indication": {"$regex": keyword, "$options": "i"}}
        total = collection.count_documents(query)

    # Age group filter
    age_key = age_group.lower() if age_group else "general"
    valid_age_groups = AGE_GROUP_MAP.get(age_key, AGE_GROUP_MAP["general"])
    query["age_group"] = {"$in": valid_age_groups} # type: ignore
    total = collection.count_documents(query)

    skip = (page - 1) * per_page
    medicines = list(
        collection.find(query, {"_id": 0, "disease_treated_raw": 0, "side_effects_raw": 0})
        .skip(skip)
        .limit(per_page)
    )

    # Add warnings for weight and gender if provided
    for med in medicines:
        warnings = []
        if weight:
            w_range = med.get("weight_range", "N/A")
            if w_range and w_range != "N/A":
                warnings.append(f"Weight Precaution: This medicine has specific weight dosing: '{w_range}'. You entered {weight}kg.")
        if gender:
            g_notes = med.get("gender_notes", "N/A")
            if g_notes and g_notes != "N/A" and g_notes != "General/Unspecified":
                warnings.append(f"Gender Precaution: {g_notes}")
        med["warnings"] = warnings

    return {
        "results": medicines,
        "total": total,
        "page": page,
        "per_page": per_page,
        "keyword_searched": keyword,
    }


def get_medicine_detail(medicine_id):
    """Get full details for a specific medicine by ID."""
    collection = get_medicines_collection()
    med = collection.find_one(
        {"medicine_id": medicine_id},
        {"_id": 0}
    )
    if not med:
        return None
    return med


def get_stats():
    """Get database statistics."""
    collection = get_medicines_collection()
    total = collection.count_documents({})
    with_symptoms = collection.count_documents({"common_symptoms": {"$ne": []}})
    with_keywords = collection.count_documents({"disease_keywords": {"$ne": []}})

    # Get unique medicine types
    types = collection.distinct("medicine_type")
    types = [t for t in types if t and t != "N/A"]

    return {
        "total_medicines": total,
        "with_symptoms": with_symptoms,
        "with_disease_keywords": with_keywords,
        "unique_drug_classes": len(types),
        "available_symptoms": AVAILABLE_SYMPTOMS,
    }


def get_available_symptoms():
    """Return the list of available symptoms."""
    return AVAILABLE_SYMPTOMS
