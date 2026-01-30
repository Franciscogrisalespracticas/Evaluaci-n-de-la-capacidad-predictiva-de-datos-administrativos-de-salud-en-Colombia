# etl/validate.py
import pandas as pd
import yaml
from typing import Dict, Any
from .utils_logging import now_iso

# Mapeo simple de tipos (lo extendemos cuando veamos tu schema real)
TYPE_MAP = {
    "string": "string",
    "int": "int64",
    "integer": "int64",
    "float": "float64",
    "number": "float64",
    "date": "datetime64[ns]",
    "datetime": "datetime64[ns]",
    "bool": "boolean",
    "boolean": "boolean",
}

def load_schema(schema_path: str) -> Dict[str, Any]:
    with open(schema_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def normalize_colname(c: str) -> str:
    return c.strip()

def schema_expected_columns(schema: Dict[str, Any]):
    """
    Soporta 2 formatos comunes:
    1) schema['columns'] como lista de objetos: [{name, type, required}, ...]
    2) schema['fields'] como lista: [{name, type, required}, ...]
    """
    cols = schema.get("columns") or schema.get("fields")
    if not cols:
        raise ValueError("El schema YAML no tiene 'columns' ni 'fields'.")
    return cols

def validate_dataframe(df: pd.DataFrame, schema: Dict[str, Any], *, fail_on_missing: bool, fail_on_type: bool):
    report = {
        "generated_at": now_iso(),
        "status": "ok",
        "stats": {
            "rows": int(df.shape[0]),
            "cols": int(df.shape[1]),
        },
        "issues": {
            "missing_required_columns": [],
            "unexpected_columns": [],
            "type_mismatches": [],
        }
    }

    # normalizamos columnas del df
    df_cols = [normalize_colname(c) for c in df.columns]
    df.columns = df_cols

    expected = schema_expected_columns(schema)
    expected_names = [normalize_colname(c["name"]) for c in expected]
    required_names = [normalize_colname(c["name"]) for c in expected if bool(c.get("required", False))]

    # 1) columnas requeridas faltantes
    missing_required = sorted(list(set(required_names) - set(df_cols)))
    if missing_required:
        report["issues"]["missing_required_columns"] = missing_required

    # 2) columnas inesperadas (en df pero no en schema)
    unexpected = sorted(list(set(df_cols) - set(expected_names)))
    if unexpected:
        report["issues"]["unexpected_columns"] = unexpected

    # 3) mismatches de tipo (opcional al inicio)
    if fail_on_type:
        for col in expected:
            name = normalize_colname(col["name"])
            declared = str(col.get("type", "")).lower().strip()
            if name not in df.columns:
                continue
            target = TYPE_MAP.get(declared)
            if not target:
                continue  # tipo no mapeado aún, no falla
            actual = str(df[name].dtype)
            # comparación “práctica” (la mejor la haremos luego con casting controlado)
            if target.startswith("datetime64") and "datetime" not in actual:
                report["issues"]["type_mismatches"].append({"column": name, "expected": target, "actual": actual})
            elif target == "string" and actual not in ("string", "object"):
                report["issues"]["type_mismatches"].append({"column": name, "expected": target, "actual": actual})

    # status final
    hard_fail = (fail_on_missing and len(missing_required) > 0) or (fail_on_type and len(report["issues"]["type_mismatches"]) > 0)
    if hard_fail:
        report["status"] = "failed"
    elif missing_required or unexpected or report["issues"]["type_mismatches"]:
        report["status"] = "warning"

    return report
