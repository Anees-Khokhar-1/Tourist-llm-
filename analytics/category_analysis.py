import pandas as pd

def get_category_distribution(df: pd.DataFrame) -> pd.DataFrame:
    """Generate distribution of activities by category."""
    if df.empty or 'category' not in df.columns:
        return pd.DataFrame()
        
    dist = df['category'].value_counts().reset_index()
    dist.columns = ['category', 'activity_count']
    dist['percentage'] = (dist['activity_count'] / len(df) * 100).round(2)
    return dist

def get_average_price_per_category(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate the average price per category."""
    if df.empty or 'price_amount' not in df.columns or 'category' not in df.columns:
        return pd.DataFrame()
        
    avg_price = df.groupby('category')['price_amount'].agg(['mean', 'count']).reset_index()
    avg_price.columns = ['category', 'avg_price_amount', 'activity_count']
    avg_price['avg_price_amount'] = avg_price['avg_price_amount'].round(2)
    return avg_price.sort_values(by='avg_price_amount', ascending=False).reset_index(drop=True)
