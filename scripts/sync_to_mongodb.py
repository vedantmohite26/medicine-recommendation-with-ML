import pandas as pd
import os
from pymongo import MongoClient, ReplaceOne
from dotenv import load_dotenv

load_dotenv()

def sync_csv_to_mongo():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.normpath(os.path.join(script_dir, '..', 'data', 'pristine_medicines_database.csv'))
    
    if not os.path.exists(csv_path):
        print(f"CSV not found at {csv_path}")
        return

    print("Loading CSV...")
    df = pd.read_csv(csv_path, dtype=str)
    # Convert N/A or NaN to empty strings for better DB search
    df = df.fillna("N/A")
    
    records = df.to_dict('records')
    
    uri = os.getenv("MONGO_URI")
    client = MongoClient(uri)
    db = client["medicine_db"]
    collection = db["medicines"]
    
    print(f"Syncing {len(records)} records to MongoDB...")
    
    # We use bulk write with ReplaceOne based on Medicine_ID to avoid duplicates 
    # and keep existing IDs if any, while updating all fields.
    # If Medicine_ID is missing for some, we might need a different key.
    
    ops = []
    for rec in records:
        # Use Medicine_Name as key if ID is generic
        key = {"Medicine_Name": rec["Medicine_Name"]}
        ops.append(ReplaceOne(key, rec, upsert=True))
        
    if ops:
        # Process in chunks to avoid memory issues
        chunk_size = 1000
        for i in range(0, len(ops), chunk_size):
            chunk = ops[i:i+chunk_size]
            result = collection.bulk_write(chunk)
            print(f"  Processed {i+len(chunk)}/{len(ops)}: Matched {result.matched_count}, Upserted {result.upserted_count}")

    print("Sync complete.")

if __name__ == "__main__":
    sync_csv_to_mongo()
