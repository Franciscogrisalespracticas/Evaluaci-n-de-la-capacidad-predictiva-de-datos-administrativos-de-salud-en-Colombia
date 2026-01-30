# etl/run_validate.py
import os
import pandas as pd
import yaml
from etl.validate import load_schema, validate_dataframe
from etl.utils_logging import write_json, ensure_dir, now_iso

def load_config(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def main():
    cfg = load_config("configs/etl_config.yaml")
    raw_path = cfg["paths"]["raw_csv"]
    reports_dir = cfg["paths"]["reports_dir"]
    ensure_dir(reports_dir)

    schema = load_schema("contracts/rips_schema.yaml")

    df = pd.read_csv(
        raw_path,
        encoding=cfg["csv"]["encoding"],
        sep=cfg["csv"]["sep"],
        low_memory=cfg["csv"].get("low_memory", True),
    )

    report = validate_dataframe(
        df,
        schema,
        fail_on_missing=cfg["validation"]["fail_on_missing_columns"],
        fail_on_type=cfg["validation"]["fail_on_type_mismatch"],
    )

    report["dataset"] = cfg["dataset_name"]
    report["raw_path"] = raw_path
    report["run_at"] = now_iso()

    out = os.path.join(reports_dir, "validation_report.json")
    write_json(out, report)

    print(f"Reporte generado: {out}")
    print(f"Estado: {report['status']}")
    if report["issues"]["missing_required_columns"]:
        print("Faltan columnas requeridas:", report["issues"]["missing_required_columns"])
    if report["issues"]["unexpected_columns"]:
        print("Columnas inesperadas:", report["issues"]["unexpected_columns"])

if __name__ == "__main__":
    main()
