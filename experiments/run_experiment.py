# experiments/run_experiment.py
import os
import json
import uuid
import argparse
from datetime import datetime

import joblib
import yaml
import pandas as pd

from pandas.api.types import is_numeric_dtype, is_datetime64_any_dtype
from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    average_precision_score,
    confusion_matrix,
)


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def parse_args():
    p = argparse.ArgumentParser(description="Run ML baseline experiments and build leaderboard")

    # Overrides de config
    p.add_argument("--config", default="configs/model.yaml", help="Path to YAML config")
    p.add_argument("--target", default=None, help="Override target column")
    p.add_argument("--test_size", type=float, default=None, help="Override test size")
    p.add_argument("--random_state", type=int, default=None, help="Override random_state")

    # Experiment knobs
    p.add_argument("--drop", default="", help="Comma-separated columns to drop additionally")
    p.add_argument("--keep_only", default="", help="Comma-separated columns to keep ONLY (whitelist). Overrides drop.")
    p.add_argument("--class_weight", default="balanced", choices=["balanced", "none"], help="Class weight strategy")
    p.add_argument("--pos_label", default="medium", help="Positive label for binary metrics (e.g., 'medium')")
    p.add_argument("--name", default="", help="Optional experiment name/tag")

    return p.parse_args()


def infer_columns(df: pd.DataFrame, target: str, id_cols: list, drop_cols: list):
    drop_all = [c for c in [target, *id_cols, *drop_cols] if c in df.columns]
    use_df = df.drop(columns=drop_all).copy()

    # Drop datetimes (si existieran)
    dt_cols = [c for c in use_df.columns if is_datetime64_any_dtype(use_df[c])]
    if dt_cols:
        use_df = use_df.drop(columns=dt_cols)

    num_cols = [c for c in use_df.columns if is_numeric_dtype(use_df[c])]
    cat_cols = [c for c in use_df.columns if c not in num_cols]

    return use_df, num_cols, cat_cols


def build_preprocessor(num_cols, cat_cols):
    num_pipe = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median")),
    ])
    cat_pipe = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ])
    return ColumnTransformer(
        transformers=[
            ("num", num_pipe, num_cols),
            ("cat", cat_pipe, cat_cols),
        ],
        remainder="drop",
        sparse_threshold=0.3,
    )


def compute_binary_metrics(y_true, y_pred, y_proba, pos_label):
    # Convertimos a strings para estabilidad
    y_true_s = y_true.astype(str)
    y_pred_s = pd.Series(y_pred).astype(str)

    metrics = {
        "accuracy": float(accuracy_score(y_true_s, y_pred_s)),
        "f1_macro": float(f1_score(y_true_s, y_pred_s, average="macro")),
        "precision_pos": float(precision_score(y_true_s, y_pred_s, pos_label=str(pos_label), zero_division=0)),
        "recall_pos": float(recall_score(y_true_s, y_pred_s, pos_label=str(pos_label), zero_division=0)),
        "f1_pos": float(f1_score(y_true_s, y_pred_s, pos_label=str(pos_label), zero_division=0)),
        "confusion_matrix": confusion_matrix(y_true_s, y_pred_s, labels=sorted(y_true_s.unique())).tolist(),
        "labels_order": sorted(y_true_s.unique()),
    }

    # ROC-AUC y PR-AUC requieren probabilidades binarias
    if y_proba is not None:
        # y_proba corresponde a prob del "pos_label" si lo mapeamos correctamente
        metrics["roc_auc"] = float(roc_auc_score((y_true_s == str(pos_label)).astype(int), y_proba))
        metrics["pr_auc"] = float(average_precision_score((y_true_s == str(pos_label)).astype(int), y_proba))

    return metrics


def update_leaderboard(leaderboard_path: str, run_row: dict):
    cols = [
        "run_id", "created_at", "exp_name", "target", "rows", "n_features_raw",
        "class_weight", "pos_label",
        "accuracy", "f1_macro", "precision_pos", "recall_pos", "f1_pos", "roc_auc", "pr_auc",
        "drop_cols", "keep_only", "model_path"
    ]

    if os.path.exists(leaderboard_path):
        lb = pd.read_csv(leaderboard_path)
    else:
        lb = pd.DataFrame(columns=cols)

    # asegurar columnas
    for c in cols:
        if c not in lb.columns:
            lb[c] = None

    lb = pd.concat([lb, pd.DataFrame([run_row])], ignore_index=True)

    # Orden recomendado: PR-AUC primero (mejor para desbalance), luego F1_pos
    sort_cols = []
    if "pr_auc" in lb.columns:
        sort_cols.append("pr_auc")
    sort_cols.append("f1_pos")

    # Convertir a numérico donde aplica
    for c in ["accuracy", "f1_macro", "precision_pos", "recall_pos", "f1_pos", "roc_auc", "pr_auc"]:
        if c in lb.columns:
            lb[c] = pd.to_numeric(lb[c], errors="coerce")

    lb = lb.sort_values(by=sort_cols, ascending=False, na_position="last").reset_index(drop=True)
    lb.to_csv(leaderboard_path, index=False)
    return lb


