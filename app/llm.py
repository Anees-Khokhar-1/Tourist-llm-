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

class LLMError(Exception):
    pass


def strip_label_prefix(name: str) -> str:
    """Remove 'New Subcategory:', 'New Category:', or similar label prefixes from LLM output."""
    prefixes = ["New Subcategory:", "New Category:", "Subcategory:", "Category:"]
    cleaned = name.strip()
    for prefix in prefixes:
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):].strip()
    return cleaned


def extract_json(text: str) -> str:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return match.group(0)
    return text.strip()


# =========================================================
# LLM CALL (Mistral)
# =========================================================

def call_llm(
    system_prompt: str,
    user_prompt: str,
    max_retries: int = 3,
    max_tokens: int = 700,
) -> str:

    url = "https://api.mistral.ai/v1/chat/completions"

    headers = {
        "Authorization": f"Bearer {settings.mistral_api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": settings.mistral_model,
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
                raise LLMError("Quota exceeded. Check billing.")

            if r.status_code >= 500:
                time.sleep(2 ** attempt)
                continue

            r.raise_for_status()

            data = r.json()
            content = data["choices"][0]["message"]["content"].strip()

            if not content:
                raise LLMError("Empty LLM response")

            return content

        except Exception as e:
            if attempt == max_retries:
                raise LLMError(str(e))
            time.sleep(2 ** attempt)

    raise LLMError("LLM call failed after retries")


# =========================================================
# CATEGORY SEED (MAIN CATEGORIES ONLY)
# =========================================================

# Reference list for LLM prompt guidance. NOT inserted into DB.
# Categories are only created when activities actually use them.
REFERENCE_CATEGORIES = [
    "Adventure", "Cruises", "City Tours", "Nature",
    "Iconic Landmarks", "Museums", "Water Activities",
    "Wildlife", "Culture", "Theme Parks"
]


def seed_categories_if_empty(conn) -> List[str]:
    """Return existing main category names, or reference list for LLM guidance."""
    existing = get_existing_main_category_names(conn)
    if existing:
        return existing
    # Return reference list for LLM prompt — NOT inserted into DB
    return REFERENCE_CATEGORIES.copy()


# =========================================================
# ACTIVITY CLASSIFICATION
# =========================================================

def classify_cluster(
    conn,
    cluster_payload: Dict[str, Any],
    existing_categories: List[str],
    discovered_taxonomy: Dict[str, List[str]] | None = None
) -> Dict[str, Any]:

    taxonomy: Dict[str, List[str]] = {}

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT 
                    main.name as main_name, 
                    sub.name as sub_name
                FROM categories sub
                JOIN categories main ON sub.parent_id = main.id
                ORDER BY main.name, sub.name
            """)
            rows = cur.fetchall()

        for r in rows:
            m = r["main_name"]
            s = r["sub_name"]
            if m not in taxonomy:
                taxonomy[m] = []
            if s not in taxonomy[m]:
                taxonomy[m].append(s)

    except Exception:
        pass
        
    # Merge continuously discovered taxonomy from runtime pipeline processing
    if discovered_taxonomy:
        for m, subs in discovered_taxonomy.items():
            if m not in taxonomy:
                taxonomy[m] = []
            for s in subs:
                if s not in taxonomy[m]:
                    taxonomy[m].append(s)

    prompt = f"""
Existing Taxonomy (Main Category -> Subcategories):
{json.dumps(taxonomy, ensure_ascii=False) if taxonomy else "{}"}

Fallback MAIN categories (Use these if no matching Main Category is in the taxonomy):
{json.dumps(existing_categories, ensure_ascii=False)}

Activity data:
{json.dumps(cluster_payload, ensure_ascii=False)}

Task:
1. Choose the best existing MAIN category.
2. Choose ONLY ONE best subcategory.
3. Reuse existing category/subcategory EXACTLY as written in the Taxonomy if they fit. Do not create duplicates or synonyms (e.g. use "Go Karting" if it exists, do not create "Go-Karting").
4. Ensure the subcategory makes logical sense under the chosen Main Category.
5. Create a new subcategory ONLY if absolutely necessary.

Rules:
- Main category must be broad and reusable
- Subcategory must be simple, clean, and reusable
- Do NOT prefix the subcategory with "New Subcategory:" or any other labels
- Do NOT create more than six subcategories
- Do NOT create booking terms
- Do NOT create marketing words
- Do NOT create noisy duplicates (check the taxonomy carefully)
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
        raw = call_llm(
            "You classify tourist attractions into clean reusable categories and subcategories.",
            prompt,
            max_tokens=500,
        )

        clean = extract_json(raw)
        result: Dict[str, Any] = dict(json.loads(clean))

    except Exception as e:
        print("LLM ERROR:", e)

        first_name = (
            cluster_payload.get("activity_names", ["Unknown"])[0]
            if cluster_payload.get("activity_names")
            else "Unknown"
        )

        result: Dict[str, Any] = {
            "canonical_activity_name": first_name,
            "main_category": "Uncategorized",
            "subcategory": first_name,
            "tags": [],
            "confidence": 0.0,
        }

    result["canonical_activity_name"] = str(
        result.get("canonical_activity_name") or "Unknown"
    ).strip()

    result["main_category"] = strip_label_prefix(str(
        result.get("main_category") or "Uncategorized"
    ).strip())

    result["subcategory"] = strip_label_prefix(str(
        result.get("subcategory") or result["canonical_activity_name"]
    ).strip())

    tags = result.get("tags") or []
    clean_tags: List[str] = []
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