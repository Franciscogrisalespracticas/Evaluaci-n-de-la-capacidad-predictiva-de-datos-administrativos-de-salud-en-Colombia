# etl/gold.py
import os
from collections import defaultdict
from typing import Dict, Any, Tuple, Optional

import pandas as pd

from .utils_logging import ensure_dir, now_iso

REQ_COLS = ["Año", "NumeroAtenciones", "Diagnostico"]

# NUEVO: nombre sugerido del gold base (puedes cambiarlo)
DEFAULT_GOLD_BASE_NAME = "rips_gold_base.parquet"


def _list_silver_parts(silver_dir: str, max_parts: int = 0):
    files = sorted([f for f in os.listdir(silver_dir) if f.endswith(".parquet") and "part_" in f])
    if max_parts and max_parts > 0:
        files = files[:max_parts]
    if not files:
        raise FileNotFoundError(f"No encontré archivos SILVER .parquet en: {silver_dir}")
    return files


# =========================
# GOLD AGREGADO (lo que ya tienes)
# =========================

def gold_atenciones_por_anio(silver_dir: str, max_parts: int = 0) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    files = _list_silver_parts(silver_dir, max_parts=max_parts)

    agg = defaultdict(int)
    rows_read = 0
    parts = 0

    for fname in files:
        df = pd.read_parquet(os.path.join(silver_dir, fname))
        parts += 1
        rows_read += int(df.shape[0])

        if "Año" not in df.columns or "NumeroAtenciones" not in df.columns:
            raise ValueError(f"Faltan columnas requeridas en {fname}. Se esperaban: Año, NumeroAtenciones")

        # sumatoria por año
        g = df.groupby("Año", dropna=False)["NumeroAtenciones"].sum()

        for k, v in g.items():
            if pd.isna(k):
                continue
            agg[int(k)] += int(v) if not pd.isna(v) else 0

    out = (
        pd.DataFrame([{"Año": k, "TotalAtenciones": v} for k, v in agg.items()])
        .sort_values("Año")
        .reset_index(drop=True)
    )

    meta = {
        "metric": "atenciones_por_anio",
        "parts_processed": parts,
        "rows_read_total": rows_read,
        "years_count": int(out.shape[0]),
    }
    return out, meta


def gold_top_diagnosticos_por_anio(silver_dir: str, top_n: int = 10, max_parts: int = 0) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    files = _list_silver_parts(silver_dir, max_parts=max_parts)

    # agregamos por (Año, Diagnostico)
    agg = defaultdict(int)
    rows_read = 0
    parts = 0

    for fname in files:
        df = pd.read_parquet(os.path.join(silver_dir, fname))
        parts += 1
        rows_read += int(df.shape[0])

        for col in REQ_COLS:
            if col not in df.columns:
                raise ValueError(f"Falta la columna '{col}' en {fname} (requerida para top diagnósticos).")

        # sumar por año/diagnóstico
        g = df.groupby(["Año", "Diagnostico"], dropna=False)["NumeroAtenciones"].sum()

        for (anio, diag), v in g.items():
            if pd.isna(anio) or pd.isna(diag):
                continue
            agg[(int(anio), str(diag))] += int(v) if not pd.isna(v) else 0

    # convertir a dataframe
    tmp = pd.DataFrame(
        [{"Año": a, "Diagnostico": d, "TotalAtenciones": v} for (a, d), v in agg.items()]
    )

    # top N por año
    tmp = tmp.sort_values(["Año", "TotalAtenciones"], ascending=[True, False])
    out = tmp.groupby("Año").head(top_n).reset_index(drop=True)

    meta = {
        "metric": "top_diagnosticos_por_anio",
        "top_n": top_n,
        "parts_processed": parts,
        "rows_read_total": rows_read,
        "rows_out": int(out.shape[0]),
    }
    return out, meta


# =========================
# NUEVO: GOLD BASE (nivel fila)
# =========================

def gold_base_dataset(silver_dir: str, max_parts: int = 0) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Construye un Gold Base a nivel fila (atención).
    Este dataset es el insumo ideal para Feature Engineering.
    """
    files = _list_silver_parts(silver_dir, max_parts=max_parts)

    frames = []
    rows_read = 0
    parts = 0

    for fname in files:
        df = pd.read_parquet(os.path.join(silver_dir, fname))
        parts += 1
        rows_read += int(df.shape[0])

        # Mínimo requerido para feature engineering en tu caso (ajustable)
        # No forzamos todo, solo verificamos que exista lo básico.
        for col in ["Año", "Diagnostico", "NumeroAtenciones"]:
            if col not in df.columns:
                raise ValueError(
                    f"Falta la columna '{col}' en {fname}. "
                    f"El Gold Base necesita al menos: Año, Diagnostico, NumeroAtenciones"
                )

        frames.append(df)

    out = pd.concat(frames, ignore_index=True)

    meta = {
        "metric": "gold_base_dataset",
        "parts_processed": parts,
        "rows_read_total": rows_read,
        "rows_out": int(out.shape[0]),
        "note": "Dataset a nivel fila (silver concatenado) para Feature Engineering.",
    }
    return out, meta


def run_gold(
    silver_dir: str,
    gold_dir: str,
    out_atenciones: str,
    out_top_diag: str,
    top_n: int,
    max_parts: int = 0,
    # NUEVO: permitir activar/desactivar gold base sin romper nada
    write_gold_base: bool = True,
    out_gold_base: str = DEFAULT_GOLD_BASE_NAME,
) -> Dict[str, Any]:
    ensure_dir(gold_dir)

    outputs: Dict[str, str] = {}
    metrics = []

    #  guardar primero el Gold Base (nivel fila), NO afecta tus agregados
    if write_gold_base:
        df_base, meta_base = gold_base_dataset(silver_dir, max_parts=max_parts)
        path_base = os.path.join(gold_dir, out_gold_base)
        df_base.to_parquet(path_base, index=False)
        outputs["gold_base_dataset"] = path_base
        metrics.append(meta_base)

    # Métrica 1 (agregado)
    df1, meta1 = gold_atenciones_por_anio(silver_dir, max_parts=max_parts)
    path1 = os.path.join(gold_dir, out_atenciones)
    df1.to_parquet(path1, index=False)
    outputs["atenciones_por_anio"] = path1
    metrics.append(meta1)

    # Métrica 2 (agregado)
    df2, meta2 = gold_top_diagnosticos_por_anio(silver_dir, top_n=top_n, max_parts=max_parts)
    path2 = os.path.join(gold_dir, out_top_diag)
    df2.to_parquet(path2, index=False)
    outputs["top_diagnosticos_por_anio"] = path2
    metrics.append(meta2)

    report = {
        "generated_at": now_iso(),
        "status": "ok",
        "layer": "gold",
        "input_dir": silver_dir,
        "output_dir": gold_dir,
        "max_parts": max_parts,
        "outputs": outputs,
        "metrics": metrics,
    }
    return report
