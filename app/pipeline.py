import os
from typing import Dict, Any

from app.db import get_conn, init_db
from app.ingest import ingest_file
from app.clean import clean_offers
from app.canonical import cluster_offers, build_cluster_payload
from app.llm import classify_cluster, seed_categories_if_empty
from app.repo import (
    insert_source,
    insert_or_get_canonical_activity,
    insert_offer,
    get_existing_main_category_names,
    upsert_category,
    upsert_subcategory,
    link_activity_subcategory,
)
from app.export import export_full_db_to_csv


def run_pipeline(file_path: str) -> Dict[str, Any]:
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    conn = get_conn()

    try:
        # --------------------------------------------------
        # 0. Ensure schema exists
        # --------------------------------------------------
        init_db(conn)

        # --------------------------------------------------
        # 1. Seed main categories if empty
        # --------------------------------------------------
        try:
            seed_categories_if_empty(conn)
        except Exception as e:
            print("Category seeding failed:", e)

        # --------------------------------------------------
        # 2. Ingest & clean
        # --------------------------------------------------
        ingested = ingest_file(file_path)
        offers = clean_offers(ingested.get("offers", []))

        if not offers:
            print("No offers found in file.")
            return {
                "file": os.path.basename(file_path),
                "source_type": ingested.get("source_type"),
                "offers_in_file": 0,
                "clusters": 0,
                "csv": None,
            }

        # --------------------------------------------------
        # 3. Source record
        # --------------------------------------------------
        source_id = insert_source(
            conn,
            source_name=ingested.get("source_name"),
            file_name=os.path.basename(file_path),
            source_type=ingested.get("source_type"),
        )

        # --------------------------------------------------
        # 4. Cluster similar offers
        # --------------------------------------------------
        clusters = cluster_offers(offers)

        # --------------------------------------------------
        # 5. Process each cluster
        # --------------------------------------------------
        for cluster in clusters:
            try:
                existing_categories = get_existing_main_category_names(conn)
                cluster_payload = build_cluster_payload(cluster)

                # ---- LLM classify
                try:
                    llm_result = classify_cluster(
                        conn,
                        cluster_payload,
                        existing_categories,
                    )
                except Exception as e:
                    print("Classification failed:", e)
                    llm_result = {
                        "canonical_activity_name": cluster[0].get("raw_activity_name", "Unknown"),
                        "main_category": "Uncategorized",
                        "subcategory": cluster[0].get("raw_activity_name", "Unknown"),
                        "tags": [],
                        "confidence": 0.0,
                    }

                # ---- Main category
                main_category_name = (
                    llm_result.get("main_category") or "Uncategorized"
                ).strip()

                main_category_id = upsert_category(
                    conn,
                    main_category_name,
                    created_by_llm=True,
                )

                # ---- Canonical name
                canonical_name = (
                    llm_result.get("canonical_activity_name")
                    or cluster[0].get("raw_activity_name")
                    or "Unknown"
                ).strip()

                # ---- Insert / upsert canonical activity
                canonical_id = insert_or_get_canonical_activity(
                    conn,
                    canonical_name,
                    main_category_id,
                    llm_result.get("tags", []),
                    float(llm_result.get("confidence", 0.5)),
                )

                # ---- Single clean subcategory
                subcategory_name = (
                    llm_result.get("subcategory")
                    or canonical_name
                ).strip()

                try:
                    sub_id = upsert_subcategory(
                        conn,
                        subcategory_name,
                        parent_id=main_category_id,
                        created_by_llm=True,
                    )
                    if sub_id > 0:
                        link_activity_subcategory(conn, canonical_id, sub_id)
                except Exception as e:
                    print("Subcategory insert/link failed:", e)

                # ---- Insert offers
                for o in cluster:
                    try:
                        insert_offer(conn, source_id, canonical_id, o)
                    except Exception as e:
                        print("Offer insert failed:", e)

            except Exception as cluster_error:
                print("Cluster processing failed:", cluster_error)
                continue

        # --------------------------------------------------
        # 6. Export unified dataset
        # --------------------------------------------------
        csv_path = export_full_db_to_csv(
            conn,
            filename="final_dataset.csv",
        )

        return {
            "file": os.path.basename(file_path),
            "source_type": ingested.get("source_type"),
            "offers_in_file": len(offers),
            "clusters": len(clusters),
            "csv": csv_path,
        }

    finally:
        conn.close()