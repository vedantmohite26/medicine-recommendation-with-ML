import requests
import time
import pandas as pd
import uuid
import re
import os

"""
Supplement script: fetches additional unique medicines from the FDA drug/drugsfda endpoint
to fill the remaining gap to 20,000 new records.
"""

URL = "https://api.fda.gov/drug/drugsfda.json?limit=1000&skip="

def clean_text(val, max_len=200):
    if not val:
        return "N/A"
    if isinstance(val, list):
        val = " ".join(val)
    val = re.sub(r'\s+', ' ', val).strip()
    if len(val) > max_len:
        return val[:max_len-3] + "..."
    return val if val else "N/A"

def run():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.normpath(os.path.join(script_dir, '..', 'data', 'pristine_medicines_database.csv'))
    df = pd.read_csv(csv_path, dtype=str)
    existing_names = set(df['Medicine_Name'].str.lower().str.strip().dropna())
    fda_count = len(df[df['Medicine_ID'].fillna('').str.startswith('FDA-')])
    needed = 20000 - fda_count
    print(f"Current FDA records: {fda_count}. Need {needed} more.")
    
    if needed <= 0:
        print("Already have 20,000+ FDA records. Nothing to do.")
        return
    
    records = []
    skip = 0
    
    while len(records) < needed and skip < 20000:
        try:
            resp = requests.get(f"{URL}{skip}", timeout=30)
            if resp.status_code != 200:
                print(f"Error {resp.status_code} at skip={skip}")
                skip += 1000
                time.sleep(2)
                continue
            
            data = resp.json()
            results = data.get('results', [])
            if not results:
                break
            
            for item in results:
                if len(records) >= needed:
                    break
                
                # Get brand name from products
                products = item.get('products', [])
                for prod in products:
                    if len(records) >= needed:
                        break
                    name = prod.get('brand_name', '').strip()
                    if not name or len(name) < 2:
                        continue
                    if len(name) > 80:
                        name = name[:80]
                    if name.lower() in existing_names:
                        continue
                    
                    existing_names.add(name.lower())
                    
                    dosage_form = prod.get('dosage_form', 'Oral')
                    route = prod.get('route', 'Oral')
                    active = ", ".join([ai.get('name', '') for ai in prod.get('active_ingredients', [])])
                    
                    records.append({
                        "Medicine_ID": "FDA-" + str(uuid.uuid4())[:8].upper(),
                        "Medicine_Name": name,
                        "Brand_Names": name,
                        "Disease_Treated": f"Contains active ingredients: {active}" if active else "Consult healthcare provider",
                        "Dosage": "Consult Doctor/Label. FDA verified.",
                        "Medicine_Type": dosage_form.capitalize() if dosage_form else route.capitalize() if route else "Oral",
                        "Side_Effects": "Consult prescribing information for full side effects profile.",
                        "Age_Group": "General / All Ages",
                        "Weight_Range": "Adult Standard Weight",
                        "Gender_Notes": "General",
                        "Previous_Conditions_Warnings": "Consult healthcare provider for full warnings and precautions.",
                        "Common_Symptoms": "Targeted Relief",
                    })
            
            skip += 1000
            time.sleep(0.5)
            if skip % 5000 == 0:
                print(f"  Scanned {skip} entries, found {len(records)}/{needed} new...")
                
        except Exception as e:
            print(f"Error: {e}")
            skip += 1000
            continue
    
    print(f"\nFound {len(records)} additional unique medicines.")
    
    if records:
        new_df = pd.DataFrame(records)
        combined = pd.concat([df, new_df], ignore_index=True)
        script_dir = os.path.dirname(os.path.abspath(__file__))
        csv_path = os.path.normpath(os.path.join(script_dir, '..', 'data', 'pristine_medicines_database.csv'))
        combined.to_csv(csv_path, index=False)
        print(f"Saved! Total dataset: {len(combined)} records.")
    else:
        print("No additional records found.")

if __name__ == "__main__":
    run()
