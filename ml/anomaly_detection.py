import pandas as pd
import numpy as np

def detect_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    """Detect anomalous prices using the Interquartile Range (IQR) method."""
    if df.empty or 'price_amount' not in df.columns:
        if not df.empty:
            df['is_price_anomaly'] = False
        return df

    # Initialize column to False
    df['is_price_anomaly'] = False
    
    # We only want to run anomaly detection on non-null prices
    prices = df['price_amount'].dropna()
    
    if len(prices) < 4:
        # Too few records for IQR
        return df
        
    # Calculate Q1, Q3, and IQR
    q1 = np.percentile(prices, 25)
    q3 = np.percentile(prices, 75)
    iqr = q3 - q1
    
    # Define bounds (1.5x IQR is standard)
    lower_bound = q1 - (1.5 * iqr)
    upper_bound = q3 + (1.5 * iqr)
    
    # Apply detection logic
    # Find indices where price is genuinely outside the bounds
    anomaly_mask = (df['price_amount'].notna()) & ((df['price_amount'] < lower_bound) | (df['price_amount'] > upper_bound))
    
    df.loc[anomaly_mask, 'is_price_anomaly'] = True
    
    return df
