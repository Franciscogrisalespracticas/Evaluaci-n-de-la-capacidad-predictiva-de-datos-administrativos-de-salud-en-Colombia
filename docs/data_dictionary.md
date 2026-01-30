# Data Dictionary — Salud Colombia (Dataset agregado de atenciones)

## 1) Propósito
Este diccionario describe el dataset **agregado** de atenciones en salud en Colombia, consolidado por:
**Departamento, Municipio, Año, Tipo de Atención y Diagnóstico**, con el conteo de **NumeroAtenciones**.

Este documento se usa para:
- Entender el significado de cada campo.
- Definir reglas de calidad.
- Guiar el ETL (tipos, transformaciones y derivados).

---

## 2) Estructura del dataset
Unidad de análisis (granularidad):
> Una fila representa el número total de atenciones (`NumeroAtenciones`) para una combinación única de:
`Departamento + Municipio + Año + TipoAtencion + Diagnostico`.

---

## 3) Diccionario de campos

| Campo | Tipo | Obligatorio | Descripción | Ejemplo | Observaciones |
|------|------|-------------|-------------|---------|--------------|
| `Departamento` | string | Sí | Código y nombre del departamento | `05 - Antioquia` | Formato esperado `DD - Nombre` |
| `Municipio` | string | Sí | Código y nombre del municipio | `05088 - Bello` | Formato esperado `DDDDD - Nombre` |
| `Año` | int | Sí | Año del registro | `2021` | Rango razonable: 1900–2100 |
| `TipoAtencion` | string | Sí | Categoría del servicio | `CONSULTAS` | Catálogo esperado: CONSULTAS, URGENCIAS, HOSPITALIZACIONES, PROCEDIMIENTOS DE SALUD |
| `Diagnostico` | string | Sí | Diagnóstico en formato código + descripción | `I500 - INSUFICIENCIA CARDIACA CONGESTIVA` | Se recomienda derivar `cie10` y `dx_desc` |
| `NumeroAtenciones` | int | Sí | Conteo de atenciones | `12` | Debe ser >= 0 |

---

## 4) Campos derivados recomendados (ETL)
Durante el ETL, se pueden crear variables útiles:

- `codigo_departamento` (ej: `05`)
- `nombre_departamento` (ej: `Antioquia`)
- `codigo_municipio` (ej: `05088`)
- `nombre_municipio` (ej: `Bello`)
- `cie10` (ej: `I500`)
- `dx_desc` (ej: `INSUFICIENCIA CARDIACA CONGESTIVA`)

---

## 5) Nota sobre encoding (tildes y ñ)
Si aparecen textos como `BoyacÃ¡` o `PeÃ±ol`, el archivo probablemente está en **latin-1** o **cp1252**.
En ingesta/ETL se recomienda leer con:
- `encoding="latin-1"` (primero)
- `encoding="cp1252"` (alternativa)
