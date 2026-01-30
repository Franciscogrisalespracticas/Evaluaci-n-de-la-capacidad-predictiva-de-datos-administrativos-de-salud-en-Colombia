# Feature Layer – Feature Definitions
Proyecto: Salud Colombia  
Paso: Step 3 – Feature Layer (Analytics Engineering)

---

## 1. Contexto

Después de completar el proceso ETL hasta la capa Gold, se diseña una
capa de features analíticas con el objetivo de transformar los datos
limpios en un producto analítico listo para análisis avanzado,
generación de insights y preparación de futuros modelos predictivos.

Este feature layer no realiza tareas de limpieza ni validación ETL;
su propósito es exclusivamente analítico.

---

## 2. Objetivo Analítico

Diseñar una capa de features analíticas que permita identificar
patrones de riesgo y segmentar la población, facilitando análisis
exploratorios, toma de decisiones y futuros modelos predictivos
en el contexto de datos de salud.

---

## 3. Principios de Diseño

Las features fueron diseñadas siguiendo estos principios:

- Interpretabilidad: cada feature puede ser explicada a un usuario no técnico.
- Relevancia analítica: cada feature responde al objetivo analítico.
- Reutilización: las features pueden ser usadas en dashboards, análisis y ML.
- Simplicidad controlada: se evita la creación de variables innecesarias.

---

## 4. Fuentes de Datos

Todas las features se construyen exclusivamente a partir de la capa Gold,
la cual ya ha sido validada y certificada en el paso ETL.

---

## 5. Definición de Features

### 5.1 Features Demográficas

Estas features permiten segmentar la población y analizar patrones
por grupos poblacionales.

| Feature | Tipo | Origen | Descripción |
|-------|------|--------|------------|
| edad | Numérica | Gold | Edad del paciente |
| grupo_edad | Categórica | edad | Clasificación por rangos etarios |
| adulto_mayor | Binaria | edad | Indica si el paciente es adulto mayor |
| sexo | Categórica | Gold | Sexo del paciente |

---

### 5.2 Features Temporales y de Comportamiento

Capturan el comportamiento del paciente en el tiempo.

| Feature | Tipo | Origen | Descripción |
|-------|------|--------|------------|
| año_ingreso | Categórica | fecha_ingreso | Año del primer registro |
| visitas_totales | Numérica | registros | Total de visitas registradas |
| visitas_anuales | Numérica | fechas | Promedio de visitas por año |
| paciente_frecuente | Binaria | visitas_totales | Identifica uso frecuente del sistema |

---

### 5.3 Features Clínicas / Dominio Salud

Representan información clínica relevante para análisis de riesgo.

| Feature | Tipo | Origen | Descripción |
|-------|------|--------|------------|
| diagnostico_principal | Categórica | diagnóstico | Diagnóstico principal del paciente |
| diagnostico_categoria | Categórica | diagnóstico | Agrupación de diagnósticos |
| condicion_cronica | Binaria | diagnóstico | Indica condición de larga duración |
| numero_diagnosticos | Numérica | historial | Total de diagnósticos asociados |

---

### 5.4 Features Compuestas (Avanzadas)

Estas features combinan múltiples variables para capturar patrones complejos.
No existen directamente en la fuente de datos.

| Feature | Tipo | Origen | Descripción |
|-------|------|--------|------------|
| riesgo_score | Numérica | múltiples | Puntaje sintético de riesgo |
| nivel_riesgo | Categórica | riesgo_score | Clasificación del riesgo |
| alerta_preventiva | Binaria | riesgo_score + edad | Señal temprana de atención |
| perfil_paciente | Categórica | múltiples | Segmentación avanzada del paciente |

---

## 6. Uso Esperado del Feature Layer

El dataset resultante está diseñado para ser utilizado en:

- Análisis exploratorio de datos (EDA)
- Dashboards y reportes analíticos
- Generación de insights de salud poblacional
- Preparación de modelos predictivos y de machine learning

---

## 7. Alcance y Limitaciones

- Este feature layer no entrena modelos.
- No reemplaza análisis clínicos reales.
- Los scores y clasificaciones son aproximaciones analíticas.
- La interpretación final debe considerar contexto adicional.

---

## 8. Resultado Esperado

El resultado de este proceso es un dataset de features certificado,
interpretable y reutilizable, que transforma los datos Gold en un
producto analítico de alto valor.
