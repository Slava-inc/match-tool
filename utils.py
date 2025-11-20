import pandas as pd

def normalize_text(text):
    if pd.isna(text):
        return ""
    return str(text).lower().strip()