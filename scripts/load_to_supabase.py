import os
import sys
import psycopg
import pandas as pd

# Add root folder to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings

def load_dataset_to_supabase(dataset_path: str = "data/exports/final_dataset_ranked.csv") -> dict:
    summary = {
        "sources_inserted": 0,
        "activities_inserted": 0,
        "offers_inserted": 0,
        "categories_inserted": 0,
        "subcategories_inserted": 0,
        "duplicates_skipped": 0
    }
    
    if not os.path.exists(dataset_path):
        return {"error": f"Dataset not found at {dataset_path}. Please run run_ml.py first."}
        
    print(f"Loading enriched dataset from {dataset_path}...")
    df = pd.read_csv(dataset_path)
    
    conn_str = getattr(settings, 'database_url', os.environ.get('DATABASE_URL'))
    if not conn_str:
        return {"error": "DATABASE_URL is not set. Please define it in your .env or environment variables."}
        
    print("Connecting to Supabase (PostgreSQL)...")
    try:
        with psycopg.connect(conn_str) as conn:
            with conn.cursor() as cur:
                print(f"Processing {len(df)} activities...")
                
                # Caching to avoid repeated database lookups
                source_cache = {}
                category_cache = {}
                canonical_cache = {}
                subcategory_cache = {}
                
                count_offers = 0
                
                for idx, row in df.iterrows():
                    # 1. SOURCES - Insert if missing, ignore duplicates
                    source_name = str(row.get('source_name', 'Unknown')).strip()
                    if source_name not in source_cache:
                        cur.execute("""
                            INSERT INTO sources (name) 
                            VALUES (%s) 
                            ON CONFLICT (name) DO NOTHING 
                            RETURNING id
                        """, (source_name,))
                        res = cur.fetchone()
                        if res:
                            source_cache[source_name] = res[0]
                            summary["sources_inserted"] += 1
                        else:
                            cur.execute("SELECT id FROM sources WHERE name = %s", (source_name,))
                            source_cache[source_name] = cur.fetchone()[0]
                            summary["duplicates_skipped"] += 1
                            
                    source_id = source_cache[source_name]
                        
                    # 2. CATEGORIES - Insert if missing
                    category_name = str(row.get('category', 'Uncategorized')).strip()
                    if category_name not in category_cache:
                        cur.execute("SELECT id FROM categories WHERE name = %s AND parent_id IS NULL", (category_name,))
                        existing_cat = cur.fetchone()
                        if existing_cat:
                            category_cache[category_name] = existing_cat['id'] if isinstance(existing_cat, dict) else existing_cat[0]
                        else:
                            cur.execute("""
                                INSERT INTO categories (name, level, created_at) 
                                VALUES (%s, 1, CURRENT_TIMESTAMP) 
                                RETURNING id
                            """, (category_name,))
                            res = cur.fetchone()
                            category_cache[category_name] = res['id'] if isinstance(res, dict) else res[0]
                            summary["categories_inserted"] += 1
                            
                    category_id = category_cache[category_name]

                    # Store category rank from the CSV
                    cat_rank = int(row.get('category_rank', 999)) if pd.notna(row.get('category_rank')) else 999
                    cur.execute("UPDATE categories SET tag_rank = %s WHERE id = %s AND tag_rank > %s", (cat_rank, category_id, cat_rank))
                        
                    # 3. SUBCATEGORIES - Subcategories are in `categories` table with `parent_id` = category_id
                    subcategory_name = str(row.get('subcategory', '')).strip()
                    # Strip any "New Subcategory:" or similar label prefixes
                    for prefix in ["New Subcategory:", "New Category:", "Subcategory:", "Category:"]:
                        if subcategory_name.startswith(prefix):
                            subcategory_name = subcategory_name[len(prefix):].strip()
                    if subcategory_name:
                        sub_key = f"{category_id}_{subcategory_name}"
                        if sub_key not in subcategory_cache:
                            cur.execute("SELECT id FROM categories WHERE name = %s AND parent_id = %s", (subcategory_name, category_id))
                            existing_sub = cur.fetchone()
                            if existing_sub:
                                subcategory_cache[sub_key] = existing_sub['id'] if isinstance(existing_sub, dict) else existing_sub[0]
                            else:
                                cur.execute("""
                                    INSERT INTO categories (name, parent_id, level, created_at) 
                                    VALUES (%s, %s, 2, CURRENT_TIMESTAMP) 
                                    RETURNING id
                                """, (subcategory_name, category_id))
                                res = cur.fetchone()
                                subcategory_cache[sub_key] = res['id'] if isinstance(res, dict) else res[0]
                                summary["subcategories_inserted"] += 1
                                
                        subcategory_id = subcategory_cache.get(sub_key)

                        # Store subcategory rank from the CSV
                        subcat_rank = int(row.get('subcategory_rank', 999)) if pd.notna(row.get('subcategory_rank')) else 999
                        cur.execute("UPDATE categories SET tag_rank = %s WHERE id = %s AND tag_rank > %s", (subcat_rank, subcategory_id, subcat_rank))
                    else:
                        subcategory_id = None
                        
                    # 4. CANONICAL ACTIVITIES - Insert only once
                    canonical_name = str(row.get('canonical_name', '')).strip()
                    if not canonical_name:
                        continue
                        
                    if canonical_name not in canonical_cache:
                        description = str(row.get('description', ''))
                        ml_cluster = row.get('cluster_id') if pd.notna(row.get('cluster_id')) else None
                        
                        cur.execute("SELECT id FROM canonical_activities WHERE canonical_name = %s AND category_id = %s", (canonical_name, category_id))
                        existing_can = cur.fetchone()
                        
                        if existing_can:
                            canonical_cache[canonical_name] = existing_can['id'] if isinstance(existing_can, dict) else existing_can[0]
                            summary["duplicates_skipped"] += 1
                        else:
                            cur.execute("""
                                INSERT INTO canonical_activities (canonical_name, category_id, tags, confidence, created_at) 
                                VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP) 
                                RETURNING id
                            """, (canonical_name, category_id, str(row.get('tags', '')), 1.0))
                            
                            res = cur.fetchone()
                            canonical_id = res['id'] if isinstance(res, dict) else res[0]
                            canonical_cache[canonical_name] = canonical_id
                            summary["activities_inserted"] += 1
                            
                            # Insert into activity_subcategories mapping table if subcategory exists
                            if subcategory_id:
                                cur.execute("""
                                    INSERT INTO activity_subcategories (canonical_activity_id, subcategory_id, created_at) 
                                    VALUES (%s, %s, CURRENT_TIMESTAMP)
                                    ON CONFLICT (canonical_activity_id, subcategory_id) DO NOTHING
                                """, (canonical_id, subcategory_id))
                                
                    canonical_id = canonical_cache[canonical_name]
                        
                    # 5. OFFERS - Ignore duplicates
                    # 5. OFFERS - Ignore duplicates
                    external_id = str(row.get('external_id', '')).strip()
                    if not external_id or external_id == "nan" or external_id == "-":
                        external_id = str(row.get('raw_activity_name', '')).strip()
                        
                    raw_name = str(row.get('raw_activity_name', '')).strip()
                    
                    try:
                        raw_price = row.get('price_amount')
                        price = float(raw_price) if pd.notna(raw_price) and str(raw_price).strip() not in ["", "-", "nan"] else None
                    except (ValueError, TypeError):
                        price = None

                    currency = str(row.get('price_currency', 'USD')).strip()
                    if currency.lower() in ["nan", "none", "", "-"]:
                        currency = "-"
                        
                    url = str(row.get('url', '')).strip()
                    if url.lower() in ["nan", "none", "", "-"]:
                        url = "-"
                        
                    price_band = str(row.get('price_band', 'Normal')).strip()
                    
                    try:
                        raw_anomaly = row.get('anomaly_score')
                        anomaly_score = float(raw_anomaly) if pd.notna(raw_anomaly) and str(raw_anomaly).strip() not in ["", "-", "nan"] else 0.0
                    except (ValueError, TypeError):
                        anomaly_score = 0.0
                        
                    is_anomaly = bool(row.get('is_price_anomaly', False))
                    
                    location = str(row.get('location_text', '')).strip()
                    if location.lower() in ["nan", "none", "", "-"]:
                        location = "-"

                    if canonical_id and source_id and external_id:
                        cur.execute("SELECT id FROM offers WHERE source_id = %s AND external_id = %s", (source_id, external_id))
                        existing_offer = cur.fetchone()
                        
                        if not existing_offer:
                            cur.execute("""
                                INSERT INTO offers (
                                    external_id, 
                                    source_id, 
                                    canonical_activity_id, 
                                    raw_activity_name, 
                                    price_amount, 
                                    price_currency, 
                                    url,
                                    price_band,
                                    anomaly_score,
                                    is_price_anomaly,
                                    location_text, 
                                    created_at
                                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
                            """, (external_id, source_id, canonical_id, raw_name, price, currency, url, price_band, anomaly_score, is_anomaly, location))
                            
                            count_offers += 1
                            summary["offers_inserted"] += 1
                        else:
                            summary["duplicates_skipped"] += 1
                            
                # Update usage_count for UI display
                cur.execute("""
                    UPDATE categories c
                    SET usage_count = (
                        SELECT COUNT(*) FROM activity_subcategories asc_table
                        WHERE asc_table.subcategory_id = c.id
                    )
                    WHERE c.parent_id IS NOT NULL
                """)
                cur.execute("""
                    UPDATE categories c
                    SET usage_count = (
                        SELECT COUNT(*) FROM canonical_activities ca
                        WHERE ca.category_id = c.id
                    )
                    WHERE c.parent_id IS NULL
                """)
                
                # Commit all the insertions
                conn.commit()
                print(f"Successfully loaded {count_offers} offers and their relations into Supabase.")
                
                print("\nSupabase Load Summary generated!")
                return summary

    except Exception as e:
        return {"error": f"Database error: {e}"}

if __name__ == "__main__":
    load_dataset_to_supabase()
