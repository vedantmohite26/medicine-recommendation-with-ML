import pandas as pd
import requests
import json
import os
import time
import re
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_API_URL = os.getenv("GROQ_API_URL")
def clean_med_name(name):
    """Clean medicine name for better API matching."""
    # Remove percentages (e.g., 0.13%)
    name = re.sub(r'\d+(\.\d+)?%', '', name)
    # Remove parentheticals (e.g., (To Deliver))
    name = re.sub(r'\(.*?\)', '', name)
    # Remove common prefixes/suffixes
    name = name.replace('Solution', '').replace('Rinse', '').replace('Cream', '').replace('Ointment', '')
    # Strip special chars and whitespace
    name = re.sub(r'[^a-zA-Z0-9\s-]', '', name)
    return name.strip()

def fetch_fda_full_text(med_name):
    """Fetch full label data from FDA for a given medicine name."""
    cleaned = clean_med_name(med_name)
    # Try brand name first, then generic name as fallback
    search_queries = [
        f'openfda.brand_name:"{cleaned}"',
        f'openfda.generic_name:"{cleaned}"',
        f'"{cleaned}"' # general search
    ]
    
    for query in search_queries:
        try:
            url = f"https://api.fda.gov/drug/label.json?search={query}&limit=1"
            resp = requests.get(url, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                results = data.get('results', [])
                if results:
                    doc = results[0]
                    sections = {
                        "indications": doc.get('indications_and_usage', []),
                        "warnings": doc.get('warnings', []),
                        "adverse_reactions": doc.get('adverse_reactions', []),
                        "contraindications": doc.get('contraindications', []),
                        "drug_interactions": doc.get('drug_interactions', []),
                        "dosage": doc.get('dosage_and_administration', [])
                    }
                    return sections
        except Exception as e:
            print(f"  FDA Fetch Error for {query}: {e}")
    return None

def groq_enrich(med_name, fda_data):
    """Use Groq to structure the raw FDA data into clean fields."""
    if not fda_data:
        return None
    
    prompt = f"""
    You are a medical data expert. Analyze the following raw FDA label data for the medicine '{med_name}' and extract high-quality, professional information.
    Return ONLY a JSON object with these keys:
    - Side_Effects: Concise list of common adverse reactions.
    - Previous_Conditions_Warnings: Critical warnings and contraindications.
    - Common_Symptoms: Which symptoms this medicine treats (e.g. Fever, Pain).
    - Medicine_Type: Functional class (e.g. NSAID, Antibiotic).
    - Disease_Keywords: Keywords like 'Infection', 'Asthma', etc.
    - Dosage: Typical adult dosage if found, else 'Consult label'.

    RAW DATA:
    {json.dumps(fda_data)}

    OUTPUT JSON:
    """
    
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.1,
        "response_format": {"type": "json_object"}
    }
    
    try:
        resp = requests.post(GROQ_API_URL, headers=headers, json=payload, timeout=30)
        if resp.status_code == 200:
            result = resp.json()
            content = result['choices'][0]['message']['content']
            return json.loads(content)
    except Exception as e:
        print(f"  Groq API Error for {med_name}: {e}")
    return None

def run_enrichment(limit=10):
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.normpath(os.path.join(script_dir, '..', 'data', 'pristine_medicines_database.csv'))
    
    if not os.path.exists(csv_path):
        print(f"CSV not found at {csv_path}")
        return

    df = pd.read_csv(csv_path, dtype=str)
    
    # Identify records needing enrichment
    # We prioritize those with N/A in Side_Effects or sparse content
    mask = (df['Side_Effects'] == "N/A") | (df['Side_Effects'].isna()) | (df['Side_Effects'].str.len() < 10)
    to_enrich = df[mask].head(limit)
    
    print(f"Found {len(df[mask])} records needing enrichment. Processing first {limit}...")
    
    count = 0
    for idx, row in to_enrich.iterrows():
        med_name = row['Medicine_Name']
        print(f"[{count+1}/{limit}] Enriching: {med_name}")
        
        fda_data = fetch_fda_full_text(med_name)
        if fda_data:
            enriched = groq_enrich(med_name, fda_data)
            if enriched:
                df.at[idx, 'Side_Effects'] = enriched.get('Side_Effects', row['Side_Effects'])
                df.at[idx, 'Previous_Conditions_Warnings'] = enriched.get('Previous_Conditions_Warnings', row['Previous_Conditions_Warnings'])
                df.at[idx, 'Common_Symptoms'] = enriched.get('Common_Symptoms', row['Common_Symptoms'])
                df.at[idx, 'Medicine_Type'] = enriched.get('Medicine_Type', row['Medicine_Type'])
                df.at[idx, 'Dosage'] = enriched.get('Dosage', row['Dosage'])
                # Also handle disease keywords if we had a column for it (previous scripts mention it)
                print(f"  Successfully enriched {med_name}")
                count += 1
            else:
                print(f"  Groq failed to enrich {med_name}")
        else:
            print(f"  FDA data not found for {med_name}")
        
        time.sleep(1) # Rate limiting
        
        # Save every 5 records
        if count % 5 == 0:
            df.to_csv(csv_path, index=False)

    df.to_csv(csv_path, index=False)
    print(f"\nBatch processing complete. {count} records updated.")

if __name__ == "__main__":
    import sys
    batch_limit = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    run_enrichment(batch_limit)
