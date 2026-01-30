"""
Exploración inicial (EDA básica) de un CSV grande (RIPS Colombia).

Objetivo:
- Conocer tamaño, columnas, tipos
- Revisar calidad básica (nulos, duplicados)
- Identificar columnas candidatas para ETL
- Dejar un pequeño reporte en reports/

Nota:
- Por defecto leemos una MUESTRA (nrows) para no romper RAM.
- Luego, si todo va bien, se puede escalar a lectura completa o por chunks.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd


# ==========================
# 1) CONFIGURACIÓN
# ==========================
BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
REPORTS_DIR = BASE_DIR / "reports"
REPORTS_DIR.mkdir(exist_ok=True)

CSV_NAME = "Rips.csv"
CSV_FILE = RAW_DIR / CSV_NAME

# Lee solo una muestra para exploración inicial (ajústalo si quieres)
NROWS_SAMPLE = 50_000

# Si tu PC es limitada, reduce esto a 10_000 o 5_000
# NROWS_SAMPLE = 10_000


# ==========================
# 2) UTILIDADES
# ==========================
def human_int(n: int) -> str:
    """Formato amigable para enteros grandes."""
    return f"{n:,}".replace(",", ".")


def top_missing(df: pd.DataFrame, top: int = 15) -> pd.Series:
    """Devuelve top columnas con más valores nulos."""
    return df.isna().sum().sort_values(ascending=False).head(top)


# ==========================
# 3) CARGA (MUESTRA)
# ==========================
def load_sample(csv_path: Path, nrows: int) -> pd.DataFrame:
    """
    Carga una muestra del CSV.
    low_memory=False reduce inferencias raras de tipos por bloques.
    """
    if not csv_path.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {csv_path}")

    print(" Loading sample from CSV...")
    print(f"   Archivo: {csv_path.name}")
    print(f"   Filas (muestra): {human_int(nrows)}\n")

    df = pd.read_csv(csv_path, low_memory=False, nrows=nrows)
    return df


# ==========================
# 4) EXPLORACIÓN BÁSICA
# ==========================
def explore(df: pd.DataFrame) -> dict:
    """
    Genera un resumen básico del dataset:
    - tamaño
    - columnas
    - tipos
    - nulos
    - duplicados (en la muestra)
    """
    rows, cols = df.shape

    print("Basic size")
    print(f"   Rows: {human_int(rows)}")
    print(f"   Cols: {human_int(cols)}\n")

    print("Columns")
    print(df.columns.tolist(), "\n")

    print("DataFrame info (tipos y memoria)")
    df.info()
    print()

    missing = df.isna().sum()
    missing_pct = (missing / len(df) * 100).round(2)

    print("Missing values (Top 15)")
    print(top_missing(df, top=15))
    print()

    dup = int(df.duplicated().sum())
    print(f"Duplicated rows (in sample): {human_int(dup)}\n")

    print("First rows")
    print(df.head(5))
    print()

    # Resumen para reporte
    summary = {
        "timestamp": datetime.now().isoformat(),
        "sample_rows": int(rows),
        "columns_count": int(cols),
        "columns": df.columns.tolist(),
        "dtypes": {c: str(t) for c, t in df.dtypes.items()},
        "missing_top15": top_missing(df, top=15).to_dict(),
        "missing_pct_top15": (
            (df.isna().sum().sort_values(ascending=False).head(15) / len(df) * 100)
            .round(2)
            .to_dict()
        ),
        "duplicated_rows_in_sample": dup,
    }

    return summary


# ==========================
# 5) GUARDAR REPORTE
# ==========================
def save_report(report: dict) -> Path:
    """
    Guarda el resumen en reports/explore_report.json
    """
    out = REPORTS_DIR / "explore_report.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Report saved: {out}")
    return out


# ==========================
# 6) MAIN
# ==========================
def main() -> None:
    df = load_sample(CSV_FILE, NROWS_SAMPLE)
    report = explore(df)
    save_report(report)


if __name__ == "__main__":
    main()
