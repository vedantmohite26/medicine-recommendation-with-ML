import pandas as pd
import os
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import time
import urllib.parse

def clean_and_scrape():
    print("Loading dataset...")
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.normpath(os.path.join(script_dir, '..', 'data', 'pristine_medicines_database.csv'))
    df = pd.read_csv(csv_path, dtype=str)
    
    # Remove synthetic records
    original_len = len(df)
    df = df[~df['Medicine_ID'].fillna('').str.startswith('SYN-')].copy()
    print(f"Removed {original_len - len(df)} synthetic records. Valid records: {len(df)}")
    
    # Identify rows missing critical information (Disease_Treated or Dosage)
    missing_mask = df['Disease_Treated'].isna() | (df['Disease_Treated'] == 'N/A') | df['Dosage'].isna() | (df['Dosage'] == 'N/A')
    missing_idx = df[missing_mask].index.tolist()
    
    # We will scrape up to 20 records to avoid IP ban and long delays, user can run this repeatedly
    to_scrape = missing_idx[:20]
    print(f"Total rows missing critical info: {len(missing_idx)}. Scraping first {len(to_scrape)}...")
    
    if len(to_scrape) > 0:
        # Setup Chrome
        options = Options()
        options.add_argument('--headless')
        options.add_argument('--disable-gpu')
        options.add_argument('--no-sandbox')
        options.add_argument('--window-size=1920,1080')
        options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36')
        
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
        
        for idx in to_scrape:
            med_name = df.loc[idx, 'Medicine_Name']
            print(f"Scraping info for: {med_name}...")
            
            try:
                # Search Google for the medicine usage and dosage
                query = urllib.parse.quote_plus(f"{med_name} medicine uses and dosage")
                url = f"https://www.google.com/search?q={query}&hl=en"
                driver.get(url)
                time.sleep(2) # be polite
                
                soup = BeautifulSoup(driver.page_source, 'html.parser')
                
                # Extract snippet from Google Search
                # Usually Google featured snippets are in a class 'hgKElc' or similar, but let's grab the general text blocks
                snippets = soup.find_all('div', class_='VwiC3b') # General snippet class in Google search
                text = " ".join([s.get_text() for s in snippets[:3]])
                
                if text:
                    df.loc[idx, 'Disease_Treated'] = text[:250] + "..." # Extracted context
                    df.loc[idx, 'Dosage'] = "Consult doctor. Extracted: " + text[:100]
                    print(f"  -> Found info: {text[:80]}...")
                else:
                    print("  -> No info found.")
                    
            except Exception as e:
                print(f"  -> Error scraping {med_name}: {e}")
                
        driver.quit()
        
    # Save back
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.normpath(os.path.join(script_dir, '..', 'data', 'pristine_medicines_database.csv'))
    df.to_csv(csv_path, index=False)
    print("Dataset saved and updated.")

if __name__ == '__main__':
    clean_and_scrape()
