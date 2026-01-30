# analysis/ingest.py
"""
PASO 1 (PRO) — INGESTA + PROFILING + AUDITORÍA (SIN LIMPIEZA)

Objetivo:
- Leer datos crudos (sin modificarlos).
- Medir calidad inicial (profiling).
- Generar evidencia técnica (hash, tamaños, columnas, nulos, frecuencias).
- Validar "suavemente" contra contrato (schema) si existe.
- Detectar anomalías tempranas (sin corregir).

Salidas:
- reports/ingestion_report.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd


# -----------------------------
# Helpers
# -----------------------------
def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def try_read_yaml_contract(path: Path) -> Optional[dict]:
    """
    Intenta leer YAML del contrato.
    - Si PyYAML no está instalado, no falla: retorna None.
    """
    try:
        import yaml  # type: ignore
    except Exception:
        return None

    try:
        with path.open("r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    except Exception:
        return None


def find_default_input(data_dir: Path) -> Optional[Path]:
    """
    Busca un CSV dentro de data/ (o subcarpetas) y toma el más recientemente modificado.
    """
    if not data_dir.exists():
        return None
    csvs = list(data_dir.rglob("*.csv"))
    if not csvs:
        return None
    csvs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return csvs[0]


def safe_top_values(series: pd.Series, k: int = 5) -> List[dict]:
    """
    Top K valores (frecuencia) sin explotar memoria.
    """
    s = series.dropna()
    if s.empty:
        return []
    vc = s.value_counts(dropna=True).head(k)
    return [{"value": str(idx), "count": int(cnt)} for idx, cnt in vc.items()]


def infer_semantic_anomalies(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Detecta anomalías típicas por nombres de columnas:
    - edad: <0 o >120
    - valor_* / monto*: negativos
    - fecha_*: fechas futuras (si parseables)
    """
    anomalies: Dict[str, Any] = {}

    # Edad fuera de rango
    for col in df.columns:
        c = col.lower()
        if c in {"edad", "age"} or "edad" in c:
            s = pd.to_numeric(df[col], errors="coerce")
            bad = df[s.notna() & ((s < 0) | (s > 120))]
            anomalies["edad_fuera_rango"] = {"column": col, "count": int(len(bad))}
            break

    # Valores negativos
    money_cols = [c for c in df.columns if c.lower().startswith("valor") or "monto" in c.lower()]
    neg_total = 0
    neg_cols = []
    for col in money_cols:
        s = pd.to_numeric(df[col], errors="coerce")
        neg = int((s < 0).sum(skipna=True))
        if neg > 0:
            neg_total += neg
            neg_cols.append({"column": col, "negative_count": neg})
    if money_cols:
        anomalies["valores_negativos"] = {"total_negative_values": neg_total, "by_column": neg_cols}

    # Fechas futuras (solo columnas que parezcan fechas)
    date_cols = [c for c in df.columns if ("fecha" in c.lower()) or ("date" in c.lower()) or ("time" in c.lower())]
    future_hits = []
    today = pd.Timestamp.utcnow().normalize()
    for col in date_cols[:20]:  # límite para rendimiento
        parsed = pd.to_datetime(df[col], errors="coerce", utc=True, dayfirst=True)
        fut = int((parsed > today).sum(skipna=True))
        if fut > 0:
            future_hits.append({"column": col, "future_count": fut})
    if date_cols:
        anomalies["fechas_futuras"] = {"by_column": future_hits, "checked_columns": len(date_cols[:20])}

    return anomalies


def column_profile(
    df: pd.DataFrame,
    *,
    topk: int = 5,
    fast: bool = False
) -> Dict[str, Any]:
    """
    Profiling por columna:
    - dtype
    - nulos
    - únicos
    - top valores (si fast=False)
    - min/max numérico
    - min/max fecha (solo si parece fecha y fast=False)
    - longitudes string
    """
    out: Dict[str, Any] = {}
    n = len(df)

    for col in df.columns:
        s = df[col]
        info: Dict[str, Any] = {
            "dtype": str(s.dtype),
            "null_count": int(s.isna().sum()),
            "null_ratio": float(s.isna().mean()) if n else 0.0,
            "unique_count": int(s.nunique(dropna=True)),
        }

        # Top values (puede ser pesado)
        if not fast:
            info["top_values"] = safe_top_values(s, k=topk)

        # Numéricos
        s_num = pd.to_numeric(s, errors="coerce")
        if s_num.notna().any():
            info["numeric_min"] = float(s_num.min(skipna=True))
            info["numeric_max"] = float(s_num.max(skipna=True))

        # Fechas: SOLO si parece fecha, y SOLO si fast=False
        if not fast:
            col_lower = col.lower()
            looks_like_date = ("fecha" in col_lower) or ("date" in col_lower) or ("time" in col_lower)
            if looks_like_date:
                s_dt = pd.to_datetime(s, errors="coerce", dayfirst=True)
                if s_dt.notna().any():
                    info["date_min"] = str(s_dt.min(skipna=True))
                    info["date_max"] = str(s_dt.max(skipna=True))

        # Longitud strings
        if s.dtype == "object":
            s_str = s.dropna().astype(str)
            if not s_str.empty:
                lengths = s_str.str.len()
                info["str_len_min"] = int(lengths.min())
                info["str_len_max"] = int(lengths.max())

        out[col] = info

    return out


