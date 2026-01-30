# models/evaluate.py
import os
import json
import glob
import joblib
import yaml
import pandas as pd

from datetime import datetime
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    classification_report, confusion_matrix, roc_auc_score,
    mean_absolute_error, r2_score
)

def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)

def latest_model_artifact(model_dir: str) -> str:
    files = sorted(glob.glob(os.path.join(model_dir, "baseline_*.joblib")))
    if not files:
        raise FileNotFoundError("No encontré modelos baseline en models/artifacts. Ejecuta train_baseline.py primero.")
    return files[-1]

def main():
    cfg = load_config("configs/model.yaml")
    features_path = cfg["dataset"]["features_path"]
    task = cfg["modeling"]["task"].strip().lower()
    target = cfg["modeling"]["target"]
    id_cols = cfg["modeling"].get("id_columns", []) or []
    drop_cols = cfg["modeling"].get("drop_columns", []) or []
    test_size = float(cfg["modeling"]["test_size"])
    random_state = int(cfg["modeling"]["random_state"])

    model_dir = cfg["output"]["model_dir"]
    reports_dir = cfg["output"]["reports_dir"]
    ensure_dir(reports_dir)

    df = pd.read_parquet(features_path)
    if target not in df.columns:
        raise ValueError(f"La columna target '{target}' no existe en el dataset.")

    y = df[target].copy()
    drop_all = [c for c in [target, *id_cols, *drop_cols] if c in df.columns]
    X = df.drop(columns=drop_all).copy()

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=random_state,
        stratify=y if task == "classification" and y.nunique() <= 50 else None
    )

    model_path = latest_model_artifact(model_dir)
    model = joblib.load(model_path)

    report = {
        "evaluated_at": datetime.now().isoformat(),
        "model_path": model_path.replace("\\", "/"),
        "task": task,
        "target": target,
        "rows_test": int(X_test.shape[0]),
        "cols_used": X.columns.tolist(),
    }

    if task == "classification":
        pred = model.predict(X_test)
        report["confusion_matrix"] = confusion_matrix(y_test, pred).tolist()
        report["classification_report"] = classification_report(y_test, pred, output_dict=True)

        # ROC-AUC solo binario y si hay proba
        if hasattr(model.named_steps["model"], "predict_proba") and y_test.nunique() == 2:
            proba = model.predict_proba(X_test)[:, 1]
            report["roc_auc"] = float(roc_auc_score(y_test, proba))

    else:
        pred = model.predict(X_test)
        report["mae"] = float(mean_absolute_error(y_test, pred))
        report["r2"] = float(r2_score(y_test, pred))

    out_json = os.path.join(reports_dir, "model_evaluation.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    # También un resumen markdown bonito para portafolio
    out_md = os.path.join(reports_dir, "model_evaluation.md")
    with open(out_md, "w", encoding="utf-8") as f:
        f.write(f"# Model Evaluation\n\n")
        f.write(f"- Date: {report['evaluated_at']}\n")
        f.write(f"- Task: {task}\n")
        f.write(f"- Target: {target}\n")
        f.write(f"- Model: `{report['model_path']}`\n\n")

        if task == "classification":
            f.write("## Confusion Matrix\n\n")
            f.write(f"```\n{report['confusion_matrix']}\n```\n\n")
            if "roc_auc" in report:
                f.write(f"## ROC-AUC\n\n- {report['roc_auc']}\n\n")
            f.write("## Classification Report\n\n")
            f.write("```json\n")
            f.write(json.dumps(report["classification_report"], indent=2, ensure_ascii=False))
            f.write("\n```\n")
        else:
            f.write("## Regression Metrics\n\n")
            f.write(f"- MAE: {report['mae']}\n")
            f.write(f"- R2: {report['r2']}\n")

    print(" Evaluación completada")
    print("Reporte JSON:", out_json)
    print("Reporte MD:", out_md)

if __name__ == "__main__":
    main()
