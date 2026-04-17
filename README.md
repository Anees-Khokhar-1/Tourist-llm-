# 🌍 Tourism Intelligence Pipeline

An end-to-end data pipeline that ingests raw tourism activity data from multiple sources (Booking.com, Groupon, Headout, etc.), classifies them into categories using **OpenAI GPT**, ranks them by tag frequency, enriches with ML insights, and serves the results via a **FastAPI** web application backed by **Supabase (PostgreSQL)**.

---

## 📋 Table of Contents

- [Architecture](#-architecture)
- [Project Structure](#-project-structure)
- [Pipeline Flow](#-pipeline-flow)
- [Installation](#-installation)
- [Configuration](#-configuration)
- [Usage](#-usage)
- [API Endpoints](#-api-endpoints)
- [Modules Reference](#-modules-reference)
- [Data Schema](#-data-schema)
- [Tech Stack](#-tech-stack)

---

## 🏗 Architecture

```
┌──────────────┐     ┌──────────────┐     ┌──────────────────┐     ┌──────────────┐
│  Raw JSON    │────▶│  Ingestion   │────▶│  LLM Tagging &   │────▶│  Analytics   │
│  (data/raw/) │     │  & Cleaning  │     │  Classification  │     │  & Ranking   │
└──────────────┘     └──────────────┘     └──────────────────┘     └──────┬───────┘
                                                                          │
       ┌──────────────┐     ┌──────────────┐     ┌──────────────┐         │
       │  FastAPI UI  │◀────│  Supabase    │◀────│  ML          │◀────────┘
       │  (Web App)   │     │  (Database)  │     │  Enrichment  │
       └──────────────┘     └──────────────┘     └──────────────┘
```

---

## 📁 Project Structure

```
tourist-llm/
├── app/                        # Core pipeline modules
│   ├── config.py               # Settings loaded from .env
│   ├── ingest.py               # Multi-source JSON parsers (Booking, Groupon, Headout, Generic)
│   ├── clean.py                # Data cleaning, deduplication, currency normalization
│   ├── canonical.py            # Fuzzy-matching based activity clustering
│   ├── llm.py                  # OpenAI GPT classification (categories, subcategories, tags)
│   ├── pipeline.py             # Main data pipeline (ingest → clean → cluster → classify → CSV)
│   ├── db.py                   # Database schema, migrations, and query functions
│   ├── repo.py                 # Repository layer (CRUD for categories, activities, offers)
│   ├── orchestrator.py         # Full pipeline orchestrator (startup automation)
│   ├── watcher.py              # Raw file detection and archiving
│   ├── file_watcher.py         # Watchdog-based live file monitor
│   ├── export.py               # CSV export utilities
│   ├── cli_dashboard.py        # Terminal UI with colored output and progress bars
│   └── utils_hash.py           # Stable hashing utility
│
├── analytics/                  # Data analytics modules
│   ├── dataset_loader.py       # CSV dataset loader with type coercion
│   ├── data_quality.py         # Missing values, duplicates, completeness checks
│   ├── price_analysis.py       # Price comparison across activities and sources
│   ├── tag_analysis.py         # Tag frequency analysis across categories
│   ├── category_analysis.py    # Category distribution and average pricing
│   ├── source_analysis.py      # Source distribution analysis
│   └── ranking.py              # Category & subcategory ranking by tag frequency
│
├── ml/                         # Machine learning modules
│   ├── preprocessing.py        # Text field preprocessing for ML
│   ├── clustering.py           # TF-IDF + KMeans activity clustering
│   ├── price_bands.py          # Quantile-based price band classification
│   └── anomaly_detection.py    # IQR-based price anomaly detection
│
├── scripts/                    # Orchestration scripts
│   ├── run_analytics.py        # Runs all analytics + ranking
│   ├── run_ml.py               # Runs ML enrichment pipeline
│   ├── load_to_supabase.py     # Loads enriched data into Supabase PostgreSQL
│   ├── generate_dataset.py     # Synthetic dataset generation (development)
│   └── health_check.py         # System health check utility
│
├── templates/
│   └── category_template.html  # Jinja2 HTML template for the web UI
│
├── data/
│   ├── raw/                    # Drop raw JSON files here (auto-processed)
│   ├── processed/              # Archived raw JSON files (moved after processing)
│   ├── exports/                # All pipeline CSVs (final_dataset.csv, ranked, ML-enriched)
│   └── llm_cache/              # Cached LLM responses
│
├── main.py                     # FastAPI application entry point
├── requirements.txt            # Python dependencies
├── .env                        # Environment variables (not committed)
└── .gitignore
```

---

## 🔄 Pipeline Flow

The pipeline processes tourism data in **6 sequential stages**:

### Stage 1 — Ingestion & Cleaning
- Reads raw JSON files from `data/raw/`
- Auto-detects source format (Booking, Groupon, Headout, or Generic)
- Cleans text, normalizes currencies, deduplicates offers

### Stage 2 — LLM Classification
- Clusters similar activities using fuzzy matching (RapidFuzz)
- Sends clusters to **OpenAI GPT** for:
  - Category assignment (Adventure, Culture, Museums, etc.)
  - Subcategory assignment (Camel Ride, City Sightseeing, etc.)
  - Tag generation (desert safari, landmark, cruise, etc.)
- Saves result as `data/exports/final_dataset.csv`

### Stage 3 — Analytics & Ranking
- Runs data quality checks, price analysis, tag frequency analysis
- **Ranks categories** by total tag frequency (most tags = Rank 1)
- **Ranks subcategories** within each category by tag frequency
- Saves `data/exports/final_dataset_ranked.csv` with `category_rank` and `subcategory_rank` columns

### Stage 4 — ML Enrichment
- TF-IDF vectorization + KMeans clustering 
- Price band classification (budget / standard / premium / luxury)
- IQR-based price anomaly detection
- Saves `data/exports/final_dataset_ranked.csv` with ML columns

### Stage 5 — Database Sync
- Loads the enriched dataset into **Supabase (PostgreSQL)**
- Creates/updates categories, subcategories, canonical activities, and offers
- Writes `tag_rank` values for ordered display in the UI

### Stage 6 — Web Application
- **FastAPI** serves the data via API endpoints and an HTML dashboard
- Categories displayed ranked by tag frequency (most popular first)
- Subcategories ordered within each category
- Search across activities, tags, and categories

---

## 🛠 Installation

### Prerequisites
- **Python 3.11+**
- **PostgreSQL** database (Supabase recommended)
- **OpenAI API key** (GPT-4.1-mini or similar)

### Setup

```bash
# Clone the repository
git clone 
cd tourist-llm

# Create virtual environment
python -m venv .venv

# Activate it
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

## ⚙ Configuration

Create a `.env` file in the project root:

```env
# OpenAI
OPENAI_API_KEY=sk-your-api-key-here
OPENAI_MODEL=gpt-4.1-mini

# Database (Supabase PostgreSQL)
DATABASE_URL=postgresql://user:password@host:port/dbname?sslmode=require

# Data Directories
DATA_DIR=./data
RAW_DIR=./data/raw
PROCESSED_DIR=./data/processed
EXPORTS_DIR=./data/exports
LLM_CACHE_DIR=./data/llm_cache

# Watcher
WATCH_POLL_SECONDS=2

# Fuzzy Matching Thresholds
CATEGORY_FUZZY_THRESHOLD=0.88
CANONICAL_FUZZY_THRESHOLD=0.90
```

---

## 🚀 Usage

### Start the Server

```bash
uvicorn main:app --reload
```

The server starts on `http://127.0.0.1:8000` and automatically:
1. Initializes the database schema
2. Scans `data/raw/` for new JSON files
3. Runs the full pipeline (ingest → classify → rank → ML → database)
4. Starts a file watcher for live ingestion of new files

### Run Pipeline Steps Individually

```bash
# Run only analytics + ranking
python scripts/run_analytics.py

# Run only ML enrichment
python scripts/run_ml.py

# Load data into Supabase
python scripts/load_to_supabase.py
```

### Add New Data

Simply drop a JSON file into `data/raw/` — the file watcher will auto-detect and process it through the full pipeline.

### Reset Database

```bash
python reset_db.py
```

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | HTML dashboard showing ranked categories |
| `GET` | `/status` | Server health and dataset status |
| `GET` | `/categories` | List all main categories (ranked by tag frequency) |
| `GET` | `/categories/{id}/subcategories` | Subcategories within a category (ranked) |
| `GET` | `/subcategory/{id}/activities` | Activities with best price offers |
| `GET` | `/search?q=query` | Search activities, tags, and categories |
| `POST` | `/pipeline/run` | Trigger the ingestion pipeline |
| `POST` | `/analytics/run` | Trigger analytics + ranking |
| `POST` | `/ml/run` | Trigger ML enrichment |
| `POST` | `/database/load` | Load enriched data into Supabase |

---

## 📦 Modules Reference

### `app/` — Core Pipeline

| Module | Purpose |
|--------|---------|
| `ingest.py` | Parses raw JSON from Booking, Groupon, Headout, or any generic format |
| `clean.py` | Normalizes currencies, cleans text, deduplicates offers |
| `canonical.py` | Groups similar activities using fuzzy matching |
| `llm.py` | Classifies activity clusters via OpenAI GPT into categories/subcategories/tags |
| `pipeline.py` | Orchestrates: ingest → clean → cluster → classify → export CSV |
| `db.py` | PostgreSQL schema creation, migrations, and UI query functions |
| `repo.py` | CRUD operations with fuzzy-match deduplication for categories and activities |
| `orchestrator.py` | Full startup pipeline: file detection → pipeline → analytics → ML → DB sync |
| `file_watcher.py` | Watchdog-based live monitoring of `data/raw/` for new JSON files |

### `analytics/` — Data Analytics

| Module | Purpose |
|--------|---------|
| `ranking.py` | Ranks categories and subcategories by tag frequency |
| `tag_analysis.py` | Counts tag frequencies across categories |
| `price_analysis.py` | Compares prices across activities and sources |
| `data_quality.py` | Checks for missing values, duplicates, data completeness |
| `category_analysis.py` | Category distribution and average pricing statistics |

### `ml/` — Machine Learning

| Module | Purpose |
|--------|---------|
| `clustering.py` | TF-IDF vectorization + KMeans clustering of activities |
| `price_bands.py` | Quantile-based classification into budget/standard/premium/luxury |
| `anomaly_detection.py` | IQR method to detect unusual pricing |

---

## 🗃 Data Schema

### CSV Output Columns

```
canonical_name          — Normalized activity name
raw_activity_name       — Original name from source
category                — Main category (e.g., Adventure)
subcategory             — Subcategory (e.g., Camel Ride)
tags                    — Comma-separated tags
description             — Activity description
source_name             — Data source (Booking, Groupon, Headout)
price_amount            — Price value
price_currency          — Currency code (AED, USD, EUR)
location_text           — Location string
external_id             — Source-specific ID
url                     — Booking URL
category_rank           — Rank by tag frequency (1 = most popular)
subcategory_rank        — Rank within parent category
cluster_id              — ML cluster assignment
price_band              — budget / standard / premium / luxury
anomaly_score           — IQR distance score
is_price_anomaly        — Boolean anomaly flag
```

### Database Tables

| Table | Purpose |
|-------|---------|
| `sources` | Data sources (Booking, Groupon, Headout) |
| `categories` | Hierarchical categories with `parent_id`, `tag_rank`, `usage_count` |
| `canonical_activities` | Deduplicated activities linked to a category |
| `activity_subcategories` | Many-to-many mapping between activities and subcategories |
| `offers` | Individual price offers from different sources |
| `llm_cache` | Cached OpenAI responses to avoid duplicate API calls |

---

## 🧰 Tech Stack

| Component | Technology |
|-----------|-----------|
| **Language** | Python 3.11+ |
| **Web Framework** | FastAPI + Uvicorn |
| **Templates** | Jinja2 HTML |
| **Database** | Supabase (PostgreSQL) via `psycopg` |
| **LLM** | OpenAI GPT-4.1-mini |
| **ML** | scikit-learn (TF-IDF, KMeans, IQR) |
| **NLP** | RapidFuzz (fuzzy string matching) |
| **Data** | pandas, NumPy |
| **File Watching** | watchdog |
| **CLI** | tqdm progress bars, ANSI colors |

---

## 📄 License

This project is private.