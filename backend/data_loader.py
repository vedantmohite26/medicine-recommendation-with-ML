"""
CSV → MongoDB Atlas migration script.
Reads pristine_medicines_database.csv, cleans it, and inserts into MongoDB.
Run once: python data_loader.py
"""

import os
import re
import pandas as pd
from db import get_medicines_collection, ping


# ---------------------------------------------------------------------------
# Keyword extraction from Disease_Treated text
# ---------------------------------------------------------------------------

# Common medical condition keywords to extract
DISEASE_KEYWORDS = [
    "hypertension", "diabetes", "arthritis", "rheumatoid", "osteoarthritis",
    "asthma", "copd", "bronchitis", "pneumonia", "influenza", "flu",
    "infection", "bacterial", "fungal", "viral", "urinary tract",
    "depression", "anxiety", "bipolar", "schizophrenia", "insomnia",
    "epilepsy", "seizure", "migraine", "headache", "pain",
    "cancer", "tumor", "leukemia", "lymphoma", "melanoma",
    "heart failure", "angina", "atrial fibrillation", "arrhythmia",
    "cholesterol", "hyperlipidemia", "triglyceride",
    "thyroid", "hypothyroidism", "hyperthyroidism",
    "allergy", "allergic", "rhinitis", "sinusitis",
    "eczema", "psoriasis", "dermatitis", "acne", "rash",
    "gout", "osteoporosis", "fibromyalgia",
    "ulcer", "gastric", "heartburn", "acid reflux", "gerd",
    "constipation", "diarrhea", "nausea", "vomiting",
    "malaria", "tuberculosis", "hiv", "hepatitis",
    "anemia", "blood clot", "thrombosis", "embolism",
    "kidney", "renal", "liver", "hepatic",
    "glaucoma", "cataract", "conjunctivitis",
    "obesity", "weight loss", "smoking cessation",
    "parkinson", "alzheimer", "dementia", "multiple sclerosis",
    "crohn", "colitis", "ibs", "irritable bowel",
    "prostate", "benign prostatic", "erectile dysfunction",
    "menopause", "contraception", "pregnancy", "fertility",
    "burns", "wound", "antiseptic", "disinfectant",
    "cold", "cough", "fever", "sore throat", "congestion",
    "sunscreen", "sunburn", "moisturizer",
]


def extract_disease_keywords(text):
    """Extract known disease keywords from the Disease_Treated text."""
    if not text or text.strip() == "N/A":
        return []
    text_lower = text.lower()
    found = []
    for keyword in DISEASE_KEYWORDS:
        if keyword in text_lower:
            found.append(keyword)
    return list(set(found))


