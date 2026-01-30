import json
import sys
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

import pandas as pd


SCHEMA_PATH = Path("features/feature_schema_v1.json")
DATA_PATH_DEFAULT = Path("features/features.parquet")
OUT_REPORT = Path("features/validation_report.json")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def is_int_like(series: pd.Series) -> bool:
    s = series.dropna()
    if s.empty:
        return True
    # acepta int o floats que sean enteros (1.0, 2.0)
    try:
        return (pd.to_numeric(s, errors="coerce") % 1 == 0).all()
    except Exception:
        return False


def is_float_like(series: pd.Series) -> bool:
    s = series.dropna()
    if s.empty:
        return True
    try:
        pd.to_numeric(s, errors="coerce")
        return True
    except Exception:
        return False


def coerce_numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def validate_column(df: pd.DataFrame, col: str, rules: Dict[str, Any]) -> Tuple[List[str], List[str], Dict[str, Any]]:
    """
    Retorna (errors, warnings, stats)
    """
    errors: List[str] = []
    warnings: List[str] = []
    stats: Dict[str, Any] = {}

    if col not in df.columns:
        if rules.get("required", False):
            errors.append(f"Falta columna requerida: {col}")
        else:
            warnings.append(f"Falta columna opcional: {col}")
        return errors, warnings, stats

    s = df[col]

    # Stats básicos
    null_rate = float(s.isna().mean())
    stats["null_rate"] = null_rate
    stats["dtype"] = str(s.dtype)

    # Nullability
    if rules.get("nullable") is False and s.isna().any():
        errors.append(f"{col}: tiene nulos pero nullable=false")

    # Max null rate (si se define)
    if "max_null_rate" in rules and null_rate > float(rules["max_null_rate"]):
        warnings.append(f"{col}: null_rate {null_rate:.3f} > max_null_rate {rules['max_null_rate']}")

    expected_type = rules.get("type")

    # Type checks
    if expected_type == "int":
        if not is_int_like(s):
            errors.append(f"{col}: no es int-like")
        s_num = coerce_numeric(s)
        stats["min"] = None if s_num.dropna().empty else float(s_num.min())
        stats["max"] = None if s_num.dropna().empty else float(s_num.max())
    elif expected_type == "float":
        if not is_float_like(s):
            errors.append(f"{col}: no es float-like")
        s_num = coerce_numeric(s)
        stats["min"] = None if s_num.dropna().empty else float(s_num.min())
        stats["max"] = None if s_num.dropna().empty else float(s_num.max())
    elif expected_type in ("string", "category"):
        # chequeo simple: convertible a string
        try:
            _ = s.astype("string")
        except Exception:
            errors.append(f"{col}: no es convertible a string")
        stats["unique"] = int(s.nunique(dropna=True))
    else:
        # tipo no especificado => no rompe, solo informa
        warnings.append(f"{col}: schema sin type definido (se omite check de tipo)")

    # Range checks (solo si es numérico)
    if "min" in rules or "max" in rules:
        s_num = coerce_numeric(s)
        if "min" in rules:
            vmin = float(rules["min"])
            if (s_num.dropna() < vmin).any():
                errors.append(f"{col}: valores < min ({vmin})")
        if "max" in rules:
            vmax = float(rules["max"])
            if (s_num.dropna() > vmax).any():
                errors.append(f"{col}: valores > max ({vmax})")

    # Allowed values
    if "allowed" in rules:
        allowed = set(rules["allowed"])
        vals = set(s.dropna().unique())
        invalid = vals - allowed
        if invalid:
            # error si es required, warning si es opcional
            msg = f"{col}: valores inválidos {sorted(list(invalid))[:10]} (mostrando hasta 10)"
            if rules.get("required", False):
                errors.append(msg)
            else:
                warnings.append(msg)

    # Unique check
    if rules.get("unique") is True:
        dup = s.duplicated().any()
        if dup:
            errors.append(f"{col}: no es único (duplicados detectados)")

    return errors, warnings, stats


def main():
    if not SCHEMA_PATH.exists():
        print(f" No existe schema: {SCHEMA_PATH}")
        sys.exit(2)

    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    data_path = Path(schema.get("path", str(DATA_PATH_DEFAULT)))

    if not data_path.exists():
        print(f" No existe dataset: {data_path}")
        sys.exit(2)

    df = pd.read_parquet(data_path)

    columns_rules: Dict[str, Dict[str, Any]] = schema.get("columns", {})
    all_errors: List[str] = []
    all_warnings: List[str] = []
    col_stats: Dict[str, Any] = {}

    for col, rules in columns_rules.items():
        errs, warns, stats = validate_column(df, col, rules)
        all_errors.extend(errs)
        all_warnings.extend(warns)
        if stats:
            col_stats[col] = stats

    report = {
        "generated_at_utc": utc_now_iso(),
        "dataset": schema.get("dataset", "features"),
        "data_path": str(data_path),
        "rows": int(len(df)),
        "cols": int(df.shape[1]),
        "errors_count": int(len(all_errors)),
        "warnings_count": int(len(all_warnings)),
        "errors": all_errors[:200],      # evita reportes enormes
        "warnings": all_warnings[:200],  # evita reportes enormes
        "column_stats": col_stats,
        "schema_path": str(SCHEMA_PATH),
        "status": "fail" if all_errors else "ok"
    }

    OUT_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if all_errors:
        print(" Feature Validation FALLÓ")
        for e in all_errors[:20]:
            print(" -", e)
        if len(all_errors) > 20:
            print(f" ... ({len(all_errors)-20} errores más)")
        print(f"\n Reporte: {OUT_REPORT}")
        sys.exit(1)

    print(" Feature Validation OK")
    if all_warnings:
        print(" Warnings:")
        for w in all_warnings[:10]:
            print(" -", w)
        if len(all_warnings) > 10:
            print(f" ... ({len(all_warnings)-10} warnings más)")
    print(f"\n Reporte: {OUT_REPORT}")
    sys.exit(0)


if __name__ == "__main__":
    main()
