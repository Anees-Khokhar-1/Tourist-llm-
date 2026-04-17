import psycopg
from psycopg.rows import dict_row
from typing import Optional
from app.config import settings, ensure_dirs


# ==========================================================
# CONNECTION
# ==========================================================
def get_conn():
    ensure_dirs()

    conn = psycopg.connect(
        settings.database_url,
        row_factory=dict_row,
        connect_timeout=20,
        autocommit=True
    )

    return conn


# ==========================================================
# DATABASE SCHEMA
# ==========================================================
def init_db(conn: Optional[psycopg.Connection] = None) -> None:

    own_conn = False

    if conn is None:
        conn = get_conn()
        own_conn = True

    with conn.cursor() as cur:

        # ==========================================================
        # SOURCES
        # ==========================================================
        cur.execute("""
        CREATE TABLE IF NOT EXISTS sources (
            id BIGSERIAL PRIMARY KEY,
            source_name TEXT NOT NULL,
            file_name TEXT NOT NULL,
            source_type TEXT NOT NULL,
            ingested_at TEXT NOT NULL
        );
        """)

        cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_sources_type
        ON sources(source_type);
        """)

        # ==========================================================
        # CATEGORIES
        # ==========================================================
        cur.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id BIGSERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            parent_id BIGINT,
            level INTEGER NOT NULL,
            created_by_llm INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            usage_count INTEGER NOT NULL DEFAULT 0,

            CONSTRAINT uq_categories UNIQUE(name, parent_id),

            CONSTRAINT fk_categories_parent
                FOREIGN KEY(parent_id)
                REFERENCES categories(id)
                ON DELETE CASCADE
        );
        """)

        cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_categories_parent
        ON categories(parent_id);
        """)

        cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_categories_usage
        ON categories(usage_count DESC);
        """)

        # ==========================================================
        # CANONICAL ACTIVITIES
        # ==========================================================
        cur.execute("""
        CREATE TABLE IF NOT EXISTS canonical_activities (
            id BIGSERIAL PRIMARY KEY,
            canonical_name TEXT NOT NULL,
            category_id BIGINT NOT NULL,
            tags TEXT,
            confidence DOUBLE PRECISION,
            created_at TEXT NOT NULL,

            CONSTRAINT fk_canonical_category
                FOREIGN KEY(category_id)
                REFERENCES categories(id)
                ON DELETE CASCADE
        );
        """)

        cur.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_canonical
        ON canonical_activities(canonical_name, category_id);
        """)

        cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_canonical_category
        ON canonical_activities(category_id);
        """)

        # ==========================================================
        # ACTIVITY ↔ SUBCATEGORY
        # ==========================================================
        cur.execute("""
        CREATE TABLE IF NOT EXISTS activity_subcategories (
            canonical_activity_id BIGINT NOT NULL,
            subcategory_id BIGINT NOT NULL,
            created_at TEXT NOT NULL,

            CONSTRAINT uq_activity_subcategory
                UNIQUE(canonical_activity_id, subcategory_id),

            CONSTRAINT fk_acs_activity
                FOREIGN KEY(canonical_activity_id)
                REFERENCES canonical_activities(id)
                ON DELETE CASCADE,

            CONSTRAINT fk_acs_subcategory
                FOREIGN KEY(subcategory_id)
                REFERENCES categories(id)
                ON DELETE CASCADE
        );
        """)

        cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_activity_subcategory
        ON activity_subcategories(subcategory_id);
        """)

        # ==========================================================
        # OFFERS
        # ==========================================================
        cur.execute("""
        CREATE TABLE IF NOT EXISTS offers (
            id BIGSERIAL PRIMARY KEY,
            source_id BIGINT NOT NULL,
            canonical_activity_id BIGINT NOT NULL,
            raw_activity_name TEXT NOT NULL,
            description TEXT,
            price_amount DOUBLE PRECISION,
            price_currency TEXT,
            duration_minutes INTEGER,
            location_text TEXT,
            external_id TEXT,
            url TEXT,
            created_at TEXT NOT NULL,

            CONSTRAINT fk_offers_source
                FOREIGN KEY(source_id)
                REFERENCES sources(id)
                ON DELETE CASCADE,

            CONSTRAINT fk_offers_canonical
                FOREIGN KEY(canonical_activity_id)
                REFERENCES canonical_activities(id)
                ON DELETE CASCADE
        );
        """)

        cur.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_offer
        ON offers(
            source_id,
            external_id,
            raw_activity_name,
            price_amount,
            price_currency
        );
        """)

        cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_offers_canonical
        ON offers(canonical_activity_id);
        """)

        # ==========================================================
        # LLM CACHE
        # ==========================================================
        cur.execute("""
        CREATE TABLE IF NOT EXISTS llm_cache (
            id BIGSERIAL PRIMARY KEY,
            cache_key TEXT NOT NULL UNIQUE,
            input_text TEXT NOT NULL,
            output_json TEXT NOT NULL,
            model TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """)

    conn.commit()

    if own_conn:
        conn.close()


# ==========================================================
# UI QUERY FUNCTIONS
# ==========================================================
def get_main_categories(conn):

    with conn.cursor() as cur:
        cur.execute("""
            SELECT id, name, usage_count
            FROM categories
            WHERE parent_id IS NULL
            ORDER BY usage_count DESC, name ASC
        """)
        rows = cur.fetchall()

    return rows


def get_subcategories_by_parent(conn, parent_id: int):

    with conn.cursor() as cur:
        cur.execute("""
            SELECT id, name, usage_count
            FROM categories
            WHERE parent_id = %s
            ORDER BY usage_count DESC, name ASC
        """, (parent_id,))
        rows = cur.fetchall()

    return rows


def get_category_by_id(conn, category_id: int):

    with conn.cursor() as cur:
        cur.execute("""
            SELECT id, name, parent_id, level
            FROM categories
            WHERE id = %s
        """, (category_id,))
        row = cur.fetchone()

    return row


def get_activities_by_subcategory(conn, subcategory_id: int):

    with conn.cursor() as cur:
        cur.execute("""
            SELECT
                ca.id AS canonical_activity_id,
                ca.canonical_name,
                ca.tags,
                ca.confidence,
                main_cat.name AS main_category_name,
                sub_cat.name AS subcategory_name
            FROM activity_subcategories acs
            JOIN canonical_activities ca
                ON ca.id = acs.canonical_activity_id
            JOIN categories sub_cat
                ON sub_cat.id = acs.subcategory_id
            JOIN categories main_cat
                ON main_cat.id = ca.category_id
            WHERE acs.subcategory_id = %s
            ORDER BY ca.canonical_name ASC
        """, (subcategory_id,))
        rows = cur.fetchall()

    return rows


def search_everything(conn, query: str):

    q = f"%{query.lower()}%"

    with conn.cursor() as cur:
        cur.execute("""
            SELECT
                ca.id AS canonical_activity_id,
                ca.canonical_name,
                main_cat.id AS main_category_id,
                main_cat.name AS main_category,
                sub_cat.id AS subcategory_id,
                sub_cat.name AS subcategory
            FROM canonical_activities ca
            LEFT JOIN activity_subcategories acs
                ON acs.canonical_activity_id = ca.id
            LEFT JOIN categories sub_cat
                ON sub_cat.id = acs.subcategory_id
            JOIN categories main_cat
                ON main_cat.id = ca.category_id
            WHERE
                LOWER(ca.canonical_name) LIKE %s
                OR LOWER(main_cat.name) LIKE %s
                OR LOWER(COALESCE(sub_cat.name,'')) LIKE %s
            ORDER BY main_cat.name, sub_cat.name, ca.canonical_name
        """, (q, q, q))

        rows = cur.fetchall()

    return rows