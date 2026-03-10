import time
import shutil
from pathlib import Path

from app.pipeline import run_pipeline


RAW_DIR = Path("data/raw")
PROCESSED_DIR = Path("data/processed")


def process_file(file_path: Path):
    try:
        print(f"Processing file: {file_path}")

        result = run_pipeline(str(file_path))

        print("Pipeline result:", result)

        dest = PROCESSED_DIR / file_path.name

        shutil.move(str(file_path), str(dest))

        print(f"Moved to processed: {dest}")

    except Exception as e:
        print("Processing failed:", file_path, e)


def process_existing_files():

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    files = list(RAW_DIR.glob("*.json"))

    if not files:
        print("No raw files found")
        return

    for f in files:
        process_file(f)


def watch_raw_folder():

    print("Watching raw folder for new files...")

    seen = set()

    while True:

        files = list(RAW_DIR.glob("*.json"))

        for f in files:

            if f.name not in seen:

                seen.add(f.name)

                process_file(f)

        time.sleep(5)