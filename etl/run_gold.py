# etl/run_gold.py
import os
import yaml

from .gold import run_gold
from .utils_logging import ensure_dir, write_json, now_iso

def load_config(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def main():
    cfg = load_config("configs/etl_config.yaml")

    reports_dir = cfg["paths"]["reports_dir"]
    ensure_dir(reports_dir)

    gold_cfg = cfg["gold"]

    report = run_gold(
        silver_dir=gold_cfg["input_dir"],
        gold_dir=gold_cfg["output_dir"],
        out_atenciones=gold_cfg["metrics"]["atenciones_por_anio"],
        out_top_diag=gold_cfg["metrics"]["top_diagnosticos_por_anio"],
        top_n=int(gold_cfg.get("top_n", 10)),
        max_parts=int(gold_cfg.get("max_parts", 0)),
    )

    report["run_at"] = now_iso()

    out_report = os.path.join(reports_dir, "gold_report.json")
    write_json(out_report, report)

    print(f"GOLD listo: {gold_cfg['output_dir']}")
    print(f"Reporte: {out_report}")
    for m in report["metrics"]:
        print(f"- {m['metric']} | parts={m['parts_processed']} | rows_read={m['rows_read_total']}")

if __name__ == "__main__":
    main()
