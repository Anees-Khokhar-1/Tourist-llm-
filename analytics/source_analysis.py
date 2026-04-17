import pandas as pd


def get_source_distribution(df: pd.DataFrame) -> pd.DataFrame:
    """Generate distribution of activities by source."""
    if df.empty or 'source_name' not in df.columns:
        return pd.DataFrame()

    dist = df['source_name'].value_counts().reset_index()
    dist.columns = ['source_name', 'activity_count']
    dist['percentage'] = (dist['activity_count'] / len(df) * 100).round(2)
    return dist


def get_source_price_comparison(df: pd.DataFrame) -> pd.DataFrame:
    """Compare average prices across sources."""
    if df.empty or 'source_name' not in df.columns or 'price_amount' not in df.columns:
        return pd.DataFrame()

    price_df = df[df['price_amount'].notna()].copy()
    if price_df.empty:
        return pd.DataFrame()

    comparison = (
        price_df.groupby('source_name')['price_amount']
        .agg(['mean', 'median', 'min', 'max', 'count'])
        .round(2)
        .reset_index()
    )
    comparison.columns = ['source_name', 'avg_price', 'median_price', 'min_price', 'max_price', 'offer_count']
    return comparison.sort_values('avg_price', ascending=False)


def get_source_category_coverage(df: pd.DataFrame) -> pd.DataFrame:
    """Show which categories each source covers."""
    if df.empty or 'source_name' not in df.columns or 'category' not in df.columns:
        return pd.DataFrame()

    coverage = (
        df.groupby('source_name')['category']
        .nunique()
        .reset_index()
    )
    coverage.columns = ['source_name', 'categories_covered']
    return coverage.sort_values('categories_covered', ascending=False)
