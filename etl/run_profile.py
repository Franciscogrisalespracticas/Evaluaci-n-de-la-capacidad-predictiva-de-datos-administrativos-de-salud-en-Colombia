# etl/run_profile.py
import os
from .profile import profile_silver
from .utils_logging import write_json, ensure_dir

def main():
    silver_dir = "data/processed/silver"
    reports_dir = "reports"
    ensure_dir(reports_dir)

    print("Iniciando DATA PROFILING sobre SILVER...")

    profile = profile_silver(silver_dir)

    out = os.path.join(reports_dir, "data_profiling.json")
    write_json(out, profile)

    print(f"Profiling generado correctamente en: {out}")
    print(f"Columnas encontradas: {len(profile['columns'])}")

    for c in profile["columns"]:
        print(
            f"- {c['name']} | dtype={c['dtype']} | "
            f"nulos={c['null_ratio']:.2%} | ejemplos={c['sample_values'][:2]}"
        )

if __name__ == "__main__":
    main()
