import pandas as pd
import numpy as np
import os
import json

def agg_unique_list(series):
    # Split items by comma, strip whitespace, remove empty and 'N/A', get unique, join by comma
    items = set()
    for item in series.dropna():
        if item and pd.notna(item) and item != 'N/A':
            parts = [p.strip() for p in str(item).split(',')]
            items.update([p for p in parts if p and p != 'N/A'])
    return ', '.join(sorted(items)) if items else 'N/A'

def agg_max_length(series):
    # Return the string with max length, ignoring 'N/A' and empty
    valid = [str(x).strip() for x in series.dropna() if pd.notna(x) and str(x).strip() != 'N/A' and str(x).strip() != '']
    if not valid:
        return 'N/A'
    return max(valid, key=len)

def agg_first_valid(series):
    # Return first valid non-'N/A'
    for val in series.dropna():
        val_str = str(val).strip()
        if val_str and val_str != 'N/A':
            return val_str
    return 'N/A'

def is_hallucinated(text):
    """Detect if a string is just a generic placeholder or hallucination."""
    if not text or pd.isna(text) or str(text).strip() == 'N/A':
        return True
    placeholders = [
        "consult a doctor", "consult label", "contact physician", 
        "see packaging", "ask your doctor", "information not provided"
    ]
    text_lower = str(text).lower().strip()
    # If the text is very short and contains a placeholder
    if len(text_lower) < 50 and any(p in text_lower for p in placeholders):
        return True
    return False

def standardize_to_list(text):
    """Convert a comma-separated string into a clean JSON-style list string."""
    if not text or pd.isna(text) or str(text).strip() == 'N/A':
        return '[]'
    items = [i.strip() for i in str(text).split(',') if i.strip() and i.strip() != 'N/A']
    # If items look like a sentence, don't split? No, usually these are keywords.
    return json.dumps(list(set(items)))

def clean():
    print("Loading dataset...")
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.normpath(os.path.join(script_dir, '..', 'data', 'pristine_medicines_database.csv'))
    df = pd.read_csv(csv_path, dtype=str)
    
    # 1. Detect and clear hallucinations
    print("Clearing hallucinations...")
    for col in ['Side_Effects', 'Previous_Conditions_Warnings', 'Common_Symptoms']:
        df.loc[df[col].apply(is_hallucinated), col] = 'N/A'
    
    # lowercase strip name to merge properly
    df['name_norm'] = df['Medicine_Name'].str.lower().str.strip()
    
    print("Aggregating duplicates...")
    # define aggregations
    agg_funcs = {
        'Medicine_ID': 'first',
        'Medicine_Name': 'first',
        'Brand_Names': agg_unique_list,
        'Disease_Treated': agg_max_length,
        'Dosage': agg_max_length,
        'Medicine_Type': agg_first_valid,
        'Side_Effects': agg_max_length,
        'Age_Group': agg_first_valid,
        'Weight_Range': agg_first_valid,
        'Gender_Notes': agg_first_valid,
        'Previous_Conditions_Warnings': agg_unique_list,
        'Common_Symptoms': agg_unique_list
    }
    
    df_clean = df.groupby('name_norm', as_index=False).agg(agg_funcs)
    
    # 2. Standardize fields to list format where appropriate
    print("Standardizing list fields...")
    for col in ['Common_Symptoms', 'Previous_Conditions_Warnings', 'Brand_Names']:
        df_clean[col] = df_clean[col].apply(standardize_to_list)

    # drop the norm column as we don't need it in output
    if 'name_norm' in df_clean.columns:
        df_clean = df_clean.drop(columns=['name_norm'])
    
    print("Saving cleaned dataset...")
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.normpath(os.path.join(script_dir, '..', 'data', 'pristine_medicines_database.csv'))
    df_clean.to_csv(csv_path, index=False)
    print(f"Original size: {len(df)}")
    print(f"Cleaned size: {len(df_clean)}")

if __name__ == '__main__':
    clean()
