import pandas as pd

def analyze_quality(df: pd.DataFrame) -> dict:
    """Perform data quality checks and return a structured report."""
    
    if df.empty:
        return {"total_rows": 0, "status": "empty_dataframe"}
        
    report = {}
    
    # 1. Total rows
    report["total_rows"] = len(df)
    
    # 2. Count unique canonical activities
    if "canonical_name" in df.columns:
        report["unique_canonical_activities"] = df["canonical_name"].nunique()
    else:
        report["unique_canonical_activities"] = 0
        
    # 3. Count missing prices
    if "price_amount" in df.columns:
        report["missing_prices"] = int(df["price_amount"].isna().sum())
    else:
        report["missing_prices"] = report["total_rows"]
        
    # 4. Count missing tags
    if "tags" in df.columns:
        # Check both NaNs and empty strings if normalized
        missing_count = df["tags"].isna().sum() + (df["tags"] == "").sum()
        report["missing_tags"] = int(missing_count)
    else:
        report["missing_tags"] = report["total_rows"]
        
    # 5. Count missing categories
    if "category" in df.columns:
        report["missing_categories"] = int(df["category"].isna().sum())
    else:
        report["missing_categories"] = report["total_rows"]
        
    # 6. Detect exact duplicate rows across all columns
    report["duplicate_rows"] = int(df.duplicated().sum())
    
    # 7. Detect duplicate external_ids per source
    if "external_id" in df.columns and "source_name" in df.columns:
        # An external_id alone might duplicate across sources, but source+external_id must be unique
        duplicates = df.duplicated(subset=["source_name", "external_id"]).sum()
        report["duplicate_external_ids"] = int(duplicates)
    elif "external_id" in df.columns:
        report["duplicate_external_ids"] = int(df["external_id"].duplicated().sum())
    else:
        report["duplicate_external_ids"] = 0
        
    return report

if __name__ == "__main__":
    # Simple self-test code when run standalone
    from dataset_loader import load_dataset
    import os
    
    path = "../data/exports/final_dataset.csv"
    if os.path.exists(path):
        test_df = load_dataset(path)
        print(analyze_quality(test_df))
