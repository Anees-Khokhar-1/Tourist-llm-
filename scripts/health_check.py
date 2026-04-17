import sys
import os
import importlib
import urllib.request
import urllib.error
from pathlib import Path

def print_status(status, message):
    mark = "✔" if status else "✖"
    try:
        print(f"{mark} {message}")
    except UnicodeEncodeError:
        mark_fallback = "[OK]" if status else "[FAIL]"
        print(f"{mark_fallback} {message}")

def check_environment():
    print("ENVIRONMENT STATUS")
    print("-" * 20)
    
    # Python version
    version_ok = sys.version_info >= (3, 10)
    print_status(version_ok, f"Python version is {sys.version_info.major}.{sys.version_info.minor} (>=3.10 required)")
    
    # Virtual environment
    in_venv = hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix) or 'VIRTUAL_ENV' in os.environ
    print_status(in_venv, "Active virtual environment")
    print()

def check_dependencies():
    print("DEPENDENCIES STATUS")
    print("-" * 20)
    
    deps = {
        "pandas": "pandas",
        "numpy": "numpy",
        "scikit-learn": "sklearn",
        "psycopg": "psycopg",
        "fastapi": "fastapi",
        "uvicorn": "uvicorn",
        "tqdm": "tqdm",
        "matplotlib": "matplotlib",
        "seaborn": "seaborn"
    }
    
    for name, module in deps.items():
        try:
            importlib.import_module(module)
            print_status(True, f"{name} installed")
        except ImportError:
            # Fallback for psycopg which might be psycopg2
            if name == "psycopg":
                try:
                    importlib.import_module("psycopg2")
                    print_status(True, f"{name} installed (as psycopg2)")
                    continue
                except ImportError:
                    pass
            print_status(False, f"{name} missing")
    print()

def check_file_structure():
    print("FILE STRUCTURE STATUS")
    print("-" * 20)
    
    dirs = [
        "data/raw",
        "data/processed",
        "data/exports",
        "analytics",
        "ml",
        "scripts"
    ]
    
    base_dir = Path(__file__).resolve().parent.parent
    for d in dirs:
        dir_path = base_dir / d
        print_status(dir_path.exists() and dir_path.is_dir(), f"Directory {d}/ exists")
    print()

def check_dataset():
    print("DATASET STATUS")
    print("-" * 20)
    
    base_dir = Path(__file__).resolve().parent.parent
    dataset_path = base_dir / "data/exports/final_dataset.csv"
    
    if dataset_path.exists() and dataset_path.is_file():
        print_status(True, "final_dataset.csv exists")
    else:
        # Warning but not crashing
        print_status(False, "final_dataset.csv missing (Warning)")
    print()

def check_fastapi():
    print("FASTAPI STATUS")
    print("-" * 20)
    
    base_dir = Path(__file__).resolve().parent.parent
    if str(base_dir) not in sys.path:
        sys.path.insert(0, str(base_dir))
    
    try:
        import main
        if hasattr(main, 'app'):
            verify_fastapi = False
            try:
                from fastapi import FastAPI
                verify_fastapi = True
            except ImportError:
                pass
            
            if verify_fastapi:
                if isinstance(main.app, FastAPI):
                    print_status(True, "main.py contains FastAPI 'app' instance")
                else:
                    print_status(False, "main.app is not a FastAPI instance")
            else:
                print_status(True, "main.py contains 'app' (FastAPI not installed to verify type)")
        else:
            print_status(False, "main.py does not contain 'app'")
    except ImportError as e:
        print_status(False, f"Failed to import main.py: {e}")
    except Exception as e:
        print_status(False, f"Error checking FastAPI: {e}")
        
    print()
    
    print("ENDPOINT TEST")
    print("-" * 20)
    
    base_url = "http://127.0.0.1:8000"
    endpoints = {
        "/status": "GET",
        "/pipeline/run": "POST",
        "/analytics/run": "POST",
        "/ml/run": "POST",
        "/database/load": "POST"
    }
    
    server_reachable = False
    try:
        req = urllib.request.Request(base_url, method="GET")
        urllib.request.urlopen(req, timeout=2)
        server_reachable = True
        print_status(True, "FastAPI server reachable")
    except urllib.error.URLError as e:
        if hasattr(e, 'code'): # Server is reachable but returned 4xx/5xx
            server_reachable = True
            print_status(True, "FastAPI server reachable")
        else:
            print_status(False, "FastAPI server unreachable (is it running with 'uvicorn main:app --reload'?)")
    except Exception as e:
         print_status(False, f"FastAPI server unreachable: {e}")
    
    if server_reachable:
        for endpoint, method in endpoints.items():
            url = f"{base_url}{endpoint}"
            try:
                headers = {}
                data = None
                if method == "POST":
                    data = b""
                    headers['Content-Length'] = '0'
                    headers['Accept'] = 'application/json'
                
                req = urllib.request.Request(url, data=data, headers=headers, method=method)
                response = urllib.request.urlopen(req, timeout=5)
                status_code = response.getcode()
                print_status(status_code < 500, f"Endpoint {endpoint} returned HTTP {status_code}")
            except urllib.error.HTTPError as e:
                print_status(e.code < 500, f"Endpoint {endpoint} returned HTTP {e.code}")
            except urllib.error.URLError as e:
                print_status(False, f"Endpoint {endpoint} failed: {e.reason}")
            except Exception as e:
                print_status(False, f"Endpoint {endpoint} failed: {e}")
    print()

def check_pipeline():
    print("PIPELINE STATUS")
    print("-" * 20)
    
    modules = [
        "analytics.dataset_loader",
        "analytics.price_analysis",
        "ml.preprocessing",
        "ml.clustering"
    ]
    
    base_dir = Path(__file__).resolve().parent.parent
    if str(base_dir) not in sys.path:
        sys.path.insert(0, str(base_dir))
        
    for mod in modules:
        try:
            importlib.import_module(mod)
            print_status(True, f"{mod} importable")
        except ImportError as e:
            print_status(False, f"{mod} missing or failed to import ({e})")
        except Exception as e:
            print_status(False, f"{mod} error during import ({e})")
    print()

if __name__ == "__main__":
    print("\n" + "=" * 40)
    print("TOURISM PIPELINE DIAGNOSTIC REPORT")
    print("=" * 40 + "\n")
    
    check_environment()
    check_dependencies()
    check_file_structure()
    check_dataset()
    check_fastapi()
    check_pipeline()
    
    print("=" * 40)
    print("DIAGNOSTIC COMPLETE")
    print("=" * 40 + "\n")
