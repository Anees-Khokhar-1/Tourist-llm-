import os
import pandas as pd
from app.config import settings


def export_offers_to_csv(rows: list[dict], filename: str) -> str:
    os.makedirs(settings.exports_dir, exist_ok=True)
    path = os.path.join(settings.exports_dir, filename)
    df = pd.DataFrame(rows)
    df.to_csv(path, index=False, encoding="utf-8")
    return path


# ==========================================================
# FULL DATABASE EXPORT (PostgreSQL Compatible)
# ==========================================================
def export_full_db_to_csv(conn, filename: str = "final_dataset.csv") -> str:
    os.makedirs(settings.exports_dir, exist_ok=True)
    path = os.path.join(settings.exports_dir, filename)

    with conn.cursor() as cur:
        cur.execute("""
            SELECT
                s.source_name AS source,
                s.source_type AS source_type,
                o.raw_activity_name,
                ca.canonical_name AS canonical_activity_name,
                main_cat.name AS main_category,
                STRING_AGG(DISTINCT sub_cat.name, ', ') AS subcategories,
                ca.tags,
                o.price_amount,
                o.price_currency,
                o.location_text,
                o.external_id,
                o.url
            FROM offers o
            JOIN sources s
                ON s.id = o.source_id
            JOIN canonical_activities ca
                ON ca.id = o.canonical_activity_id
            JOIN categories main_cat
                ON main_cat.id = ca.category_id
            LEFT JOIN activity_subcategories acs
                ON acs.canonical_activity_id = ca.id
            LEFT JOIN categories sub_cat
                ON sub_cat.id = acs.subcategory_id
            GROUP BY
                s.source_name,
                s.source_type,
                o.raw_activity_name,
                ca.canonical_name,
                main_cat.name,
                ca.tags,
                o.price_amount,
                o.price_currency,
                o.location_text,
                o.external_id,
                o.url
            ORDER BY ca.canonical_name
        """)
        rows = cur.fetchall()

    df = pd.DataFrame(rows)
    df.to_csv(path, index=False, encoding="utf-8")
    return path