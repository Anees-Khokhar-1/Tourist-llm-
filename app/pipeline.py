import os
import csv
import sys
import glob
from typing import Dict, Any, List

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.ingest import ingest_file
from app.clean import clean_offers
from app.canonical import cluster_offers, normalize_name, build_cluster_payload
from app.llm import classify_cluster, seed_categories_if_empty
from app import db

def run_pipeline(input_paths: List[str] | None = None, output_path: str = "data/exports/final_dataset.csv"):
    if input_paths is None:
        raw_files = list(set(glob.glob("data/raw/*.json") + glob.glob("data/raw/*.JSON")))
        # Only read from raw folder newly! The watcher will move them to processed afterwards.
        input_paths = raw_files
        
    all_raw_offers = []
    
    # 1. Read existing final dataset to merge with new ones
    if os.path.exists(output_path):
        try:
            with open(output_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    # Only add rows that look correctly formatted
                    if row.get("raw_activity_name"):
                        all_raw_offers.append(row)
            print(f"Loaded {len(all_raw_offers)} existing records from {output_path}.")
        except Exception as e:
            print(f"Warning: Failed to load existing {output_path}: {e}")
            
    # 2. Read raw input data from all found JSON files
    new_offers_count = 0
    for input_path in input_paths:
        print(f"Loading raw data from: {input_path}")
        if not os.path.exists(input_path):
            print(f"Warning: Input file '{input_path}' not found, skipping.")
            continue
            
        try:
            ingested = ingest_file(input_path)
            offers = ingested.get("offers", [])
            source_name = ingested.get("source_name", "Unknown")
            
            # Use filename for tracking deduplication in Postgres via Supabase loader later
            filename = os.path.basename(input_path)
            
            for o in offers:
                if "source_name" not in o or not o["source_name"]:
                    o["source_name"] = source_name
                # Embed the origin filename implicitly or use source_name context
                o["_filename"] = filename
                
            all_raw_offers.extend(offers)
            new_offers_count += len(offers)
            print(f"  -> Loaded {len(offers)} offers from {filename}.")
        except Exception as e:
            print(f"  -> Error loading {input_path}: {e}")

    records_loaded = new_offers_count
    print(f"new_records_loaded: {records_loaded}")

    if len(all_raw_offers) == 0:
        print("No raw data found. Exiting.")
        return {
            "records_loaded": 0,
            "records_cleaned": 0,
            "records_canonicalized": 0,
            "records_exported": 0
        }

    # 2. Clean and normalize
    offers = clean_offers(all_raw_offers)
    records_cleaned = len(offers)
    print(f"records_cleaned: {records_cleaned}")

    # 3. Use canonicalization logic
    clusters = cluster_offers(offers)
    records_canonicalized = len(clusters)
    print(f"records_canonicalized: {records_canonicalized}")

    # 4. Ensure exact columns
    columns = [
        "canonical_name",
        "raw_activity_name",
        "category",
        "subcategory",
        "tags",
        "description",
        "source_name",
        "price_amount",
        "price_currency",
        "location_text",
        "external_id",
        "url"
    ]

    # 5. Save final output to directory
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    valid_rows = 0
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()

        conn = db.get_conn()
        try:
            discovered_categories = seed_categories_if_empty(conn)
        except Exception as e:
            print(f"Warning: Failed to seed categories: {e}")
            discovered_categories = []
            
        # Keep an active in-memory taxonomy to prevent LLM duplication during the run!
        discovered_taxonomy: Dict[str, List[str]] = {}
        
        for i, cluster in enumerate(clusters):
            if not cluster:
                continue
                
            # Use canonicalization logic to standardize naming
            rep_raw_name = cluster[0].get("raw_activity_name", "")
            assigned_canonical = normalize_name(rep_raw_name)

            cluster_payload = build_cluster_payload(cluster)
            
            try:
                print(f"  -> Classifying cluster {i+1}/{len(clusters)} via LLM...")
                # Pass the actively growing taxonomy tree into the cluster classifier
                llm_result = classify_cluster(conn, cluster_payload, discovered_categories, discovered_taxonomy)
                main_category = str(llm_result.get("main_category") or "Uncategorized").strip()
                subcategory = str(llm_result.get("subcategory") or "").strip()
                tags_list = llm_result.get("tags") or []
                
                # We can prefer the LLM's suggested canonical name if the regex normalizer failed
                if not assigned_canonical:
                    assigned_canonical = str(llm_result.get("canonical_activity_name") or "").strip()
                
                if main_category and main_category not in discovered_categories:
                    discovered_categories.append(main_category)
                    
                if main_category and subcategory:
                    if main_category not in discovered_taxonomy:
                        discovered_taxonomy[main_category] = []
                    if subcategory not in discovered_taxonomy[main_category]:
                        discovered_taxonomy[main_category].append(subcategory)
                        
            except Exception as e:
                print(f"   Warning: LLM Classification failed for cluster {i+1}: {e}")
                main_category = "Uncategorized"
                subcategory = assigned_canonical if assigned_canonical else "Unknown"
                tags_list = []
                
            tags_str = ", ".join([str(t).strip() for t in tags_list])

            for o in cluster:
                raw_name = o.get("raw_activity_name", "")
                c_name = assigned_canonical if assigned_canonical else normalize_name(raw_name)
                
                # 9. Remove rows with missing canonical_name
                if not c_name:
                    continue
                
                # 7. Ensure price_amount is numeric
                try:
                    raw_price = o.get("price_amount")
                    price = float(raw_price) if raw_price is not None and str(raw_price).strip() != "" else ""
                except (ValueError, TypeError):
                    price = ""
                    
                # 6. Missing required columns created with LLM categorized values
                row = {
                    "canonical_name": c_name,
                    "raw_activity_name": raw_name,
                    "category": main_category,
                    "subcategory": subcategory,
                    "tags": tags_str,
                    "description": o.get("description") or " - ",
                    "source_name": o.get("source_name") or "Unknown",
                    "price_amount": price if price != "" else " - ",
                    "price_currency": o.get("price_currency") or " - ",
                    "location_text": o.get("location_text") or " - ",
                    "external_id": o.get("external_id") or " - ",
                    "url": o.get("url") or " - "
                }
                
                writer.writerow(row)
                valid_rows += 1

    records_exported = valid_rows
    print(f"records_exported: {records_exported}")
    
    return {
        "records_loaded": records_loaded,
        "records_cleaned": records_cleaned,
        "records_canonicalized": records_canonicalized,
        "records_exported": records_exported
    }

if __name__ == "__main__":
    if len(sys.argv) > 1:
        # User provided a specific file/dir
        input_arg = sys.argv[1]
        output_file = sys.argv[2] if len(sys.argv) > 2 else "data/exports/final_dataset.csv"
        
        if os.path.isdir(input_arg):
            input_files = list(set(glob.glob(os.path.join(input_arg, "*.json")) + glob.glob(os.path.join(input_arg, "*.JSON"))))
        else:
            input_files = [input_arg]
    else:
        # Default behavior: search common directories for JSON files
        raw_files = list(set(glob.glob("data/raw/*.json") + glob.glob("data/raw/*.JSON")))
        input_files = raw_files
        
        output_file = "data/exports/final_dataset.csv"
        
    run_pipeline(input_files, output_file)