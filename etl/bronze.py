# etl/bronze.py
import os
import hashlib
import pandas as pd

from .utils_logging import ensure_dir, write_json, now_iso

def sha256_file(path: str, block_size: int = 1024 * 1024) -> str:
    """Hash SHA256 por bloques (pro: no carga todo a RAM)."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(block_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()

def build_bronze(
    raw_csv: str,
    output_dir: str,
    *,
    dataset_prefix: str = "rips_bronze",
    encoding: str = "utf-8",
    sep: str = ",",
    chunk_rows: int = 500_000,
    low_memory: bool = True,
    parquet_compression: str = "snappy",
):
    ensure_dir(output_dir)

    if not os.path.exists(raw_csv):
        raise FileNotFoundError(f"No existe el archivo RAW: {raw_csv}")

    # 1) Integridad del RAW
    raw_hash = sha256_file(raw_csv)
    raw_size_bytes = os.path.getsize(raw_csv)

    # 2) Lectura por chunks (pro: escalable)
    chunk_iter = pd.read_csv(
        raw_csv,
        encoding=encoding,
        sep=sep,
        low_memory=low_memory,
        chunksize=chunk_rows,
    )

    parts = 0
    total_rows = 0
    columns = None
    manifest_files = []

    for df in chunk_iter:
        if columns is None:
            columns = list(df.columns)

        out_name = f"{dataset_prefix}_part_{parts:05d}.parquet"
        out_path = os.path.join(output_dir, out_name)

        df.to_parquet(out_path, index=False, compression=parquet_compression)

        manifest_files.append(out_name)
        total_rows += int(df.shape[0])
        parts += 1

    report = {
        "generated_at": now_iso(),
        "status": "ok",
        "layer": "bronze",
        "raw": {
            "path": raw_csv,
            "sha256": raw_hash,
            "size_bytes": raw_size_bytes,
        },
        "output": {
            "dir": output_dir,
            "dataset_prefix": dataset_prefix,
            "parquet_compression": parquet_compression,
            "parts": parts,
            "total_rows": total_rows,
            "cols": len(columns) if columns else 0,
            "columns": columns or [],
        },
        "manifest": {
            "files": manifest_files[:50],  # mostramos primeros 50 para no inflar el JSON
            "files_count": len(manifest_files),
            "note": "Si necesitas la lista completa, la guardamos en un manifest separado.",
        }
    }

    return report, manifest_files

def save_manifest(output_dir: str, manifest_files: list):
    """Manifest completo (pro): lista total de parquet generados."""
    ensure_dir(output_dir)
    path = os.path.join(output_dir, "manifest_bronze.txt")
    with open(path, "w", encoding="utf-8") as f:
        for name in manifest_files:
            f.write(name + "\n")
    return path
