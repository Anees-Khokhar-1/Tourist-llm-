import os
import time
import threading
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from app.orchestrator import run_startup_pipeline
from app.cli_dashboard import log_step

# Add a debouncer so we don't trigger multiple times for a single huge file download
class RawFileHandler(FileSystemEventHandler):
    def __init__(self):
        super().__init__()
        self._timer = None

    def on_created(self, event):
        if not event.is_directory and event.src_path.lower().endswith('.json'):
            filename = os.path.basename(event.src_path)
            log_step(f"New raw file detected: {filename}")
            
            # Debounce by 2 seconds to ensure file is fully written
            if self._timer:
                self._timer.cancel()
            self._timer = threading.Timer(2.0, self._trigger_pipeline)
            self._timer.start()

    def _trigger_pipeline(self):
        # We don't want to print the banner repeatedly if it's already running, 
        # but the orchestrator will handle that natively based on file presence
        run_startup_pipeline()

def start_file_watcher(path: str = "data/raw"):
    # Ensure directory exists
    os.makedirs(path, exist_ok=True)
    
    event_handler = RawFileHandler()
    observer = Observer()
    observer.schedule(event_handler, path, recursive=False)
    observer.start()
    
    try:
        while True:
            time.sleep(1)
    except Exception:
        observer.stop()
    observer.join()
