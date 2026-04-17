import pandas as pd
import numpy as np

def calculate_price_bands(df: pd.DataFrame) -> pd.DataFrame:
    """Classify activities into price bands: budget, standard, premium, luxury."""
    if df.empty or 'price_amount' not in df.columns:
        if not df.empty:
            df['price_band'] = 'unknown'
        return df

    # Define quantiles for bands
    # 0-25%: budget, 25-50%: standard, 50-75%: premium, 75-100%: luxury
    
    # Need to handle NaN values gracefully
    prices = df['price_amount'].dropna()
    
    if len(prices) < 4:
        # Not enough data to create meaningful quantiles, fallback to simple distribution
        df['price_band'] = 'standard'
        return df
        
    quantiles = np.percentile(prices, [25, 50, 75])
    
    def assign_band(price):
        if pd.isna(price):
            return 'unknown'
        if price <= quantiles[0]:
            return 'budget'
        elif price <= quantiles[1]:
            return 'standard'
        elif price <= quantiles[2]:
            return 'premium'
        else:
            return 'luxury'
            
    df['price_band'] = df['price_amount'].apply(assign_band)
    return df
