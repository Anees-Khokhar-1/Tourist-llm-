import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    # =========================
    # MISTRAL
    # =========================
    mistral_api_key: str = os.getenv("MISTRAL_API_KEY", "")
    mistral_model: str = os.getenv("MISTRAL_MODEL", "ministral-3b-latest")

    # =========================
    # DATABASE (Supabase PostgreSQL)
    # =========================
    database_url: str = os.getenv("DATABASE_URL", "")

    # =========================
    # DATA DIRECTORIES
    # =========================
    data_dir: str = os.getenv("DATA_DIR", "./data")
    raw_dir: str = os.getenv("RAW_DIR", "./data/raw")
    processed_dir: str = os.getenv("PROCESSED_DIR", "./data/processed")
    exports_dir: str = os.getenv("EXPORTS_DIR", "./data/exports")
    llm_cache_dir: str = os.getenv("LLM_CACHE_DIR", "./data/llm_cache")

    # =========================
    # WATCHER
    # =========================
    watch_poll_seconds: int = int(os.getenv("WATCH_POLL_SECONDS", "2"))

    # =========================
    # FUZZY MATCHING
    # =========================
    category_fuzzy_threshold: float = float(
        os.getenv("CATEGORY_FUZZY_THRESHOLD", "0.88")
    )

    canonical_fuzzy_threshold: float = float(
        os.getenv("CANONICAL_FUZZY_THRESHOLD", "0.90")
    )


settings = Settings()


# ==========================================================
# ENSURE PROJECT DIRECTORIES
# ==========================================================
def ensure_dirs() -> None:

    for p in [
        settings.data_dir,
        settings.raw_dir,
        settings.processed_dir,
        settings.exports_dir,
        settings.llm_cache_dir,
    ]:
        os.makedirs(p, exist_ok=True)