def schema_soft_check(df: pd.DataFrame, contract: dict) -> Dict[str, Any]:
    """
    Valida suavemente contra contrato:
    - missing_columns
    - extra_columns
    - missing_required
    - type_warnings (heurístico)
    """
    expected_cols = []
    required_cols = []
    expected_types: Dict[str, Any] = {}

    for c in contract.get("columns", []):
        name = c.get("name")
        if not name:
            continue
        expected_cols.append(name)
        expected_types[name] = c.get("type")
        if c.get("required", False):
            required_cols.append(name)

    df_cols = list(df.columns)

    missing = sorted(list(set(expected_cols) - set(df_cols)))
    extra = sorted(list(set(df_cols) - set(expected_cols)))
    missing_required = sorted(list(set(required_cols) - set(df_cols)))

    type_warnings = []
    for col in set(expected_cols).intersection(df_cols):
        exp = str(expected_types.get(col, "")).lower()
        got = str(df[col].dtype).lower()

        if exp in {"int", "integer"} and "int" not in got:
            type_warnings.append({"column": col, "expected": exp, "got": got})
        if exp in {"float", "numeric", "number"} and not (("float" in got) or ("int" in got)):
            type_warnings.append({"column": col, "expected": exp, "got": got})
        if exp in {"date", "datetime"} and "datetime" not in got:
            type_warnings.append({"column": col, "expected": exp, "got": got})

    return {
        "expected_columns_count": len(expected_cols),
        "missing_columns": missing,
        "extra_columns": extra,
        "missing_required_columns": missing_required,
        "type_warnings": type_warnings,
        "note": "Validación suave: no bloquea el proceso, solo reporta diferencias.",
    }


# -----------------------------
# Main
# -----------------------------
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=str, default="", help="Ruta del CSV. Si no se da, se busca en data/")
    parser.add_argument("--out", type=str, default="", help="Ruta del reporte JSON (default: reports/ingestion_report.json)")
    parser.add_argument("--sample-rows", type=int, default=0, help="Si >0, lee solo N filas (modo rápido de lectura).")

    # Controles PRO de rendimiento
    parser.add_argument("--profile-cols", type=int, default=0, help="Si >0, perfila solo las primeras N columnas.")
    parser.add_argument("--topk", type=int, default=5, help="Top K valores por columna (si fast=False).")
    parser.add_argument("--fast", action="store_true", help="Modo rápido: desactiva top_values y min/max fecha.")

    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parents[1]
    data_dir = base_dir / "data"
    reports_dir = base_dir / "reports"
    contracts_dir = base_dir / "contracts"
    reports_dir.mkdir(exist_ok=True)

    # Input
    if args.input:
        input_path = Path(args.input)
        if not input_path.is_absolute():
            input_path = (base_dir / input_path).resolve()
    else:
        detected = find_default_input(data_dir)
        if detected is None:
            raise FileNotFoundError("No encontré CSV en la carpeta data/. Usa --input para especificar el archivo.")
        input_path = detected

    if not input_path.exists():
        raise FileNotFoundError(f"No existe el archivo de entrada: {input_path}")

    # Output
    out_path = Path(args.out) if args.out else (reports_dir / "ingestion_report.json")
    if not out_path.is_absolute():
        out_path = (base_dir / out_path).resolve()

    # Report base
    report: Dict[str, Any] = {
        "step": "Paso 1 - Ingesta PRO (sin limpieza)",
        "timestamp_utc": utc_now_iso(),
        "input": {
            "path": str(input_path),
            "file_name": input_path.name,
            "size_bytes": int(input_path.stat().st_size),
            "sha256": sha256_file(input_path),
            "modified_time_utc": datetime.fromtimestamp(input_path.stat().st_mtime, tz=timezone.utc).isoformat(),
        },
        "read": {"engine": "pandas.read_csv", "sample_rows": int(args.sample_rows)},
        "dataset": {},
        "profiling": {},
        "anomalies": {},
        "schema_check": {},
        "notes": [],
    }

    # Lectura (sin transformar)
    read_kwargs: Dict[str, Any] = {"low_memory": False}
    if args.sample_rows and args.sample_rows > 0:
        read_kwargs["nrows"] = int(args.sample_rows)

    df = pd.read_csv(input_path, encoding="latin-1", **read_kwargs)
    # Dataset info
    report["dataset"] = {
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "column_names": list(df.columns),
        "memory_mb_estimate": float(df.memory_usage(deep=True).sum() / (1024 * 1024)),
        "dtypes": {c: str(df[c].dtype) for c in df.columns},
    }

    # Profiling controlado
    prof_df = df
    if args.profile_cols and args.profile_cols > 0:
        cols = list(df.columns)[: int(args.profile_cols)]
        prof_df = df[cols]
        report["notes"].append(f"Profiling limitado a primeras {len(cols)} columnas por rendimiento.")

    report["profiling"] = {
        "fast_mode": bool(args.fast),
        "topk": int(args.topk),
        "profiled_columns": int(prof_df.shape[1]),
        "total_columns": int(df.shape[1]),
        "per_column": column_profile(prof_df, topk=int(args.topk), fast=bool(args.fast)),
    }

    # Anomalías semánticas típicas
    report["anomalies"] = infer_semantic_anomalies(df)

    # Schema check (si existe contrato)
    contract_path = contracts_dir / "rips_schema.yaml"
    contract = try_read_yaml_contract(contract_path) if contract_path.exists() else None

    if contract is None:
        report["schema_check"] = {
            "available": False,
            "contract_path": str(contract_path),
            "reason": "No se pudo leer el contrato (puede faltar PyYAML o el archivo no existe).",
        }
        report["notes"].append("Para validación YAML: pip install pyyaml")
    else:
        report["schema_check"] = {
            "available": True,
            "contract_path": str(contract_path),
            "results": schema_soft_check(df, contract),
        }

    # Guardar reporte
    out_path.parent.mkdir(exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print("Ingesta PRO completada.")
    print(f"Input : {input_path}")
    print(f"Report: {out_path}")
    print(f"Rows  : {report['dataset']['rows']} | Cols: {report['dataset']['columns']}")


if __name__ == "__main__":
    main()
