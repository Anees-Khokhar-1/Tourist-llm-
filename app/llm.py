import os
import json
import time
import requests
import socket
import re
from typing import Dict, Any, List

# -----------------------------
# Network hardening (Windows)
# -----------------------------
socket.setdefaulttimeout(60)
os.environ["NO_PROXY"] = "*"
os.environ.pop("HTTP_PROXY", None)
os.environ.pop("HTTPS_PROXY", None)
os.environ.pop("http_proxy", None)
os.environ.pop("https_proxy", None)

from app.config import settings
from app.repo import (
    get_existing_main_category_names,
    upsert_category,
)

# =========================================================
# HELPERS
# =========================================================

class OpenAIError(Exception):
    pass


def extract_json(text: str) -> str:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return match.group(0)
    return text.strip()


# =========================================================
# OPENAI CALL
# =========================================================

def call_openai(
    system_prompt: str,
    user_prompt: str,
    max_retries: int = 3,
    max_tokens: int = 700,
) -> str:

    url = "https://api.openai.com/v1/chat/completions"

    headers = {
        "Authorization": f"Bearer {settings.openai_api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": settings.openai_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
        "max_tokens": max_tokens,
    }

    for attempt in range(1, max_retries + 1):
        try:
            r = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=60,
                proxies={},
                verify=True,
            )

            if r.status_code == 429:
                raise OpenAIError("Quota exceeded. Check billing.")

            if r.status_code >= 500:
                time.sleep(2 ** attempt)
                continue

            r.raise_for_status()

            data = r.json()
            content = data["choices"][0]["message"]["content"].strip()

            if not content:
                raise OpenAIError("Empty OpenAI response")

            return content

        except Exception as e:
            if attempt == max_retries:
                raise OpenAIError(str(e))
            time.sleep(2 ** attempt)

    raise OpenAIError("OpenAI failed after retries")


# =========================================================
# CATEGORY SEED (MAIN CATEGORIES ONLY)
# =========================================================

CATEGORY_SEED_PROMPT = """
Create reusable tourist attraction main categories.

Examples:
Food, Historical / Cultural, Desert Safari, City Tours,
Water Activities, Theme Parks, Observation Decks,
Cruises, Adventure Activities, Museums, Wildlife, Nature.

Rules:
- Only broad reusable MAIN categories
- Do not include subcategories
- Short and clean names
- Return JSON only:
{ "categories": ["..."] }
"""


def seed_categories_if_empty(conn) -> List[str]:
    existing = get_existing_main_category_names(conn)
    if existing:
        return existing

    raw = call_openai(
        "You are a tourism taxonomy engine.",
        CATEGORY_SEED_PROMPT,
        max_tokens=300,
    )

    clean = extract_json(raw)

    try:
        parsed = json.loads(clean)
    except Exception:
        raise OpenAIError(f"Invalid JSON from OpenAI: {raw}")

    categories = [
        str(c).strip()
        for c in parsed.get("categories", [])
        if str(c).strip()
    ]

    categories = list(dict.fromkeys(categories))

    for c in categories:
        upsert_category(conn, c, created_by_llm=True)

    return get_existing_main_category_names(conn)


# =========================================================
# ACTIVITY CLASSIFICATION
# =========================================================

def classify_cluster(
    conn,
    cluster_payload: Dict[str, Any],
    existing_categories: List[str],
) -> Dict[str, Any]:

    existing_subcategories: List[str] = []

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT name
                FROM categories
                WHERE parent_id IS NOT NULL
                ORDER BY name
            """)
            rows = cur.fetchall()

        existing_subcategories = [r["name"] for r in rows]

    except Exception:
        existing_subcategories = []

    prompt = f"""
Existing MAIN categories:
{json.dumps(existing_categories, ensure_ascii=False)}

Existing subcategories:
{json.dumps(existing_subcategories, ensure_ascii=False)}

Activity data:
{json.dumps(cluster_payload, ensure_ascii=False)}

Task:
1. Choose the best existing MAIN category if possible.
2. Choose ONLY ONE best subcategory.
3. Reuse existing category/subcategory if similar.
4. Create a new one only if absolutely necessary.

Rules:
- Main category must be broad and reusable
- Subcategory must be simple, clean, and reusable
- Do NOT create more than one subcategory
- Do NOT create booking terms
- Do NOT create marketing words
- Do NOT create noisy duplicates
- Keep subcategory short and human-friendly

Bad subcategories:
Skip the Line
Retail Credit
Discount
Offer
Ticket
General Experience
Special Deal
Priority Entry

Good subcategories:
Camel Ride
Quad Bike
Dinner Cruise
City Sightseeing
Art Museum
Water Park
Jet Ski
Dune Bashing

Return JSON only:
{{
  "canonical_activity_name": "",
  "main_category": "",
  "subcategory": "",
  "tags": [],
  "confidence": 0.0
}}
"""

    try:
        raw = call_openai(
            "You classify tourist attractions into clean reusable categories and subcategories.",
            prompt,
            max_tokens=500,
        )

        clean = extract_json(raw)
        result = json.loads(clean)

    except Exception as e:
        print("LLM ERROR:", e)

        first_name = (
            cluster_payload.get("activity_names", ["Unknown"])[0]
            if cluster_payload.get("activity_names")
            else "Unknown"
        )

        result = {
            "canonical_activity_name": first_name,
            "main_category": "Uncategorized",
            "subcategory": first_name,
            "tags": [],
            "confidence": 0.0,
        }

    result["canonical_activity_name"] = (
        result.get("canonical_activity_name") or "Unknown"
    ).strip()

    result["main_category"] = (
        result.get("main_category") or "Uncategorized"
    ).strip()

    result["subcategory"] = (
        result.get("subcategory") or result["canonical_activity_name"]
    ).strip()

    tags = result.get("tags") or []
    clean_tags = []
    seen = set()
    for t in tags:
        tt = str(t).strip().lower()
        if not tt or tt in seen:
            continue
        seen.add(tt)
        clean_tags.append(tt)

    result["tags"] = clean_tags[:8]

    try:
        conf = float(result.get("confidence", 0.0))
    except Exception:
        conf = 0.0

    result["confidence"] = max(0.0, min(1.0, conf))

    return result