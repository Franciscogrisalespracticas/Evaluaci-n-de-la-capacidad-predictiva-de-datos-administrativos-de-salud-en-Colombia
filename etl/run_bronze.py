# etl/run_bronze.py
import os
import yaml

from .bronze import build_bronze, save_manifest
from .utils_logging import ensure_dir, write_json, now_iso

def load_config(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def main():
    cfg = load_config("configs/etl_config.yaml")

    raw_csv = cfg["paths"]["raw_csv"]
    reports_dir = cfg["paths"]["reports_dir"]
    ensure_dir(reports_dir)

    bronze_cfg = cfg["bronze"]
    output_dir = bronze_cfg["output_dir"]

    print("1) Iniciando BRONZE...")
    print("2) Leyendo RAW por chunks y escribiendo Parquet... (puede tardar en 38M filas)")

    report, manifest_files = build_bronze(
        raw_csv=raw_csv,
        output_dir=output_dir,
        dataset_prefix=bronze_cfg.get("dataset_prefix", "rips_bronze"),
        encoding=cfg["csv"]["encoding"],
        sep=cfg["csv"]["sep"],
        chunk_rows=int(bronze_cfg.get("chunk_rows", 500000)),
        low_memory=cfg["csv"].get("low_memory", True),
        parquet_compression=bronze_cfg.get("parquet_compression", "snappy"),
    )

    report["run_at"] = now_iso()

    # Reporte principal
    out_report = os.path.join(reports_dir, "bronze_report.json")
    write_json(out_report, report)

    # Manifest completo
    manifest_path = save_manifest(output_dir, manifest_files)

    print(f" BRONZE listo: {output_dir}")
    print(f" Reporte: {out_report}")
    print(f" Manifest: {manifest_path}")
    print(f"Partes: {report['output']['parts']} | Filas: {report['output']['total_rows']}")

if __name__ == "__main__":
    main()
