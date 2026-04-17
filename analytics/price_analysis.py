import pandas as pd

def compare_prices_by_activity(df: pd.DataFrame) -> pd.DataFrame:
    """Group dataset by canonical_name and compare prices across source_name."""
    if df.empty or 'price_amount' not in df.columns:
        return pd.DataFrame()
        
    # Pivot to see prices source by source for each activity
    comparison = df.pivot_table(
        index='canonical_name', 
        columns='source_name', 
        values='price_amount', 
        aggfunc='min'
    ).reset_index()
    
    return comparison

def cheapest_source_per_activity(df: pd.DataFrame) -> pd.DataFrame:
    """Find minimum price per activity and return source_name and price."""
    if df.empty or 'price_amount' not in df.columns:
        return pd.DataFrame()
        
    idx = df.groupby('canonical_name')['price_amount'].idxmin()
    return df.loc[idx, ['canonical_name', 'source_name', 'price_amount']].reset_index(drop=True)

def average_price_per_category(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate average price for each category."""
    if df.empty or 'price_amount' not in df.columns or 'category' not in df.columns:
        return pd.DataFrame()
        
    avg_price = df.groupby('category')['price_amount'].mean().round(2).reset_index()
    avg_price.columns = ['category', 'average_price']
    return avg_price.sort_values(by='average_price', ascending=False).reset_index(drop=True)

def cheapest_location_per_activity(df: pd.DataFrame) -> pd.DataFrame:
    """Group by location_text and detect cheapest location for a given activity."""
    if df.empty or 'price_amount' not in df.columns or 'location_text' not in df.columns:
        return pd.DataFrame()
        
    # Find the cheapest price for each canonical_name, preserving the location_text
    idx = df.groupby('canonical_name')['price_amount'].idxmin()
    return df.loc[idx, ['canonical_name', 'location_text', 'price_amount']].reset_index(drop=True)
