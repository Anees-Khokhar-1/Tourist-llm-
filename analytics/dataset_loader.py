import pandas as pd
import ast

REQUIRED_COLUMNS = [
    'canonical_name',
    'raw_activity_name',
    'category',
    'subcategory',
    'tags',
    'description',
    'source_name',
    'price_amount',
    'price_currency',
    'location_text',
    'external_id',
    'url'
]

def _normalize_tags(tags) -> str:
    """Normalize tags by lowercasing and stripping formatting."""
    if pd.isna(tags):
        return ""
        
    tag_str = str(tags)
    
    # Handle stringified lists
    if tag_str.startswith('['):
        try:
            parsed = ast.literal_eval(tag_str)
            if isinstance(parsed, list):
                return ", ".join([str(t).strip().lower() for t in parsed if str(t).strip()])
        except (ValueError, SyntaxError):
            tag_str = tag_str.strip('[]').replace('"', '').replace("'", "")
            
    # Handle comma-separated strings
    clean_tags = [t.strip().lower() for t in tag_str.split(',') if t.strip()]
    return ", ".join(clean_tags)

def load_dataset(filepath: str) -> pd.DataFrame:
    """Load, validate, and clean the tourism dataset from CSV."""
    
    try:
        # Load the dataset
        df = pd.read_csv(filepath)
    except FileNotFoundError:
        print(f"Error: Dataset not found at {filepath}")
        return pd.DataFrame(columns=REQUIRED_COLUMNS)
    except Exception as e:
        print(f"Error loading dataset: {e}")
        return pd.DataFrame(columns=REQUIRED_COLUMNS)
        
    # Validate required columns
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        print(f"Warning: Missing required columns: {missing_cols}")
        for col in missing_cols:
            df[col] = None
            
    # Remove rows with missing canonical_name
    initial_len = len(df)
    df = df.dropna(subset=['canonical_name'])
    df['canonical_name'] = df['canonical_name'].astype(str).str.strip()
    df = df[df['canonical_name'] != ""] # Also remove empty strings
    
    if len(df) < initial_len:
        print(f"Removed {initial_len - len(df)} rows with missing 'canonical_name'")
        
    # Convert price_amount to numeric, coercing errors to NaN
    if 'price_amount' in df.columns:
        df['price_amount'] = pd.to_numeric(df['price_amount'], errors='coerce')
        
    # Normalize tags
    if 'tags' in df.columns:
        df['tags'] = df['tags'].apply(_normalize_tags)
        
    return df
