import json
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
from rapidfuzz import fuzz
from app.config import settings


# ==========================================================
# UTILITIES
# ==========================================================
def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_text(text: str) -> str:
    return " ".join((text or "").strip().split())


# ==========================================================
# CATEGORY LOGIC (MAIN CATEGORIES)
# ==========================================================
def get_all_main_categories(conn) -> List[Dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute("""
            SELECT id, name, usage_count
            FROM categories
            WHERE parent_id IS NULL
            ORDER BY name
        """)
        rows = cur.fetchall()
    return rows


def get_existing_main_category_names(conn) -> List[str]:
    with conn.cursor() as cur:
        cur.execute("""
            SELECT name
            FROM categories
            WHERE parent_id IS NULL
            ORDER BY name
        """)
        rows = cur.fetchall()
    return [r["name"] for r in rows]


def find_main_category_by_fuzzy(conn, category_name: str) -> Optional[Dict[str, Any]]:
    target = normalize_text(category_name).lower()
    if not target:
        return None

    cats = get_all_main_categories(conn)
    best = None
    best_score = 0.0

    for c in cats:
        score = fuzz.token_sort_ratio(target, c["name"].lower()) / 100.0
        if score > best_score:
            best_score = score
            best = c

    if best and best_score >= settings.category_fuzzy_threshold:
        return best

    return None


def upsert_category(conn, category_name: str, created_by_llm: bool) -> int:
    category_name = normalize_text(category_name)
    if not category_name:
        category_name = "Uncategorized"

    with conn.cursor() as cur:

        cur.execute("""
            SELECT id
            FROM categories
            WHERE name = %s AND parent_id IS NULL
        """, (category_name,))
        row = cur.fetchone()

        if row:
            cur.execute("""
                UPDATE categories
                SET usage_count = usage_count + 1
                WHERE id = %s
            """, (row["id"],))
            conn.commit()
            return int(row["id"])

        fuzzy = find_main_category_by_fuzzy(conn, category_name)

        if fuzzy:
            cur.execute("""
                UPDATE categories
                SET usage_count = usage_count + 1
                WHERE id = %s
            """, (fuzzy["id"],))
            conn.commit()
            return int(fuzzy["id"])

        cur.execute("""
            INSERT INTO categories(name, parent_id, level, created_by_llm, created_at, usage_count)
            VALUES(%s, NULL, 1, %s, %s, 1)
            RETURNING id
        """, (category_name, 1 if created_by_llm else 0, utc_now_iso()))

        new_id = cur.fetchone()["id"]
        conn.commit()

    return int(new_id)


# ==========================================================
# SUBCATEGORY LOGIC
# ==========================================================
BAD_SUBCATEGORY_WORDS = {
    "ticket", "tickets", "discount", "offer",
    "special offer", "priority entry", "skip the line",
    "retail credit", "voucher", "deal", "entry", "admission",
}


def get_existing_subcategory_names(conn, parent_id: int) -> List[str]:
    with conn.cursor() as cur:
        cur.execute("""
            SELECT name
            FROM categories
            WHERE parent_id = %s
            ORDER BY name
        """, (parent_id,))
        rows = cur.fetchall()
    return [r["name"] for r in rows]


def find_subcategory_by_fuzzy(conn, subcategory_name: str, parent_id: int) -> Optional[Dict[str, Any]]:
    target = normalize_text(subcategory_name).lower()
    if not target:
        return None

    with conn.cursor() as cur:
        cur.execute("""
            SELECT id, name
            FROM categories
            WHERE parent_id = %s
        """, (parent_id,))
        rows = cur.fetchall()

    best = None
    best_score = 0.0

    for r in rows:
        score = fuzz.token_sort_ratio(target, r["name"].lower()) / 100.0
        if score > best_score:
            best_score = score
            best = r

    if best and best_score >= settings.category_fuzzy_threshold:
        return best

    return None


def upsert_subcategory(conn, subcategory_name: str, parent_id: int, created_by_llm: bool = True) -> int:
    subcategory_name = normalize_text(subcategory_name)

    if not subcategory_name:
        return -1

    if subcategory_name.lower() in BAD_SUBCATEGORY_WORDS:
        return -1

    with conn.cursor() as cur:

        cur.execute("""
            SELECT id
            FROM categories
            WHERE name = %s AND parent_id = %s
        """, (subcategory_name, parent_id))

        row = cur.fetchone()

        if row:
            cur.execute("""
                UPDATE categories
                SET usage_count = usage_count + 1
                WHERE id = %s
            """, (row["id"],))
            conn.commit()
            return int(row["id"])

        fuzzy = find_subcategory_by_fuzzy(conn, subcategory_name, parent_id)

        if fuzzy:
            cur.execute("""
                UPDATE categories
                SET usage_count = usage_count + 1
                WHERE id = %s
            """, (fuzzy["id"],))
            conn.commit()
            return int(fuzzy["id"])

        cur.execute("""
            SELECT COUNT(*) AS c
            FROM categories
            WHERE parent_id = %s
        """, (parent_id,))

        count_row = cur.fetchone()

        if count_row and int(count_row["c"]) >= 7:

            cur.execute("""
                SELECT id
                FROM categories
                WHERE parent_id = %s
                ORDER BY usage_count DESC, name ASC
                LIMIT 1
            """, (parent_id,))

            existing = cur.fetchone()

            if existing:
                return int(existing["id"])

            return -1

        cur.execute("""
            INSERT INTO categories(name, parent_id, level, created_by_llm, created_at, usage_count)
            VALUES(%s, %s, 2, %s, %s, 1)
            RETURNING id
        """, (
            subcategory_name,
            parent_id,
            1 if created_by_llm else 0,
            utc_now_iso(),
        ))

        new_id = cur.fetchone()["id"]
        conn.commit()

    return int(new_id)


# ==========================================================
# SOURCE
# ==========================================================
def insert_source(conn, source_name: str, file_name: str, source_type: str) -> int:
    with conn.cursor() as cur:

        cur.execute("""
            INSERT INTO sources(source_name, file_name, source_type, ingested_at)
            VALUES(%s,%s,%s,%s)
            RETURNING id
        """, (source_name, file_name, source_type, utc_now_iso()))

        new_id = cur.fetchone()["id"]
        conn.commit()

    return int(new_id)


# ==========================================================
# CANONICAL ACTIVITIES
# ==========================================================
def insert_or_get_canonical_activity(
    conn,
    canonical_name: str,
    category_id: int,
    tags: list,
    confidence: float,
) -> int:

    canonical_name = normalize_text(canonical_name)

    tags_str = ",".join(tags or [])

    with conn.cursor() as cur:

        # Check if canonical activity already exists
        cur.execute("""
            SELECT id, tags, confidence
            FROM canonical_activities
            WHERE canonical_name = %s
            AND category_id = %s
        """, (canonical_name, category_id))

        row = cur.fetchone()

        if row:

            existing_tags = set((row["tags"] or "").split(","))
            new_tags = set(tags or [])

            merged_tags = ",".join(sorted(existing_tags | new_tags))

            cur.execute("""
                UPDATE canonical_activities
                SET tags = %s,
                    confidence = %s
                WHERE id = %s
            """, (
                merged_tags,
                max(confidence, row["confidence"] or 0),
                row["id"]
            ))

            conn.commit()

            return int(row["id"])

        # Insert new canonical activity
        cur.execute("""
            INSERT INTO canonical_activities(
                canonical_name,
                category_id,
                tags,
                confidence,
                created_at
            )
            VALUES(%s,%s,%s,%s,%s)
            RETURNING id
        """, (
            canonical_name,
            category_id,
            tags_str,
            confidence,
            utc_now_iso()
        ))

        new_id = cur.fetchone()["id"]

        conn.commit()

        return int(new_id)
    
# ==========================================================
# ACTIVITY LINK
# ==========================================================
def link_activity_subcategory(conn, canonical_activity_id: int, subcategory_id: int) -> None:

    if canonical_activity_id <= 0 or subcategory_id <= 0:
        return

    with conn.cursor() as cur:

        cur.execute("""
            INSERT INTO activity_subcategories(
                canonical_activity_id, subcategory_id, created_at
            )
            VALUES(%s,%s,%s)
            ON CONFLICT DO NOTHING
        """, (
            canonical_activity_id,
            subcategory_id,
            utc_now_iso(),
        ))

    conn.commit()


# ==========================================================
# OFFER INSERT
# ==========================================================
def insert_offer(conn, source_id: int, canonical_activity_id: int, offer: Dict[str, Any]) -> int:

    try:

        with conn.cursor() as cur:

            cur.execute("""
                INSERT INTO offers(
                    source_id, canonical_activity_id, raw_activity_name, description,
                    price_amount, price_currency, duration_minutes, location_text,
                    external_id, url, created_at
                )
                VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id
            """, (
                source_id,
                canonical_activity_id,
                (offer.get("raw_activity_name") or "")[:500],
                offer.get("description"),
                offer.get("price_amount"),
                offer.get("price_currency"),
                offer.get("duration_minutes"),
                offer.get("location_text"),
                offer.get("external_id"),
                offer.get("url"),
                utc_now_iso(),
            ))

            new_id = cur.fetchone()["id"]

        conn.commit()

        return int(new_id)

    except Exception as e:

        print("Offer insert error:", e)
        return -1