def extract_short_indication(text):
    """Try to extract a short usable indication from the FDA text."""
    if not text or text.strip() == "N/A":
        return "General use"
    text = text.strip()

    # Try to grab text after "indicated for" or "for the treatment of"
    patterns = [
        r"indicated\s+(?:for|as)\s+(?:the\s+)?(?:treatment\s+of\s+)?(.{10,120}?)(?:\.|,\s*(?:and|including)|\d)",
        r"for\s+the\s+(?:treatment|relief|management|prevention)\s+of\s+(.{10,120}?)(?:\.|,\s*(?:and|including)|\d)",
        r"(?:treats?|relieves?|prevents?)\s+(.{5,100}?)(?:\.|$)",
        r"(?:Uses?\s+)(.{5,120}?)(?:\.|$)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            result = match.group(1).strip()
            # Clean up
            result = re.sub(r"\s+", " ", result)
            if len(result) > 120:
                result = result[:117] + "..."  # type: ignore
            return result.capitalize()

    # Fallback: first 100 chars
    short = text[:100].strip()
    if len(text) > 100:
        short += "..."
    return short


def parse_symptoms(symptoms_str):
    """Parse Common_Symptoms column into a clean list."""
    if not symptoms_str or symptoms_str.strip() == "N/A":
        return []
    return [s.strip() for s in symptoms_str.split(",") if s.strip() and s.strip() != "N/A"]


def parse_list(data_str):
    """Parse comma-separated strings into a clean list."""
    if not data_str or data_str.strip() in ("N/A", ""):
        return []
    return [c.strip() for c in data_str.split(",") if c.strip() and c.strip() != "N/A"]


def clean_text(text):
    """Clean up a text field — remove excessive whitespace."""
    if not text or text.strip() == "N/A":
        return ""
    return re.sub(r"\s+", " ", text.strip())


def extract_dosage_short(text):
    """Extract a shorter dosage summary."""
    if not text or text.strip() == "N/A":
        return "See label for dosage"
    text = text.strip()
    # Try to find the first sentence or the first 200 chars
    sentences = re.split(r"(?<=[.!])\s+", text)
    if sentences:
        first = sentences[0]
        if len(first) > 200:
            first = first[:197] + "..."  # type: ignore
        return first
    return text[:200] + ("..." if len(text) > 200 else "")  # type: ignore


# ---------------------------------------------------------------------------
# Main migration
# ---------------------------------------------------------------------------

def load_csv_to_mongo():
    """Load the CSV into MongoDB Atlas."""
    csv_path = os.path.join(os.path.dirname(__file__), "..", "data", "pristine_medicines_database.csv")
    if not os.path.exists(csv_path):
        csv_path = os.path.join(os.path.dirname(__file__), "data", "pristine_medicines_database.csv")
    if not os.path.exists(csv_path):
        print("ERROR: pristine_medicines_database.csv not found!")
        return False

    print("Testing MongoDB connection...")
    if not ping():
        print("ERROR: Cannot connect to MongoDB Atlas. Check your .env MONGO_URI.")
        return False
    print("Connected to MongoDB Atlas!")

    print(f"Reading CSV from: {csv_path}")
    df = pd.read_csv(csv_path, dtype=str).fillna("")

    print(f"Loaded {len(df)} rows. Processing...")

    collection = get_medicines_collection()

    # Drop existing data (idempotent re-run)
    collection.drop()
    print("Cleared existing medicines collection.")

    documents = []
    for idx, row in df.iterrows():
        symptoms = parse_list(row.get("Common_Symptoms", ""))
        disease_keywords = extract_disease_keywords(row.get("Disease_Treated", ""))
        conditions_warnings = parse_list(row.get("Previous_Conditions_Warnings", ""))
        drug_interactions = parse_list(row.get("Drug_Interactions", ""))

        doc = {
            "medicine_id": row.get("Medicine_ID", ""),
            "name": clean_text(row.get("Medicine_Name", "")),
            "brand_name": clean_text(row.get("Brand_Names", "")),
            "disease_treated_raw": row.get("Disease_Treated", "")[:500],
            "indication": extract_short_indication(row.get("Disease_Treated", "")),
            "disease_keywords": disease_keywords,
            "dosage_raw": row.get("Dosage", "")[:500],
            "dosage_short": extract_dosage_short(row.get("Dosage", "")),
            "medicine_type": clean_text(row.get("Medicine_Type", "")),
            "side_effects_raw": row.get("Side_Effects", "")[:500],
            "age_group": clean_text(row.get("Age_Group", "")),
            "weight_range": clean_text(row.get("Weight_Range", "")),
            "gender_notes": clean_text(row.get("Gender_Notes", "")),
            "conditions_warnings": conditions_warnings,
            "drug_interactions": drug_interactions,
            "common_symptoms": symptoms,
        }
        documents.append(doc)

        if len(documents) >= 2000:
            collection.insert_many(documents)
            print(f"  Inserted {idx + 1} documents...")
            documents = []

    # Insert remaining
    if documents:
        collection.insert_many(documents)

    total = collection.count_documents({})
    print(f"\nDone! Inserted {total} medicines into MongoDB Atlas.")

    # Create indexes for fast queries
    print("Creating indexes...")
    collection.create_index("common_symptoms")
    collection.create_index("disease_keywords")
    collection.create_index("name")
    collection.create_index("medicine_type")
    collection.create_index("age_group")
    collection.create_index("drug_interactions")
    print("Indexes created!")

    # Print summary stats
    with_symptoms = collection.count_documents({"common_symptoms": {"$ne": []}})
    with_keywords = collection.count_documents({"disease_keywords": {"$ne": []}})
    print(f"\nStats:")
    print(f"  Total medicines: {total}")
    print(f"  With symptoms:   {with_symptoms}")
    print(f"  With keywords:   {with_keywords}")

    return True


if __name__ == "__main__":
    load_csv_to_mongo()
