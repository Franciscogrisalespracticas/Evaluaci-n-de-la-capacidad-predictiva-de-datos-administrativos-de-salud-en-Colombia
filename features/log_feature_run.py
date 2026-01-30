import json
from pathlib import Path
from datetime import datetime, timezone
import pandas as pd

DATA = Path("features/features.parquet")
SCHEMA = Path("features/feature_schema_v1.json")
VALIDATION = Path("features/validation_report.json")
OUT = Path("features/feature_runs.jsonl")

def utc_now():
    return datetime.now(timezone.utc).isoformat()

df = pd.read_parquet(DATA)

run = {
    "run_at_utc": utc_now(),
    "rows": int(len(df)),
    "cols": int(df.shape[1]),
    "schema": str(SCHEMA),
    "validation_report": str(VALIDATION),
}

if VALIDATION.exists():
    val = json.loads(VALIDATION.read_text(encoding="utf-8"))
    run["validation_status"] = val.get("status")
    run["errors_count"] = val.get("errors_count")
    run["warnings_count"] = val.get("warnings_count")
else:
    run["validation_status"] = "unknown"

with open(OUT, "a", encoding="utf-8") as f:
    f.write(json.dumps(run, ensure_ascii=False) + "\n")

print(" Feature run log append:", OUT)
print(run)
