# Feature Catalog (v1)
- Dataset: `features_v1`
- Path: `features/features.parquet`
- Rows: 1,500,000
- Columns: 17

## Diccionario de variables

### `entity_id`
- dtype: `int64`
- null_rate: `0.0000`
- unique: `1500000`
- required: `True`
- nullable: `False`

### `diagnostico_principal`
- dtype: `string`
- null_rate: `0.0000`
- unique: `11085`
- required: `False`
- nullable: `True`
- max_null_rate: `0.3`

### `diagnostico_categoria`
- dtype: `str`
- null_rate: `0.0000`
- unique: `27`
- required: `False`
- nullable: `True`
- max_null_rate: `0.3`

### `anio`
- dtype: `Int64`
- null_rate: `0.0000`
- unique: `13`
- required: `False`
- nullable: `True`
- min: `1900`
- max: `2100`
- max_null_rate: `0.4`

### `atenciones`
- dtype: `int64`
- null_rate: `0.0000`
- unique: `6381`
- required: `True`
- nullable: `False`
- min: `1`

### `log_atenciones`
- dtype: `float64`
- null_rate: `0.0000`
- unique: `6381`
- required: `True`
- nullable: `False`
- min: `0`

### `edad`
- dtype: `object`
- null_rate: `1.0000`
- unique: `0`

### `grupo_edad`
- dtype: `str`
- null_rate: `0.0000`
- unique: `1`

### `adulto_mayor`
- dtype: `int64`
- null_rate: `0.0000`
- unique: `1`
- required: `True`
- nullable: `False`
- allowed: `[0, 1]`

### `sexo`
- dtype: `str`
- null_rate: `0.0000`
- unique: `1`

### `fecha_visita`
- dtype: `datetime64[ns]`
- null_rate: `1.0000`
- unique: `0`

### `mes_visita`
- dtype: `object`
- null_rate: `1.0000`
- unique: `0`

### `dx_letter`
- dtype: `str`
- null_rate: `0.0000`
- unique: `27`

### `riesgo_score`
- dtype: `int64`
- null_rate: `0.0000`
- unique: `15`
- required: `True`
- nullable: `False`
- min: `0`
- max: `100`

### `nivel_riesgo`
- dtype: `str`
- null_rate: `0.0000`
- unique: `2`
- required: `True`
- nullable: `False`
- allowed: `['low', 'medium', 'high']`

### `alerta_preventiva`
- dtype: `int64`
- null_rate: `0.0000`
- unique: `1`
- required: `True`
- nullable: `False`
- allowed: `[0, 1]`

### `perfil_paciente`
- dtype: `str`
- null_rate: `0.0000`
- unique: `2`
- required: `False`
- nullable: `True`
- max_null_rate: `0.5`

