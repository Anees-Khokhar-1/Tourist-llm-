import pandas as pd
from collections import Counter
import ast

def _extract_tags(tag_data):
    """Helper to extract and normalize tags into a list."""
    if pd.isna(tag_data):
        return []
        
    tag_str = str(tag_data)
    
    # Handle stringified lists
    if tag_str.startswith('['):
        try:
            parsed = ast.literal_eval(tag_str)
            if isinstance(parsed, list):
                return [str(t).strip().lower() for t in parsed if str(t).strip()]
        except (ValueError, SyntaxError):
            tag_str = tag_str.strip('[]').replace('"', '').replace("'", "")
            
    # Handle comma-separated strings
    return [t.strip().lower() for t in tag_str.split(',') if t.strip()]

def count_most_common_tags(df: pd.DataFrame, top_n: int = 20) -> pd.DataFrame:
    """Detect and count the most common tags across the dataset."""
    if df.empty or 'tags' not in df.columns:
        return pd.DataFrame()
        
    all_tags = []
    
    for row_tags in df['tags']:
        all_tags.extend(_extract_tags(row_tags))
            
    tag_counts = Counter(all_tags)
    
    result_df = pd.DataFrame(tag_counts.most_common(top_n), columns=['tag', 'frequency'])
    return result_df

def calculate_tag_frequency_per_category(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate the frequency of each tag partitioned by category."""
    if df.empty or 'tags' not in df.columns or 'category' not in df.columns:
        return pd.DataFrame()
        
    category_tags = []
    
    # Iterate through each row to keep the relationship between category and tags
    for _, row in df.iterrows():
        cat = row.get('category')
        if pd.isna(cat):
            cat = 'Uncategorized'
            
        tags = _extract_tags(row.get('tags'))
        for tag in tags:
            category_tags.append({
                'category': cat,
                'tag': tag
            })
            
    if not category_tags:
        return pd.DataFrame()
        
    # Convert back to dataframe
    tags_df = pd.DataFrame(category_tags)
    
    # Group by category and tag, then count
    freq_df = tags_df.groupby(['category', 'tag']).size().reset_index(name='frequency')
    
    # Sort so the highest frequencies per category are at the top
    return freq_df.sort_values(by=['category', 'frequency'], ascending=[True, False]).reset_index(drop=True)
