# etl/silver.py
import os
import pandas as pd
from typing import Dict, Any, List, Tuple

from .validate import load_schema, schema_expected_columns, normalize_colname, TYPE_MAP
from .utils_logging import ensure_dir, now_iso

def _pandas_target_dtype(declared_type: str) -> str | None:
    t = (declared_type or "").lower().strip()
    return TYPE_MAP.get(t)

def cast_and_clean_df(
    df: pd.DataFrame,
    schema: Dict[str, Any],
    *,
    drop_unexpected: bool = True,
    parse_dates: bool = True,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Aplica:
    - normalización de nombres
    - recorte a columnas del contrato (opcional)
    - casting de tipos según schema
    Devuelve df y métricas de calidad/conversión.
    """
    metrics = {
        "rows_in": int(df.shape[0]),
        "cols_in": int(df.shape[1]),
        "type_cast": [],
        "nulls": {},
    }

    # Normalizar columnas
    df.columns = [normalize_colname(c) for c in df.columns]

    expected = schema_expected_columns(schema)
    expected_names = [normalize_colname(c["name"]) for c in expected]
    expected_set = set(expected_names)

    if drop_unexpected:
        keep = [c for c in df.columns if c in expected_set]
        df = df[keep]

    # Casting
    for col in expected:
        name = normalize_colname(col["name"])
        declared = str(col.get("type", "")).lower().strip()
        target = _pandas_target_dtype(declared)

        if name not in df.columns:
            continue

        before_dtype = str(df[name].dtype)

        # Strings
        if target == "string":
            df[name] = df[name].astype("string")

        # Integers (nullable)
        elif target == "int64":
            # si viene con basura, lo coerciona a NaN y luego Int64 (nullable)
            df[name] = pd.to_numeric(df[name], errors="coerce").astype("Int64")

        # Floats
        elif target == "float64":
            df[name] = pd.to_numeric(df[name], errors="coerce").astype("Float64")

        # Booleans
        elif target == "boolean":
            # mapea valores comunes
            s = df[name].astype("string").str.strip().str.lower()
            df[name] = s.map({"true": True, "false": False, "1": True, "0": False, "si": True, "no": False}).astype("boolean")

        # Datetime
        elif target and target.startswith("datetime64") and parse_dates:
            df[name] = pd.to_datetime(df[name], errors="coerce")

        after_dtype = str(df[name].dtype)

        metrics["type_cast"].append({
            "column": name,
            "declared": declared,
            "before": before_dtype,
            "after": after_dtype
        })

    # Nulos (para calidad)
    for c in df.columns:
        metrics["nulls"][c] = int(df[c].isna().sum())

    metrics["rows_out"] = int(df.shape[0])
    metrics["cols_out"] = int(df.shape[1])

    return df, metrics

def run_silver_layer(
    *,
    bronze_dir: str,
    silver_dir: str,
    schema_path: str,
    dataset_prefix: str = "rips_silver",
    drop_unexpected_columns: bool = True,
    parse_dates: bool = True,
    deduplicate: bool = False,
    deduplicate_subset: List[str] | None = None,
    max_parts: int = 0,
):
    ensure_dir(silver_dir)

    schema = load_schema(schema_path)

    # Tomamos los parquets de bronze
    bronze_files = sorted([f for f in os.listdir(bronze_dir) if f.endswith(".parquet") and "part_" in f])
    if max_parts and max_parts > 0:
        bronze_files = bronze_files[:max_parts]

    quality_parts = []
    total_in = 0
    total_out = 0
    written = 0

    for i, fname in enumerate(bronze_files):
        in_path = os.path.join(bronze_dir, fname)
        df = pd.read_parquet(in_path)

        total_in += int(df.shape[0])

        df2, metrics = cast_and_clean_df(
            df,
            schema,
            drop_unexpected=drop_unexpected_columns,
            parse_dates=parse_dates,
        )

        # deduplicación (opcional)
        if deduplicate:
            subset = deduplicate_subset or []
            before = int(df2.shape[0])
            df2 = df2.drop_duplicates(subset=subset if subset else None)
            metrics["dedup"] = {"enabled": True, "before": before, "after": int(df2.shape[0]), "subset": subset}
        else:
            metrics["dedup"] = {"enabled": False}

        total_out += int(df2.shape[0])

        out_name = fname.replace("bronze", "silver").replace("rips_bronze", dataset_prefix)
        out_path = os.path.join(silver_dir, out_name)
        df2.to_parquet(out_path, index=False)

        written += 1

        metrics["part_file_in"] = fname
        metrics["part_file_out"] = os.path.basename(out_path)
        metrics["part_index"] = i
        quality_parts.append(metrics)

    report = {
        "generated_at": now_iso(),
        "status": "ok",
        "layer": "silver",
        "input_dir": bronze_dir,
        "output_dir": silver_dir,
        "schema_path": schema_path,
        "parts_processed": written,
        "rows_in_total": total_in,
        "rows_out_total": total_out,
        "config": {
            "drop_unexpected_columns": drop_unexpected_columns,
            "parse_dates": parse_dates,
            "deduplicate": deduplicate,
            "deduplicate_subset": deduplicate_subset or [],
            "max_parts": max_parts,
        }
    }

    quality = {
        "generated_at": now_iso(),
        "layer": "silver_quality",
        "parts": quality_parts[:20],  # mostramos 20 para no inflar
        "parts_count": len(quality_parts),
        "note": "Si quieres el detalle completo por parte, lo exportamos a un archivo separado."
    }

    return report, quality
