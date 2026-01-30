# etl/profile.py
import os
import pandas as pd
from .utils_logging import write_json, ensure_dir, now_iso

def profile_silver(silver_dir: str, max_rows: int = 200_000):
    files = sorted([f for f in os.listdir(silver_dir) if f.endswith(".parquet")])
    if not files:
        raise FileNotFoundError("No hay archivos SILVER para perfilar.")

    df = pd.read_parquet(os.path.join(silver_dir, files[0]))
    if df.shape[0] > max_rows:
        df = df.head(max_rows)

    profile = {
        "generated_at": now_iso(),
        "rows_sampled": int(df.shape[0]),
        "columns": []
    }

    for c in df.columns:
        col = df[c]
        profile["columns"].append({
            "name": c,
            "dtype": str(col.dtype),
            "nulls": int(col.isna().sum()),
            "null_ratio": float(col.isna().mean()),
            "sample_values": col.dropna().astype(str).head(5).tolist()
        })

    return profile
