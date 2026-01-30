# models/train_baseline.py
import os
import json
import uuid
import joblib
import yaml
import pandas as pd

from datetime import datetime
from sklearn.model_selection import train_test_split, GroupShuffleSplit
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, r2_score, mean_squared_error
from sklearn.linear_model import Ridge

from pandas.api.types import is_numeric_dtype, is_datetime64_any_dtype


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def infer_columns(df: pd.DataFrame, target: str, id_cols: list, drop_cols: list):
    # Quita target + ids + drop_cols de las features
    use_df = df.drop(columns=[c for c in [target, *id_cols, *drop_cols] if c in df.columns]).copy()

    num_cols, cat_cols, dt_cols = [], [], []

    for c in use_df.columns:
        s = use_df[c]
        if is_datetime64_any_dtype(s):
            dt_cols.append(c)
        elif is_numeric_dtype(s):
            num_cols.append(c)
        else:
            cat_cols.append(c)

    # No usar fechas crudas en baseline
    for c in dt_cols:
        if c in use_df.columns:
            use_df = use_df.drop(columns=[c])

    cat_cols = [c for c in cat_cols if c in use_df.columns]
    num_cols = [c for c in num_cols if c in use_df.columns]

    return use_df.columns.tolist(), num_cols, cat_cols


def build_preprocessor(num_cols, cat_cols):
    num_pipe = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median")),
    ])

    cat_pipe = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ])

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", num_pipe, num_cols),
            ("cat", cat_pipe, cat_cols),
        ],
        remainder="drop",
        sparse_threshold=0.3,
    )
    return preprocessor


def main():
    cfg = load_config("configs/model.yaml")
    features_path = cfg["dataset"]["features_path"]

    task = cfg["modeling"]["task"].strip().lower()
    target = cfg["modeling"]["target"]
    id_cols = cfg["modeling"].get("id_columns", []) or []
    drop_cols = cfg["modeling"].get("drop_columns", []) or []
    test_size = float(cfg["modeling"]["test_size"])
    random_state = int(cfg["modeling"]["random_state"])
    group_col = cfg["modeling"].get("group_column")

    model_dir = cfg["output"]["model_dir"]
    reports_dir = cfg["output"]["reports_dir"]
    experiments_dir = cfg["output"]["experiments_dir"]

    ensure_dir(model_dir)
    ensure_dir(reports_dir)
    ensure_dir(experiments_dir)

    df = pd.read_parquet(features_path)
    if target not in df.columns:
        raise ValueError(f"La columna target '{target}' no existe en el dataset. Revisa configs/model.yaml")

    # y y X
    y = df[target].copy()
    X_full_cols, num_cols, cat_cols = infer_columns(df, target, id_cols, drop_cols)
    X = df[X_full_cols].copy()

    # Split por grupos
    if group_col and group_col in df.columns:
        print(f" Usando split por grupos con: {group_col}")
        groups = df[group_col]
        gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
        train_idx, test_idx = next(gss.split(X, y, groups=groups))
        X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
        y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]
    else:
        print(" Usando split aleatorio estándar")
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=random_state
        )

    # Check rápido target
    print("\n=== CHECK TARGET (REGRESIÓN) ===")
    print("y.describe():\n", y.describe())
    print("Missing y:", int(y.isna().sum()))

    if y_train.dropna().shape[0] == 0:
        raise ValueError("y_train está vacío o todo NaN. Revisa la construcción del target riesgo_score.")

    preprocessor = build_preprocessor(num_cols, cat_cols)

    if task != "regression":
        raise ValueError("Este script está en modo regresión. En configs/model.yaml task debe ser 'regression'.")

    estimator = Ridge(alpha=1.0, random_state=random_state)

    pipe = Pipeline(steps=[
        ("prep", preprocessor),
        ("model", estimator),
    ])

    pipe.fit(X_train, y_train)

    pred = pipe.predict(X_test)

    mae = mean_absolute_error(y_test, pred)
    r2 = r2_score(y_test, pred)

    mse = mean_squared_error(y_test, pred)
    rmse = mse ** 0.5

    metrics = {
    "mae": float(mae),
    "rmse": float(rmse),
    "r2": float(r2),
}


    run_id = f"baseline_reg_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
    model_path = os.path.join(model_dir, f"{run_id}.joblib")
    joblib.dump(pipe, model_path)

    metadata = {
        "run_id": run_id,
        "created_at": datetime.now().isoformat(),
        "task": task,
        "target": target,
        "rows": int(df.shape[0]),
        "features_used": X_full_cols,
        "num_cols": num_cols,
        "cat_cols": cat_cols,
        "metrics_smoke_test": metrics,
        "config": cfg,
        "model_artifact": model_path.replace("\\", "/"),
    }

    meta_path = os.path.join(model_dir, f"{run_id}.metadata.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    exp_path = os.path.join(experiments_dir, "runs.jsonl")
    with open(exp_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(metadata, ensure_ascii=False) + "\n")

    print("\n Entrenamiento baseline (regresión) finalizado")
    print(f"Run ID: {run_id}")
    print("Métricas (smoke test):", metrics)
    print("Modelo guardado en:", model_path)
    print("Metadata guardada en:", meta_path)
    print("Log de runs:", exp_path)


if __name__ == "__main__":
    main()
