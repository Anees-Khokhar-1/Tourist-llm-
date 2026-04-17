import os
import sys
import warnings

# Force UTF-8 encoding for Windows terminals to render the box drawing characters correctly
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass

class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

def print_banner():
    print(f"\n{Colors.OKBLUE}╔════════════════════════════════════╗{Colors.ENDC}")
    print(f"{Colors.OKBLUE}║  TOURISM INTELLIGENCE PIPELINE     ║{Colors.ENDC}")
    print(f"{Colors.OKBLUE}╚════════════════════════════════════╝{Colors.ENDC}\n")

def log_step(message: str):
    print(f"\n{Colors.OKCYAN}{message}{Colors.ENDC}")

def log_success(message: str):
    print(f"{Colors.OKGREEN}✔{Colors.ENDC} {message}")

def log_warning(message: str):
    print(f"{Colors.WARNING}⚠{Colors.ENDC} {message}")

def log_error(message: str):
    print(f"{Colors.FAIL}✖{Colors.ENDC} {message}")

def print_summary(summary: dict):
    print(f"\n{Colors.BOLD}## Summary{Colors.ENDC}\n")
    print(f"Raw Files Processed : {summary.get('files_processed', 0)}")
    print(f"Activities Loaded   : {summary.get('records_loaded', 0)}")
    if 'categories_created' in summary:
        print(f"Categories Created  : {summary.get('categories_created', 0)}")
    if 'subcategories_created' in summary:
        print(f"Subcategories       : {summary.get('subcategories_created', 0)}")
    
    sync_status = "✓" if summary.get("database_synced", False) else "✗"
    print(f"Database Sync       : {sync_status}\n")

class SuppressOutput:
    """Context manager to suppress verbose logs from dependent modules."""
    def __enter__(self):
        warnings.filterwarnings("ignore")
        self.old_stdout = sys.stdout
        self.old_stderr = sys.stderr
        sys.stdout = open(os.devnull, 'w')
        sys.stderr = open(os.devnull, 'w')
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        sys.stdout.close()
        sys.stderr.close()
        sys.stdout = self.old_stdout
        sys.stderr = self.old_stderr
