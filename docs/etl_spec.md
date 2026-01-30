# ETL Specification — Salud Colombia (Dataset agregado)

## 1) Objetivo
Transformar el archivo crudo `data/raw/Rips.csv` (≈4.5GB) en un dataset limpio, estandarizado y listo para análisis,
manteniendo trazabilidad y generando evidencias del proceso.

---

## 2) Entradas y salidas

### Entradas
- `data/raw/Rips.csv`
- Contrato: `contracts/rips_schema.yaml`
- Reglas de calidad: `quality/quality_rules.yaml`

### Salidas
- Dataset limpio: `data/processed/clean.parquet`
- Log técnico del ETL: `reports/etl_log.json`
- Reporte de calidad: `reports/quality_summary.json` (opcional recomendado)

---

## 3) Reglas de transformación (sin ambigüedad)

### 3.1 Estandarización de texto
- Trim (quitar espacios al inicio/fin) en campos string.
- `TipoAtencion` → mayúsculas.
- Normalización de encoding (leer con latin-1 o cp1252 si aplica).

### 3.2 Tipos de datos
- `Año` → int (si falla: se marca como inválido).
- `NumeroAtenciones` → int (si falla: se marca como inválido).

### 3.3 Derivados (recomendados)
- `Departamento` se divide en:
  - `codigo_departamento`
  - `nombre_departamento`
- `Municipio` se divide en:
  - `codigo_municipio`
  - `nombre_municipio`
- `Diagnostico` se divide en:
  - `cie10`
  - `dx_desc`

---

## 4) Validaciones de calidad
Basadas en `quality/quality_rules.yaml`:

Críticas:
- No nulos en campos core.
- `Año` en rango razonable.
- `NumeroAtenciones` >= 0.

Warnings:
- Formato `DD - Nombre` en Departamento.
- Formato `DDDDD - Nombre` en Municipio.
- Formato `CODIGO - DESCRIPCIÓN` en Diagnostico.
- TipoAtencion dentro del catálogo esperado.

---

## 5) Rendimiento (archivo grande)
Dado que el CSV es muy grande, el ETL debe ejecutar lectura por **chunks** (bloques).
Esto evita consumo excesivo de RAM y permite procesar y escribir Parquet progresivamente.

---

## 6) Criterio de “listo para análisis”
Un dataset final `clean.parquet` se considera listo si:
- 100% cumple reglas críticas.
- Los warnings están documentados en reportes.
- Se generó `etl_log.json` con:
  - filas entrada/salida
  - duplicados removidos
  - inválidos descartados
  - encoding aplicado
