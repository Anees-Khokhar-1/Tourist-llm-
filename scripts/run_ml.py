import os
import sys

# Add root folder to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from analytics.dataset_loader import load_dataset
from ml.preprocessing import preprocess_features
from ml.clustering import cluster_activities
from ml.price_bands import calculate_price_bands
from ml.anomaly_detection import detect_anomalies

def run_ml_pipeline(dataset_path: str = "data/exports/final_dataset_ranked.csv", export_dir: str = "data/exports") -> dict:
    output_path = os.path.join(export_dir, "final_dataset_ranked.csv")
    
    if not os.path.exists(export_dir):
        os.makedirs(export_dir)
        
    if not os.path.exists(dataset_path):
        return {"error": f"Dataset not found at {dataset_path}"}
    
    # 1. Load dataset
    print(f"Loading dataset from {dataset_path}...\n{'='*50}")
    df = load_dataset(dataset_path)
    print(f"Loaded {len(df)} activities.\n")
    
    # 2. Preprocess text fields
    print("--- 2. Preprocessing Text Fields ---")
    df = preprocess_features(df)
    print("Preprocessing completed.\n")
    
    # 3/4/5. TF-IDF Vectorization, KMeans Clustering, and Cluster ID assignment
    print("--- 3/4/5. Activity Clustering (TF-IDF & KMeans) ---")
    print("Applying TF-IDF and KMeans clustering...")
    df = cluster_activities(df, n_clusters=15)
    if 'cluster_id' in df.columns:
        cluster_counts = df['cluster_id'].value_counts().head()
        print("Top 5 Clusters Distribution:")
        print(cluster_counts, "\n")
    
    # 6. Generate price bands using quantiles
    print("--- 6. Price Band Classification (Quantiles) ---")
    print("Classifying activities into budget, standard, premium, and luxury...")
    df = calculate_price_bands(df)
    if 'price_band' in df.columns:
        band_counts = df['price_band'].value_counts()
        print("Price Bands Distribution:")
        print(band_counts, "\n")
        
    # 7. Detect price anomalies using IQR method
    print("--- 7. Anomaly Detection (IQR Method) ---")
    print("Running IQR method for price anomaly detection...")
    df = detect_anomalies(df)
    if 'is_price_anomaly' in df.columns:
        anomaly_count = df['is_price_anomaly'].sum()
        print(f"Detected {anomaly_count} price anomalies.\n")
        
    print(f"--- 8. Saving Enriched Dataset ---")
    print(f"Saving enriched data to: {output_path}")
    df.to_csv(output_path, index=False)
    print("Done!\n")
    
    summary = {
        "clusters_created": df['cluster_id'].nunique() if 'cluster_id' in df.columns else 0,
        "anomalies_detected": int(anomaly_count) if 'is_price_anomaly' in df.columns else 0,
        "records_processed": len(df),
    }
    
    print("\nML Pipeline Generated Summary!")
    return summary

if __name__ == "__main__":
    run_ml_pipeline()
