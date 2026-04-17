"""
Tag-Frequency Ranking Module
=============================
Assigns ranking to categories and subcategories based on tag frequency.

Pipeline position: After ML enrichment, before database sync.
Input:  data/exports/final_enriched_dataset.csv
Output: data/exports/final_dataset_ranked.csv
"""

import os
import pandas as pd
from typing import Tuple


def count_tags(tags_str: str) -> int:
    """Count individual tags in a comma-separated tag string."""
    if pd.isna(tags_str) or not str(tags_str).strip() or str(tags_str).strip() == "-":
        return 0
    return len([t.strip() for t in str(tags_str).split(",") if t.strip()])


def calculate_rankings(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate category_rank and subcategory_rank based on tag frequency.

    - category_rank: Rank of the category by total tag count (1 = most tags)
    - subcategory_rank: Rank of the subcategory within its parent category (1 = most tags)
    """
    df = df.copy()

    # Count tags per row
    df["_tag_count"] = df["tags"].apply(count_tags)

    # --- Category Ranking ---
    category_tag_totals = (
        df.groupby("category")["_tag_count"]
        .sum()
        .reset_index()
        .rename(columns={"_tag_count": "_cat_tag_total"})
    )
    category_tag_totals["category_rank"] = (
        category_tag_totals["_cat_tag_total"]
        .rank(method="min", ascending=False)
        .astype(int)
    )

    # --- Subcategory Ranking (within each category) ---
    subcat_tag_totals = (
        df.groupby(["category", "subcategory"])["_tag_count"]
        .sum()
        .reset_index()
        .rename(columns={"_tag_count": "_subcat_tag_total"})
    )
    subcat_tag_totals["subcategory_rank"] = (
        subcat_tag_totals.groupby("category")["_subcat_tag_total"]
        .rank(method="min", ascending=False)
        .astype(int)
    )

    # Merge ranks back into the main dataframe
    df = df.merge(
        category_tag_totals[["category", "category_rank"]],
        on="category",
        how="left",
    )
    df = df.merge(
        subcat_tag_totals[["category", "subcategory", "subcategory_rank"]],
        on=["category", "subcategory"],
        how="left",
    )

    # Fill missing ranks
    df["category_rank"] = df["category_rank"].fillna(999).astype(int)
    df["subcategory_rank"] = df["subcategory_rank"].fillna(999).astype(int)

    # Drop helper columns
    df.drop(columns=["_tag_count"], inplace=True)

    # Sort by category rank, then subcategory rank
    df.sort_values(
        by=["category_rank", "subcategory_rank", "category", "subcategory"],
        inplace=True,
    )
    df.reset_index(drop=True, inplace=True)

    return df


def run_ranking(
    input_path: str = None,
    output_path: str = None,
) -> dict:
    """
    Main entry point: read enriched CSV, calculate rankings, save ranked CSV.
    Returns a summary dict.
    """
    from app.config import settings

    if input_path is None:
        input_path = os.path.join(settings.exports_dir, "final_dataset.csv")
    if output_path is None:
        output_path = os.path.join(settings.exports_dir, "final_dataset_ranked.csv")

    print(f"Loading enriched dataset from {input_path}...")
    df = pd.read_csv(input_path)
    print(f"Loaded {len(df)} records.\n")

    print("--- Calculating Tag-Frequency Rankings ---")
    df = calculate_rankings(df)

    # Print ranking summary
    rank_summary = (
        df.drop_duplicates(subset=["category"])
        .sort_values("category_rank")[["category", "category_rank"]]
    )
    print("Category Rankings:")
    for _, row in rank_summary.iterrows():
        print(f"  Rank {row['category_rank']}: {row['category']}")

    print(f"\nSaving ranked dataset to {output_path}...")
    df.to_csv(output_path, index=False)
    print("Done!\n")

    return {
        "records_ranked": len(df),
        "categories_ranked": df["category"].nunique(),
        "subcategories_ranked": df["subcategory"].nunique(),
    }


if __name__ == "__main__":
    run_ranking()