def main():
    args = parse_args()
    cfg = load_config(args.config)

    features_path = cfg["dataset"]["features_path"]

    modeling = cfg.get("modeling", {})
    target = args.target or modeling.get("target")
    if not target:
        raise ValueError("No target found. Set modeling.target in configs/model.yaml or pass --target")

    test_size = args.test_size if args.test_size is not None else float(modeling.get("test_size", 0.2))
    random_state = args.random_state if args.random_state is not None else int(modeling.get("random_state", 42))
    id_cols = modeling.get("id_columns", []) or []
    drop_cols_cfg = modeling.get("drop_columns", []) or []

    # overrides
    extra_drop = [c.strip() for c in args.drop.split(",") if c.strip()]
    keep_only = [c.strip() for c in args.keep_only.split(",") if c.strip()]

    # Paths output
    out = cfg.get("output", {})
    model_dir = out.get("model_dir", "models/artifacts")
    experiments_dir = out.get("experiments_dir", "experiments")
    ensure_dir(model_dir)
    ensure_dir(experiments_dir)

    runs_path = os.path.join(experiments_dir, "runs.jsonl")
    leaderboard_path = os.path.join(experiments_dir, "leaderboard.csv")

    # Load data
    df = pd.read_parquet(features_path)
    if target not in df.columns:
        raise ValueError(f"Target '{target}' not found in dataset columns.")

    # Build drop list
    drop_cols = list(dict.fromkeys(drop_cols_cfg + extra_drop))  # unique preserve order

    # If keep_only is provided: restrict features to only those columns (+ target)
    if keep_only:
        # Always keep target and possible id columns to drop later
        allowed = set(keep_only + [target] + id_cols)
        df = df[[c for c in df.columns if c in allowed]].copy()

    # Train/test
    y = df[target].copy()

    # Check at least 2 classes
    if y.nunique(dropna=False) < 2:
        raise ValueError(f"Target '{target}' has <2 classes. Value counts:\n{y.value_counts(dropna=False)}")

    # Prepare columns
    X_df, num_cols, cat_cols = infer_columns(df, target=target, id_cols=id_cols, drop_cols=drop_cols)

    X_train, X_test, y_train, y_test = train_test_split(
        X_df, y, test_size=test_size, random_state=random_state,
        stratify=y if y.nunique() <= 50 else None
    )

    preprocessor = build_preprocessor(num_cols, cat_cols)

    class_weight = None if args.class_weight == "none" else "balanced"
    estimator = LogisticRegression(
        max_iter=800,
        class_weight=class_weight,
    )

    pipe = Pipeline(steps=[
        ("prep", preprocessor),
        ("model", estimator),
    ])

    pipe.fit(X_train, y_train)

    # Predict
    y_pred = pipe.predict(X_test)

    # Probabilities for pos_label if binary
    y_proba = None
    labels = sorted(pd.Series(y_train).astype(str).unique())
    if len(labels) == 2 and hasattr(pipe.named_steps["model"], "predict_proba"):
        proba = pipe.predict_proba(X_test)
        # map column index to label
        model_classes = [str(c) for c in pipe.named_steps["model"].classes_]
        pos = str(args.pos_label)
        if pos in model_classes:
            pos_idx = model_classes.index(pos)
            y_proba = proba[:, pos_idx]

    metrics = compute_binary_metrics(y_test, y_pred, y_proba, pos_label=args.pos_label)

    # Save model artifact
    run_id = f"exp_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
    model_path = os.path.join(model_dir, f"{run_id}.joblib")
    joblib.dump(pipe, model_path)

    # Run record
    record = {
        "run_id": run_id,
        "created_at": datetime.now().isoformat(),
        "exp_name": args.name,
        "target": target,
        "rows": int(df.shape[0]),
        "n_features_raw": int(X_df.shape[1]),
        "class_weight": args.class_weight,
        "pos_label": args.pos_label,
        "drop_cols": drop_cols,
        "keep_only": keep_only,
        "metrics": metrics,
        "model_path": model_path.replace("\\", "/"),
        "config_path": args.config,
    }

    with open(runs_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

    # Update leaderboard
    row = {
        "run_id": run_id,
        "created_at": record["created_at"],
        "exp_name": record["exp_name"],
        "target": target,
        "rows": record["rows"],
        "n_features_raw": record["n_features_raw"],
        "class_weight": record["class_weight"],
        "pos_label": record["pos_label"],
        "accuracy": metrics.get("accuracy"),
        "f1_macro": metrics.get("f1_macro"),
        "precision_pos": metrics.get("precision_pos"),
        "recall_pos": metrics.get("recall_pos"),
        "f1_pos": metrics.get("f1_pos"),
        "roc_auc": metrics.get("roc_auc"),
        "pr_auc": metrics.get("pr_auc"),
        "drop_cols": "|".join(drop_cols),
        "keep_only": "|".join(keep_only),
        "model_path": record["model_path"],
    }
    lb = update_leaderboard(leaderboard_path, row)

    print("\n Experimento terminado")
    print("Run ID:", run_id)
    print("Modelo:", model_path)
    print("Runs log:", runs_path)
    print("Leaderboard:", leaderboard_path)
    print("\nTop 5 leaderboard (según PR-AUC / F1_pos):")
    print(lb.head(5)[["run_id", "exp_name", "pr_auc", "f1_pos", "precision_pos", "recall_pos", "n_features_raw"]])


if __name__ == "__main__":
    main()
