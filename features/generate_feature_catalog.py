import json
from pathlib import Path
import pandas as pd

SCHEMA = Path("features/feature_schema_v1.json")
DATA = Path("features/features.parquet")
OUT_MD = Path("features/feature_catalog.md")

schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
df = pd.read_parquet(DATA)

cols = schema.get("columns", {})

lines = []
lines.append("# Feature Catalog (v1)\n")
lines.append(f"- Dataset: `{schema.get('dataset','features')}`\n")
lines.append(f"- Path: `{schema.get('path','features/features.parquet')}`\n")
lines.append(f"- Rows: {len(df):,}\n")
lines.append(f"- Columns: {df.shape[1]}\n\n")
lines.append("## Diccionario de variables\n\n")

for c in df.columns:
    rules = cols.get(c, {})
    dtype = str(df[c].dtype)
    null_rate = float(df[c].isna().mean())
    unique = int(df[c].nunique(dropna=True))

    lines.append(f"### `{c}`\n")
    lines.append(f"- dtype: `{dtype}`\n")
    lines.append(f"- null_rate: `{null_rate:.4f}`\n")
    lines.append(f"- unique: `{unique}`\n")

    if "required" in rules:
        lines.append(f"- required: `{rules['required']}`\n")
    if "nullable" in rules:
        lines.append(f"- nullable: `{rules['nullable']}`\n")
    if "min" in rules:
        lines.append(f"- min: `{rules['min']}`\n")
    if "max" in rules:
        lines.append(f"- max: `{rules['max']}`\n")
    if "allowed" in rules:
        lines.append(f"- allowed: `{rules['allowed']}`\n")
    if "max_null_rate" in rules:
        lines.append(f"- max_null_rate: `{rules['max_null_rate']}`\n")

    lines.append("\n")

OUT_MD.write_text("".join(lines), encoding="utf-8")
print(f" Catálogo generado: {OUT_MD}")
