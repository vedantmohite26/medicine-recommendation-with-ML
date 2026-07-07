import os
import pandas as pd

def analyze_dataset():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.normpath(os.path.join(script_dir, '..', 'data', 'pristine_medicines_database.csv'))
    df = pd.read_csv(csv_path, dtype=str)
    print(f"Total rows: {len(df)}")
    
    # Check exact duplicates
    exact_dups = df.duplicated().sum()
    print(f"Exact row duplicates: {exact_dups}")
    
    # Check duplicate names
    name_dups = df.duplicated(subset=['Medicine_Name']).sum()
    print(f"Duplicate Medicine_Name: {name_dups}")
    
    # Check duplicate IDs
    if 'Medicine_ID' in df.columns:
        id_dups = df.duplicated(subset=['Medicine_ID']).sum()
        print(f"Duplicate Medicine_ID: {id_dups}")
        
    # Check duplicate names case insensitive
    if 'Medicine_Name' in df.columns:
        df['name_lower'] = df['Medicine_Name'].str.lower().str.strip()
        name_lower_dups = df.duplicated(subset=['name_lower']).sum()
        print(f"Duplicate Medicine_Name (case-insensitive): {name_lower_dups}")

if __name__ == "__main__":
    analyze_dataset()
