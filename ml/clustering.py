import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans

def cluster_activities(df: pd.DataFrame, n_clusters: int = 10) -> pd.DataFrame:
    """Cluster activities based on name, tags, and description using TF-IDF and KMeans."""
    if df.empty:
        return df

    # We need canonical_name at minimum. If description or tags are missing, replace with empty string
    text_data = df.apply(
        lambda row: " ".join([
            str(row.get('canonical_name', '')),
            str(row.get('tags', '')),
            str(row.get('description', ''))
        ]), 
        axis=1
    )

    # Configure TF-IDF Vectorizer
    vectorizer = TfidfVectorizer(
        stop_words='english',
        max_features=1000,
        strip_accents='unicode',
        token_pattern=r'\w{2,}'
    )
    
    # Check if we have enough data to fit
    if len(text_data) == 0:
        df['cluster_id'] = -1
        return df
        
    # Fit and transform the text data
    X = vectorizer.fit_transform(text_data)
    
    # Adjust n_clusters if we have fewer samples than requested clusters
    actual_clusters = min(n_clusters, len(df))
    
    if actual_clusters > 0:
        kmeans = KMeans(n_clusters=actual_clusters, random_state=42, n_init=10)
        df['cluster_id'] = kmeans.fit_predict(X)
    else:
        df['cluster_id'] = -1

    return df
