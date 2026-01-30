"""
Feature Layer Builder (Step 3)
- Lee datos Gold Base (Parquet/CSV)
- Genera features analíticas robustas (aunque falten edad/sexo/fechas)
- Guarda features.parquet y features_report.json

Ejemplo:
  python features/build_features.py --input data/processed/gold/rips_gold_base.parquet --outdir features
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Optional, Tuple, List

import pandas as pd


# =========================
# 1) CONFIGURACIÓN
# =========================

# Mapeo de columnas para tu caso (RIPS en español).
# Si alguna columna en tu dataset tiene otro nombre, agrégala a la lista.
COLUMN_MAP: Dict[str, List[str]] = {
    #  Opción A: entidad = fila (usamos índice como id técnico)
    "entity_id": ["__index__"],

    # Demográficas (opcionales)
    "age": ["Edad", "EDAD", "edad", "EdadPaciente", "Edad_Paciente"],
    "sex": ["Sexo", "SEXO", "sexo", "Genero", "Género", "GENERO"],

    # Clínicas / dominio
    "diagnosis": ["Diagnostico", "DIAGNOSTICO", "diagnóstico", "Dx", "DX"],

    # Temporales (opcionales)
    "visit_date": ["FechaAtencion", "FECHA_ATENCION", "fecha_atencion", "Fecha", "FECHA"],
    "admission_date": ["FechaIngreso", "FECHA_INGRESO", "fecha_ingreso"],

    # Métrica RIPS / tiempo
    "num_atenciones": ["NumeroAtenciones", "NUMEROATENCIONES", "numeroatenciones", "numero_atenciones"],
    "year": ["Año", "ANO", "anio", "AñoAtencion"],
}

# Bins para grupo de edad (si hay edad)
AGE_BINS = [0, 12, 17, 29, 44, 59, 74, 200]
AGE_LABELS = ["0-12", "13-17", "18-29", "30-44", "45-59", "60-74", "75+"]

ADULTO_MAYOR_UMBRAL = 60


# =========================
# 2) UTILIDADES
# =========================

def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def find_first_existing_column(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    cols_lower = {c.lower(): c for c in df.columns}
    for cand in candidates:
        if cand.lower() in cols_lower:
            return cols_lower[cand.lower()]
    return None

def resolve_columns(df: pd.DataFrame) -> Dict[str, Optional[str]]:
    resolved: Dict[str, Optional[str]] = {}
    for canonical, candidates in COLUMN_MAP.items():
        resolved[canonical] = find_first_existing_column(df, candidates)
    return resolved

def read_gold(input_path: Path) -> pd.DataFrame:
    if not input_path.exists():
        raise FileNotFoundError(f"No existe el archivo de entrada: {input_path}")

    suffix = input_path.suffix.lower()
    if suffix == ".parquet":
        return pd.read_parquet(input_path)
    if suffix == ".csv":
        return pd.read_csv(input_path)
    raise ValueError(f"Formato no soportado: {suffix}. Usa .parquet o .csv")

def safe_to_datetime(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce", utc=False)

def normalize_sex(x: object) -> str:
    if pd.isna(x):
        return "unknown"
    s = str(x).strip().lower()
    if s in ["m", "masculino", "male", "hombre"]:
        return "male"
    if s in ["f", "femenino", "female", "mujer"]:
        return "female"
    return "other"

def categorize_diagnosis(x: object) -> str:
    """
    Categoriza diagnóstico para reducir cardinalidad.
    Si es CIE-10, agrupa por primera letra.
    """
    if pd.isna(x):
        return "unknown"
    s = str(x).strip().upper()
    if not s:
        return "unknown"
    first = s[0]
    if first.isalpha():
        return f"CIE10_{first}"
    return "other"


# =========================
# 3) FEATURE ENGINEERING (ROBUSTO)
# =========================

def build_features(df_gold: pd.DataFrame, cols: Dict[str, Optional[str]]) -> Tuple[pd.DataFrame, Dict]:
    """
    Construye features por entidad (Opción A: cada fila es una entidad/atención).
    Retorna (df_features, report_dict).
    """
    eid = cols.get("entity_id")
    if not eid:
        raise ValueError(
            "No se encontró la columna de entity_id. "
            "Asegúrate de crear df_gold['__index__'] antes de resolve_columns()."
        )

    df = df_gold.copy()

    # Columnas opcionales
    age_col = cols.get("age")
    sex_col = cols.get("sex")
    dx_col = cols.get("diagnosis")
    visit_col = cols.get("visit_date")
    adm_col = cols.get("admission_date")
    num_att_col = cols.get("num_atenciones")
    year_col = cols.get("year")

    # Tipos seguros
    if age_col:
        df[age_col] = pd.to_numeric(df[age_col], errors="coerce")
    if sex_col:
        df[sex_col] = df[sex_col].map(normalize_sex)
    if dx_col:
        df[dx_col] = df[dx_col].astype("string")

    if visit_col:
        df[visit_col] = safe_to_datetime(df[visit_col])
    if adm_col:
        df[adm_col] = safe_to_datetime(df[adm_col])

    if num_att_col:
        df[num_att_col] = pd.to_numeric(df[num_att_col], errors="coerce")

    if year_col:
        df[year_col] = pd.to_numeric(df[year_col], errors="coerce").astype("Int64")

    # =========================
    # Opción A: 1 fila = 1 entidad
    # =========================
    out = pd.DataFrame({
        "entity_id": df[eid].astype("int64") if pd.api.types.is_integer_dtype(df[eid]) else df[eid]
    })

    # ---- Diagnóstico
    if dx_col:
        out["diagnostico_principal"] = df[dx_col].fillna("unknown").astype("string")
        out["diagnostico_categoria"] = out["diagnostico_principal"].map(categorize_diagnosis)
    else:
        out["diagnostico_principal"] = "unknown"
        out["diagnostico_categoria"] = "unknown"

    # ---- Año
    if year_col:
        out["anio"] = df[year_col]
    else:
        out["anio"] = pd.NA

    # ---- Atenciones (RIPS)
    if num_att_col:
        out["atenciones"] = df[num_att_col].fillna(0).astype("int64")
    else:
        # si no existe NumeroAtenciones, asumimos 1 por fila
        out["atenciones"] = 1

    out["log_atenciones"] = (out["atenciones"] + 1).map(lambda x: float(math.log(float(x))))

    # ---- Edad / grupo edad (solo si existe)
    if age_col:
        out["edad"] = df[age_col]
    else:
        out["edad"] = pd.NA

    edad_num = pd.to_numeric(out["edad"], errors="coerce")

    if edad_num.notna().any():
        out["grupo_edad"] = pd.cut(
            edad_num,
            bins=AGE_BINS,
            labels=AGE_LABELS,
            right=True,
            include_lowest=True
        ).astype("string")

        out["adulto_mayor"] = (edad_num >= ADULTO_MAYOR_UMBRAL).fillna(False).astype("int64")
    else:
        out["grupo_edad"] = "unknown"
        out["adulto_mayor"] = 0

    # ---- Sexo (si existe)
    if sex_col:
        out["sexo"] = df[sex_col].fillna("unknown").astype("string")
    else:
        out["sexo"] = "unknown"

    # ---- Fechas (si existen)
    if visit_col:
        out["fecha_visita"] = df[visit_col]
        out["mes_visita"] = df[visit_col].dt.month.astype("Int64")
    else:
        out["fecha_visita"] = pd.NaT
        out["mes_visita"] = pd.NA

    # =========================
    # Features compuestas (interpretables)
    # =========================
    # Score simple y estable: usa señales disponibles
    # - adulto mayor (si existe)
    # - atenciones (intensidad)
    # - diagnóstico (por categoría simple CIE10)
    #
    # Como no tenemos historia por paciente (Opción A), mantenemos un score por registro.
    score = 0
    score += (out["adulto_mayor"] * 35)

    # Intensidad: 0..30 (cap para evitar outliers)
    intensity = out["atenciones"].clip(lower=0, upper=10)  # 10 como cap conservador
    score += (intensity / 10.0 * 30).round(0).astype("int64")

    # Diagnóstico: si pertenece a ciertas letras, suma un poco (regla simple)
    # (Esto es un placeholder razonable. Se puede refinar con conocimiento clínico)
    high_letters = {"I", "C", "E", "J"}  # cardio, cáncer, endocrino, respiratorio (ejemplo)
    out["dx_letter"] = out["diagnostico_categoria"].str.replace("CIE10_", "", regex=False).str[:1]
    score += out["dx_letter"].isin(list(high_letters)).astype("int64") * 15

    out["riesgo_score"] = score.astype("int64")

    def risk_level(s: int) -> str:
        if s >= 70:
            return "high"
        if s >= 40:
            return "medium"
        return "low"

    out["nivel_riesgo"] = out["riesgo_score"].map(risk_level)

    out["alerta_preventiva"] = (
        (out["nivel_riesgo"] == "high") |
        ((out["adulto_mayor"] == 1) & (out["atenciones"] >= 3))
    ).astype("int64")

    out["perfil_paciente"] = out["nivel_riesgo"].map({
        "high": "perfil_alto_riesgo",
        "medium": "perfil_preventivo",
        "low": "perfil_general"
    }).fillna("perfil_general")

    # =========================
    # Reporte ejecutivo
    # =========================
    report = {
        "generated_at_utc": utc_now_iso(),
        "input_rows_gold": int(len(df_gold)),
        "output_rows_features": int(len(out)),
        "features_created": int(out.shape[1] - 1),  # sin entity_id
        "resolved_columns": cols,
        "columns": list(out.columns),
        "null_rates": {c: float(out[c].isna().mean()) for c in out.columns},
        "dtypes": {c: str(out[c].dtype) for c in out.columns},
        "notes": [
            "Feature Layer construido en Opción A: entidad = fila (registro/atención).",
            "El pipeline es robusto: si faltan columnas (edad/sexo/fechas), no se cae.",
            "riesgo_score es un score analítico inicial e interpretable (refinable con reglas del dominio)."
        ]
    }

    return out, report


# =========================
# 4) MAIN
# =========================

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=str, required=True, help="Ruta al archivo Gold Base (.parquet o .csv)")
    parser.add_argument("--outdir", type=str, default="features", help="Directorio de salida para el Feature Layer")
    args = parser.parse_args()

    input_path = Path(args.input)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    df_gold = read_gold(input_path)

    #  Opción A: crear ID técnico por fila (entidad = atención/registro)
    df_gold = df_gold.reset_index(drop=True)
    df_gold["__index__"] = df_gold.index

    cols = resolve_columns(df_gold)

    print("== Columnas detectadas ==")
    for k, v in cols.items():
        print(f"{k:>14}: {v}")

    df_features, report = build_features(df_gold, cols)

    features_path = outdir / "features.parquet"
    report_path = outdir / "features_report.json"

    df_features.to_parquet(features_path, index=False)

    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("\n Feature Layer generado con éxito")
    print(f"- Features: {features_path.resolve()}")
    print(f"- Reporte : {report_path.resolve()}")
    print(f"- Filas   : {len(df_features)}")


if __name__ == "__main__":
    main()
