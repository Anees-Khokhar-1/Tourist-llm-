Tourist LLM Data Processing Pipeline

An automated LLM-powered data processing pipeline that ingests raw tourist website data (JSON), cleans and normalizes it, intelligently merges activities across multiple sources, auto-generates categories using AI, and stores a unified dataset in SQLite and CSV.

This system is designed to work fully automatically once running.

🚀 Key Features

✅ Automatic ingestion of raw tourist JSON files

✅ Auto-detection of data source (Booking, Groupon, etc.)

✅ Data cleaning & normalization (text, currency ISO, dates)

✅ Fuzzy matching to merge similar activity names

✅ AI-powered category creation & tagging (dynamic, no hardcoding)

✅ Cross-file activity unification (global canonical registry)

✅ Price comparison across multiple sources

✅ Duplicate offer prevention

✅ SQLite database storage

✅ Unified CSV export

✅ Fully automated via folder watcher

🧠 How It Works (High-Level Flow)
Raw JSON files
      ↓
Ingestion & Cleaning
      ↓
Fuzzy Name Clustering
      ↓
LLM Classification & Tagging
      ↓
Global Activity Merge (cross-file)
      ↓
Offers Stored (price comparison preserved)
      ↓
SQLite Database + Unified CSV Export
📁 Project Structure
tourist-llm-pipeline/
│
├── main.py                # FastAPI entry point
├── run.py                 # Optional helper runner
│
├── app/
│   ├── watcher.py         # Auto-detect new JSON files
│   ├── pipeline.py        # Full processing pipeline
│   ├── config.py          # Settings, paths, OpenAI config
│   ├── ingest.py          # Read & parse raw JSON
│   ├── clean.py           # Normalize text, currency, dates
│   ├── canonical.py       # Fuzzy clustering logic
│   ├── llm.py             # OpenAI logic + auto category creation
│   ├── db.py              # SQLite schema & connection
│   ├── repo.py            # DB insert/update & global merge logic
│   └── export.py          # Unified CSV exporter
│
├── data/
│   ├── raw/               # 🔥 Drop new JSON files here
│   ├── processed/         # Automatically processed files
│   ├── exports/           # Final unified CSV
│   └── llm_cache/         # Cached LLM responses
│
├── tests/
│
├── .env                   # OpenAI API key & config
├── requirements.txt
└── README.md
⚙️ Requirements

Python 3.10+

OpenAI API key (billing enabled)

SQLite (built-in)

Windows / macOS / Linux

🧪 Setup Instructions
1️⃣ Create Virtual Environment
python -m venv .venv

Activate:

Windows

.venv\Scripts\activate

macOS / Linux

source .venv/bin/activate
2️⃣ Install Dependencies
pip install -r requirements.txt
3️⃣ Configure Environment Variables

Create a .env file in project root:

OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx
OPENAI_MODEL=gpt-4.1-mini

⚠️ Do NOT commit .env to GitHub.

▶️ Running the System
Start the Server
uvicorn main:app --reload

You should see:

👀 Watching: ./data/raw
Application startup complete.
📥 How to Use (Fully Automatic)
Step 1: Add Raw JSON Files

Copy or move JSON files into:

data/raw/

Examples:

booking-response-data.json

groupon-response-data.json

Step 2: Automatic Processing

The system will automatically:

Detect the source

Clean and normalize data

Merge similar activities across ALL files

Auto-create categories using AI

Insert offers into SQLite

Prevent duplicate offers

Move processed files to data/processed/

No manual command required.

Step 3: Output
🗄 Database

SQLite file created at:

data/tourist.db

Tables:

sources

categories

canonical_activities

offers

llm_cache

📊 CSV Export

Unified dataset exported to:

data/exports/final_dataset.csv

Contains:

Source

Canonical activity name

Category

Tags

Price & currency

Location

URL

🔍 Verifying Data (Quick Check)
python -c "import sqlite3; c=sqlite3.connect('data/tourist.db'); \
print('sources', c.execute('select count(*) from sources').fetchone()[0]); \
print('categories', c.execute('select count(*) from categories').fetchone()[0]); \
print('activities', c.execute('select count(*) from canonical_activities').fetchone()[0]); \
print('offers', c.execute('select count(*) from offers').fetchone()[0]);"
🧠 AI Behavior Notes

Categories are NOT predefined

LLM creates new categories when needed

Existing categories are reused intelligently

Similar names across files are merged globally

Offers remain separate to allow price comparison

🔒 Safety & Reliability

LLM calls are cached

Automatic retry & backoff on rate limits

Fallback logic ensures pipeline never crashes

Duplicate offers blocked via DB constraints

🛣 Roadmap (Optional Enhancements)

REST APIs to query data (/offers, /categories)

Batch LLM calls to reduce cost

Confidence scoring & review UI

Support for CSV ingestion

Support for additional tourist platforms

📌 Summary

This project delivers a production-grade, automated, AI-driven tourist data unification pipeline designed for scalability, correctness, and real-world messy data.

Once running, no manual intervention is required.