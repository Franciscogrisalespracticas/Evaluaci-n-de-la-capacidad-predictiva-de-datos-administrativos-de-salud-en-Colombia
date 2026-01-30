from pathlib import Path
import pandas as pd

DATA = Path("features/features.parquet")
OUT = Path("data/processed/model")
OUT.mkdir(parents=True, exist_ok=True)

df = pd.read_parquet(DATA)

#  Selección mínima (ajústala si quieres)
keep = [
    "entity_id",
    "atenciones",
    "log_atenciones",
    "adulto_mayor",
    "riesgo_score",
    "nivel_riesgo",
    "alerta_preventiva",
    "diagnostico_categoria"
]

missing = [c for c in keep if c not in df.columns]
if missing:
    raise ValueError(f"Faltan columnas en features para export: {missing}")

df_model = df[keep].copy()

# Opcional: one-hot de nivel_riesgo (solo si lo vas a modelar)
df_model = pd.get_dummies(df_model, columns=["nivel_riesgo"], dummy_na=False)

out_path = OUT / "features_model_v1.parquet"
df_model.to_parquet(out_path, index=False)

print(" Dataset para modelado exportado:", out_path)
print("Shape:", df_model.shape)
