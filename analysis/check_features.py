import pandas as pd

path = "features/features.parquet"
df = pd.read_parquet(path)

print(" Archivo cargado:", path)
print("Columnas (primeras 50):", df.columns.tolist()[:50])
print("¿Existe entity_id?:", "entity_id" in df.columns)

if "entity_id" in df.columns:
    print("Ejemplos entity_id:", df["entity_id"].dropna().astype(str).head(5).tolist())
