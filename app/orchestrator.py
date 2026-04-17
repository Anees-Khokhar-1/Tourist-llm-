import os
import glob
import shutil
import logging
from tqdm import tqdm
from app.pipeline import run_pipeline as run_pipeline_task
from scripts.run_analytics import run_analytics
from scripts.run_ml import run_ml_pipeline
from scripts.load_to_supabase import load_dataset_to_supabase
from app.config import ensure_dirs
from app.cli_dashboard import (
    print_banner, log_step, log_success, 
    log_warning, log_error, print_summary, SuppressOutput
)

logger = logging.getLogger(__name__)


# ==========================================================
# FILE HELPERS (previously in app/watcher.py)
# ==========================================================
def get_new_raw_files():
    """Scans data/raw/ for JSON files."""
    return list(set(glob.glob("data/raw/*.json") + glob.glob("data/raw/*.JSON")))


def move_to_processed(filepath):
    """Moves a processed file from data/raw/ to data/processed/."""
    ensure_dirs()
    filename = os.path.basename(filepath)
    dest_path = os.path.join("data/processed", filename)
    try:
        if os.path.exists(dest_path):
            os.remove(dest_path)
        shutil.move(filepath, dest_path)
        logger.info(f"Moved {filename} -> data/processed/")
        return True
    except Exception as e:
        logger.error(f"Failed to move {filename}: {e}")
        return False


# ==========================================================
# PIPELINE ORCHESTRATORS
# ==========================================================
def run_full_pipeline():
    """Runs the full tourism intelligence pipeline."""
    with SuppressOutput():
        res = run_pipeline_task()
        run_analytics()
        run_ml_pipeline()
        load_dataset_to_supabase()
    return True


def run_startup_pipeline():
    """Runs the startup automation: watch for new files and orchestrate pipeline."""
    summary = {
        "files_found": 0,
        "files_processed": 0,
        "records_loaded": 0,
        "records_exported": 0,
        "analytics_ran": False,
        "ml_ran": False,
        "database_synced": False,
        "categories_created": 0,
        "subcategories_created": 0
    }
    
    raw_files = get_new_raw_files()
    summary["files_found"] = len(raw_files)
    
    # Check if database is empty (needs restoration)
    db_empty = False
    try:
        from app.config import settings
        import psycopg
        conn_str = getattr(settings, 'database_url', os.environ.get('DATABASE_URL'))
        with psycopg.connect(conn_str) as conn:
            with conn.cursor() as cur:
                # If categories table is empty or doesn't exist, we consider DB empty
                cur.execute("SELECT COUNT(*) FROM categories")
                if cur.fetchone()[0] == 0:
                    db_empty = True
    except Exception as e:
        print(f"DEBUG DB Check: {e}")
        db_empty = True
    
    if not raw_files:
        if db_empty and os.path.exists("data/exports/final_dataset.csv"):
            print_banner()
            print("Database is empty. Restoring pipeline from processed data...\n")
            
            print(f"Running Analytics Engine... ", end="", flush=True)
            with SuppressOutput():
                run_analytics()
            print("\033[92m✔\033[0m")
            summary["analytics_ran"] = True
            
            print(f"Running ML Enrichment... ", end="", flush=True)
            with SuppressOutput():
                run_ml_pipeline()
            print("\033[92m✔\033[0m")
            summary["ml_ran"] = True
            
            print(f"Syncing Supabase Database... ", end="", flush=True)
            with SuppressOutput():
                db_res = load_dataset_to_supabase()
            
            if isinstance(db_res, dict):
                print(f"DEBUG DB_RES: {db_res}")
                summary["categories_created"] = db_res.get("categories_inserted", 0)
                summary["subcategories_created"] = db_res.get("subcategories_inserted", 0)
                summary["records_loaded"] = db_res.get("activities_inserted", 0)
            summary["database_synced"] = True
            print("\033[92m✔\033[0m\n")
            
            log_success("Pipeline Completed Successfully")
            print_summary(summary)
            return summary
            
        print("No new raw files found. Pipeline idle.")
        return summary
    
    print_banner()
    print("Checking raw files...")
    print(f"Found {len(raw_files)} raw files\n")
    
    dataset_changed = False
    
    try:
        # 1. & 2. & 3. Process new files and update CSV
        for filepath in tqdm(raw_files, desc="Processing Files", bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt}"):
            filename = os.path.basename(filepath)
            
            log_step(f"Processing: {filename}")
            
            with SuppressOutput():
                res = run_pipeline_task(input_paths=[filepath])
            
            if res and res.get("records_loaded", 0) > 0:
                summary["files_processed"] += 1
                summary["records_loaded"] += res.get("records_loaded", 0)
                summary["records_exported"] += res.get("records_exported", 0)
                dataset_changed = True
                log_success("CSV dataset updated")
                
            with SuppressOutput():
                move_res = move_to_processed(filepath)
            
            if move_res:
                log_success("Raw file archived")

        # 4. Run analytics if dataset changed
        if dataset_changed:
            print(f"\nRunning Analytics Engine... ", end="", flush=True)
            with SuppressOutput():
                run_analytics()
            print("\033[92m✔\033[0m")
            summary["analytics_ran"] = True
            
        # 5. Run ML enrichment if dataset changed
        if dataset_changed:
            print(f"Running ML Enrichment... ", end="", flush=True)
            with SuppressOutput():
                run_ml_pipeline()
            print("\033[92m✔\033[0m")
            summary["ml_ran"] = True
            
        # 6. Load enriched dataset into Supabase
        if dataset_changed:
            print(f"Syncing Supabase Database... ", end="", flush=True)
            with SuppressOutput():
                db_res = load_dataset_to_supabase()
            
            if isinstance(db_res, dict):
                summary["categories_created"] = db_res.get("categories_inserted", 0)
                summary["subcategories_created"] = db_res.get("subcategories_inserted", 0)
            summary["database_synced"] = True
            print("\033[92m✔\033[0m")

        print()
        log_success("Pipeline Completed Successfully")
        print_summary(summary)
        
    except Exception as e:
        log_error(f"Startup pipeline failed: {str(e)}")
        
    return summary
