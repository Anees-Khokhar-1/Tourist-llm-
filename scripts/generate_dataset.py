import os
import sys
import pandas as pd
import glob
from typing import List, Dict, Any

# Add root folder to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.ingest import ingest_file
from app.clean import clean_offers
from app.canonical import cluster_offers, build_cluster_payload
from app.llm import classify_cluster

def generate_dataset(raw_dir: str = "data/raw", output_path: str = "data/exports/final_dataset.csv"):
    """
    Generates the final processed dataset directly from raw JSON files using the LLM pipeline,
    bypassing the database to ensure we meet the exact column formatting requirements.
    """
    print(f"Starting pipeline. Reading raw data from '{raw_dir}'...")
    
    if not os.path.exists(raw_dir):
        print(f"Directory {raw_dir} does not exist. Please place raw JSON files there.")
        return
        
    json_files = glob.glob(os.path.join(raw_dir, "*.json"))
    if not json_files:
        print(f"No JSON files found in {raw_dir}. Please add data files.")
        return
        
    all_raw_offers = []
    source_map = {} # Maps external_id/raw_name to source_name for later retrieval
    
    # 1. Ingest Data
    print(f"Found {len(json_files)} files. Ingesting...")
    for file_path in json_files:
        try:
            ingested = ingest_file(file_path)
            source_name = ingested.get("source_name", "Unknown")
            offers = ingested.get("offers", [])
            print(f" - {os.path.basename(file_path)}: ingested {len(offers)} offers from {source_name}")
            
            for o in offers:
                # Store source name for later
                o["_source_name_meta"] = source_name
                all_raw_offers.append(o)
        except Exception as e:
            print(f" - Error reading {file_path}: {e}")
            
    print(f"Total raw offers ingested: {len(all_raw_offers)}")
    if not all_raw_offers:
        return
        
    # 2. Clean Data
    print("Cleaning and deduplicating offers...")
    cleaned_offers = clean_offers(all_raw_offers)
    print(f"Offers after cleaning: {len(cleaned_offers)}")
    
    # Restoring source_name metadata since deduplication might strip custom keys depending on implementation
    # However, clean_offers copies the dict, so _source_name_meta should survive.
    
    # 3. Canonicalize / Cluster
    print("Clustering similar offers...")
    clusters = cluster_offers(cleaned_offers)
    print(f"Formed {len(clusters)} unique canonical clusters.")
    
    final_rows = []
    
    # 4. LLM Classification and Row Building
    print(f"Processing clusters through LLM classification (this may take a while)...")
    
    # Optional: Keep track of discovered categories to pass as context
    discovered_categories = []
    
    for i, cluster in enumerate(clusters):
        if not cluster:
            continue
            
        print(f" - Processing cluster {i+1}/{len(clusters)} (size: {len(cluster)})")
        
        cluster_payload = build_cluster_payload(cluster)
        
        try:
            llm_result = classify_cluster(None, cluster_payload, discovered_categories)
            main_category = str(llm_result.get("main_category") or "Uncategorized").strip()
            subcategory = str(llm_result.get("subcategory") or "").strip()
            tags_list = llm_result.get("tags") or []
            canonical_name = str(llm_result.get("canonical_activity_name") or "").strip()
            
            if main_category and main_category not in discovered_categories:
                discovered_categories.append(main_category)
                
        except Exception as e:
            print(f"   LLM Classification failed for cluster {i+1}, using fallback. Error: {e}")
            canonical_name = str(cluster[0].get("raw_activity_name", "Unknown")).strip()
            main_category = "Uncategorized"
            subcategory = canonical_name
            tags_list = []
            
        tags_str = ", ".join([str(t).strip() for t in tags_list])
        
        # Build individual rows for the dataset
        for offer in cluster:
            row = {
                "canonical_name": canonical_name,
                "raw_activity_name": offer.get("raw_activity_name", ""),
                "category": main_category,
                "subcategory": subcategory,
                "tags": tags_str,
                "description": offer.get("description", ""),
                "source_name": offer.get("_source_name_meta", "Unknown"),
                "price_amount": offer.get("price_amount", ""),
                "price_currency": offer.get("price_currency", ""),
                "location_text": offer.get("location_text", ""),
                "external_id": offer.get("external_id", ""),
                "url": offer.get("url", "")
            }
            final_rows.append(row)
            
    print(f"Built {len(final_rows)} dataset rows. Applying formatting rules...")
    
    # 5. DataFrame Formatting Rules
    df = pd.DataFrame(final_rows)
    
    # Ensure columns exist, add with empty string if missing
    required_cols = [
        "canonical_name", "raw_activity_name", "category", "subcategory", 
        "tags", "description", "source_name", "price_amount", 
        "price_currency", "location_text", "external_id", "url"
    ]
    
    for col in required_cols:
        if col not in df.columns:
            df[col] = ""
            
    # Reorder exactly as requested
    df = df[required_cols]
    
    # Remove missing canonical_name
    initial_len = len(df)
    df = df[df["canonical_name"].astype(str).str.strip() != ""]
    df = df.dropna(subset=["canonical_name"])
    if initial_len > len(df):
        print(f"Dropped {initial_len - len(df)} rows due to missing canonical_name.")
        
    # Ensure price is numeric
    df["price_amount"] = pd.to_numeric(df["price_amount"], errors='coerce')
    
    # Ensure tags are string
    df["tags"] = df["tags"].astype(str)
    
    # Create directory if missing
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    # 6. Save
    df.to_csv(output_path, index=False)
    print(f"\n✅ Pipeline Complete!")
    print(f"Saved cleanly formatted dataset with {len(df)} records to: {output_path}")

if __name__ == "__main__":
    generate_dataset()
