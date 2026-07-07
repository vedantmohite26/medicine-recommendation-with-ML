import os
import re
import json
import pandas as pd # type: ignore
import joblib # type: ignore

from sklearn.model_selection import train_test_split # type: ignore
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier # type: ignore
from sklearn.linear_model import LogisticRegression # type: ignore
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score # type: ignore

# Symptoms we use for features (10 columns)
AVAILABLE_SYMPTOMS = [
    "Fever", "Headache", "Cough", "Pain", "Nausea",
    "Fatigue", "Rash", "Body Pain", "Sore Throat", "Inflammation"
]

# Disease keywords for extraction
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

def extract_primary_disease(text):
    if not text or text.strip() == "N/A":
        return None
    text_lower = text.lower()
    for keyword in DISEASE_KEYWORDS:
        if keyword in text_lower:
            return keyword.title()
    return None

def parse_symptoms(symptoms_str):
    if not symptoms_str or symptoms_str.strip() == "N/A":
        return []
    return [s.strip() for s in symptoms_str.split(",") if s.strip() and s.strip() != "N/A"]

def train_models():
    print("Loading pristine_medicines_database.csv...")
    csv_path = os.path.join(os.path.dirname(__file__), "..", "pristine_medicines_database.csv")
    df = pd.read_csv(csv_path, dtype=str).fillna("")

    # Prepare dataset
    print("Extracting features (X) and labels (y)...")
    dataset = []
    
    for idx, row in df.iterrows():
        symptoms = parse_symptoms(row.get("Common_Symptoms", ""))
        disease = extract_primary_disease(row.get("Disease_Treated", ""))
        
        # We need both symptoms and a disease to train
        if not symptoms or not disease:
            continue
            
        feature_vector = {symp: 0 for symp in AVAILABLE_SYMPTOMS}
        symps_lower = [s.lower() for s in symptoms]
        # Match current symptoms to AVAILABLE_SYMPTOMS
        valid_symptoms_count = 0
        for known_symp in AVAILABLE_SYMPTOMS:
            if known_symp.lower() in symps_lower:
                feature_vector[known_symp] = 1
                valid_symptoms_count += 1 # type: ignore
                
        if valid_symptoms_count > 0:
            dataset.append({**feature_vector, "label": disease})

    data_df = pd.DataFrame(dataset)
    print(f"Total valid samples for ML: {len(data_df)}")
    
    # Filter classes with fewer than 5 samples so stratified split works
    class_counts = data_df["label"].value_counts()
    valid_classes = class_counts[class_counts >= 5].index
    data_df = data_df[data_df["label"].isin(valid_classes)]
    
    print(f"Samples after class-frequency filtering: {len(data_df)}")

    X = data_df[AVAILABLE_SYMPTOMS]
    y = data_df["label"]

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    print(f"Training on {len(X_train)} samples, testing on {len(X_test)} samples.")
    print("---")

    models = {
        "Random Forest": RandomForestClassifier(n_estimators=100, random_state=42),
        "Logistic Regression": LogisticRegression(max_iter=1000, random_state=42),
        "Gradient Boosting": GradientBoostingClassifier(n_estimators=50, random_state=42)
    }

    metrics_result = []
    best_f1 = -1
    best_model_name = ""
    best_model = None

    for name, model in models.items():
        print(f"Training {name}...")
        model.fit(X_train, y_train)
        y_pred = model.predict(X_test)
        
        # Weighted average because of multiclass (class imbalance setup)
        acc = accuracy_score(y_test, y_pred)
        prec = precision_score(y_test, y_pred, average='weighted', zero_division=0)
        rec = recall_score(y_test, y_pred, average='weighted', zero_division=0)
        f1 = f1_score(y_test, y_pred, average='weighted', zero_division=0)
        
        # Format as percentages
        model_metrics = {
            "name": name,
            "accuracy": f"{acc * 100:.2f}%",
            "precision": f"{prec * 100:.2f}%",
            "recall": f"{rec * 100:.2f}%",
            "f1_score": f"{f1 * 100:.2f}%"
        }
        
        print(f"{name} -> Accuracy: {acc*100:.1f}%, Precision: {prec*100:.1f}%, Recall: {rec*100:.1f}%, F1: {f1*100:.1f}%")
        metrics_result.append(model_metrics)
        
        if f1 > best_f1:
            best_f1 = f1
            best_model_name = name
            best_model = model

    print("---")
    print(f"Best model based on F1-Score: {best_model_name}")

    # Save metrics
    with open("ml_metrics.json", "w") as f:
        json.dump(metrics_result, f, indent=4)
        print("Saved ml_metrics.json")
        
    # Save the model
    joblib.dump(best_model, "disease_model.pkl")
    print("Saved disease_model.pkl")


if __name__ == "__main__":
    train_models()
