import pandas as pd
import requests
import json
import os
import random
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_API_URL = os.getenv("GROQ_API_URL")

def verify_record(med_name, side_effects, warnings, symptoms):
    """Use Groq to verify medical accuracy of a record."""
    prompt = f"""
    You are a medical verification officer. Evaluate the following medicine data for accuracy and professionalism.
    Medicine: {med_name}
    Side Effects: {side_effects}
    Warnings: {warnings}
    Symptoms: {symptoms}

    Rate the accuracy of this information from 1 to 10. 
    1 = Grossly incorrect or hallucinated.
    5 = Vague but safe (e.g., 'Consult doctor' placeholders).
    10 = Accurate, professional, and consistent with FDA labels.

    Return ONLY a JSON object with:
    - score: integer 1-10
    - justification: brief sentence explaining the score.
    """
    
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "response_format": {"type": "json_object"}
    }
    
    try:
        resp = requests.post(GROQ_API_URL, headers=headers, json=payload, timeout=30)
        if resp.status_code == 200:
            result = resp.json()
            content = result['choices'][0]['message']['content']
            return json.loads(content)
    except Exception as e:
        print(f"  Verification Error for {med_name}: {e}")
    return {"score": 0, "justification": "API Error"}

def run_verification(sample_size=20):
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.normpath(os.path.join(script_dir, '..', 'data', 'pristine_medicines_database.csv'))
    
    if not os.path.exists(csv_path):
        print(f"CSV not found at {csv_path}")
        return

    df = pd.read_csv(csv_path, dtype=str)
    # Filter for non-empty side effects
    df_valid = df[df['Side_Effects'].notna() & (df['Side_Effects'] != "N/A")]
    
    if len(df_valid) < sample_size:
        sample_size = len(df_valid)
        
    sample = df_valid.sample(sample_size)
    
    print(f"Verifying {sample_size} records...")
    
    scores = []
    for idx, row in sample.iterrows():
        med_name = row['Medicine_Name']
        print(f"Verifying: {med_name}")
        
        result = verify_record(
            med_name, 
            row['Side_Effects'], 
            row['Previous_Conditions_Warnings'], 
            row['Common_Symptoms']
        )
        
        score = result.get('score', 0)
        scores.append(score)
        print(f"  Score: {score}/10 - {result.get('justification')}")
        
    if scores:
        avg_score = sum(scores) / len(scores)
        print(f"\nFinal Verification Results:")
        print(f"Sample Size: {len(scores)}")
        print(f"Average Accuracy Score: {avg_score:.2f}/10")
        
        if avg_score >= 8.0:
            print("PASS: Dataset meets quality threshold.")
        else:
            print("FAIL: Dataset quality is below threshold. Further enrichment required.")

if __name__ == "__main__":
    run_verification(20) # Smaller sample for quick check
