import os
import sys
import json
import pandas as pd

# Add root folder to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from analytics.dataset_loader import load_dataset
from analytics.data_quality import analyze_quality
from analytics.price_analysis import compare_prices_by_activity
from analytics.tag_analysis import count_most_common_tags
from analytics.ranking import run_ranking
from app.config import settings

def run_analytics(dataset_path: str = None, export_dir: str = None) -> dict:
    dataset_path = dataset_path or os.path.join(settings.exports_dir, "final_dataset.csv")
    export_dir = export_dir or settings.exports_dir

    
    if not os.path.exists(export_dir):
        os.makedirs(export_dir)
        
    if not os.path.exists(dataset_path):
        return {"error": f"Dataset not found at {dataset_path}"}
    
    print(f"Loading dataset from {dataset_path}...\n{'='*50}")
    df = load_dataset(dataset_path)
    print(f"Loaded {len(df)} activities.\n")
    
    # 1. Run Data Quality Analysis
    print("Running Data Quality Analysis...")
    quality = analyze_quality(df)
    quality_path = os.path.join(export_dir, 'data_quality_report.json')
    with open(quality_path, 'w', encoding='utf-8') as f:
        json.dump(quality, f, indent=4)
        
    # 2. Run Price Analysis
    print("Running Price Analysis...")
    price_comparison = compare_prices_by_activity(df)
    price_path = os.path.join(export_dir, 'price_comparison.csv')
    if not price_comparison.empty:
        price_comparison.to_csv(price_path, index=False)
        
    # 3. Run Tag Analysis
    print("Running Tag Analysis...")
    top_tags = count_most_common_tags(df, top_n=20)
    tags_path = os.path.join(export_dir, 'top_tags.csv')
    if not top_tags.empty:
        top_tags.to_csv(tags_path, index=False)
        
    # 4. Run Tag-Frequency Ranking (Category & Subcategory)
    print("Running Tag-Frequency Ranking...")
    ranked_output = os.path.join(os.path.dirname(dataset_path), 'final_dataset_ranked.csv')
    ranking_summary = run_ranking(input_path=dataset_path, output_path=ranked_output)
    print(f"  Ranked {ranking_summary.get('categories_ranked', 0)} categories, "
          f"{ranking_summary.get('subcategories_ranked', 0)} subcategories.")
        
    # 4. Generate Summary Analytics
    # Following user request for an "analytics_summary.csv" 
    # Let's create a combined high-level summary using the other available analytics modules
    print("Generating Analytics Summary...")
    from analytics.category_analysis import get_category_distribution, get_average_price_per_category
    from analytics.source_analysis import get_source_distribution
    
    avg_price_dict = {}
    try:
        cat_dist = get_category_distribution(df)
        avg_price = get_average_price_per_category(df)
        if not avg_price.empty:
            avg_price_dict = avg_price.set_index('category')['avg_price_amount'].to_dict()
        src_dist = get_source_distribution(df)
        
        # Merge category distributions to form a cohesive summary
        if not cat_dist.empty and not avg_price.empty:
            summary_df = cat_dist.merge(avg_price, on='category', how='outer')
        elif not cat_dist.empty:
            summary_df = cat_dist
        else:
            summary_df = pd.DataFrame()
            
        summary_path = os.path.join(export_dir, 'analytics_summary.csv')
        if not summary_df.empty:
            summary_df.to_csv(summary_path, index=False)
            
        # We can also save the source distribution, but since only analytics_summary.csv is requested 
        # specifically aside from the others, the combined category state seems most fitting.
        
    except Exception as e:
        print(f"Warning: Could not build full analytics summary. {e}")

    print(f"\n[SUCCESS] Required exports successfully saved to: {export_dir}")
    print(f"- {quality_path}")
    print(f"- {price_path}")
    print(f"- {tags_path}")
    print(f"- {os.path.join(export_dir, 'analytics_summary.csv')}")
    
    # 7. Construct JSON summary
    tags_list = top_tags[['tag', 'frequency']].to_dict(orient='records') if not top_tags.empty else []
    
    summary = {
        "total_rows": len(df),
        "unique_activities": df['canonical_name'].nunique() if 'canonical_name' in df.columns else len(df),
        "top_tags": tags_list,
        "average_prices": avg_price_dict,
        "records_ranked": ranking_summary.get("records_ranked", 0),
        "categories_ranked": ranking_summary.get("categories_ranked", 0),
        "subcategories_ranked": ranking_summary.get("subcategories_ranked", 0)
    }
    
    print("\nAnalytics Summary Generated!")
    return summary

if __name__ == "__main__":
    run_analytics()
