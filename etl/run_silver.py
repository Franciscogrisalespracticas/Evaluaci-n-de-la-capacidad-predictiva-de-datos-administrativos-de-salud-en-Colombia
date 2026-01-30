# etl/run_silver.py
import os
import yaml
from .silver import run_silver_layer
from .utils_logging import ensure_dir, write_json, now_iso

def load_config(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def main():
    cfg = load_config("configs/etl_config.yaml")

    reports_dir = cfg["paths"]["reports_dir"]
    ensure_dir(reports_dir)

    silver_cfg = cfg["silver"]

    report, quality = run_silver_layer(
        bronze_dir=silver_cfg["input_dir"],
        silver_dir=silver_cfg["output_dir"],
        schema_path="contracts/rips_schema.yaml",
        dataset_prefix=silver_cfg.get("dataset_prefix", "rips_silver"),
        drop_unexpected_columns=bool(silver_cfg.get("drop_unexpected_columns", True)),
        parse_dates=bool(silver_cfg.get("parse_dates", True)),
        deduplicate=bool(silver_cfg.get("deduplicate", False)),
        deduplicate_subset=silver_cfg.get("deduplicate_subset", []),
        max_parts=int(silver_cfg.get("max_parts", 0)),
    )

    report["run_at"] = now_iso()

    out_report = os.path.join(reports_dir, "silver_report.json")
    out_quality = os.path.join(reports_dir, "data_quality_report.json")

    write_json(out_report, report)
    write_json(out_quality, quality)

    print(f" SILVER listo: {silver_cfg['output_dir']}")
    print(f" Reporte: {out_report}")
    print(f" Calidad: {out_quality}")
    print(f"Partes: {report['parts_processed']} | Filas in/out: {report['rows_in_total']} / {report['rows_out_total']}")

if __name__ == "__main__":
    main()
