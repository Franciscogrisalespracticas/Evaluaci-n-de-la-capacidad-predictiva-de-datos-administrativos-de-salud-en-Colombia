# Evaluación de la capacidad predictiva de datos administrativos de salud en Colombia

## Resumen ejecutivo

Este proyecto evalúa la capacidad de los datos administrativos de salud para soportar modelos predictivos de riesgo clínico a nivel individual. Se diseñó e implementó un pipeline completo de ingeniería de datos, abarcando ingesta, limpieza, validación, transformación y generación de variables analíticas, siguiendo una arquitectura ETL por capas (raw, bronze, silver, gold y features).

Posteriormente, se exploraron enfoques de modelado supervisado mediante clasificación y regresión, utilizando modelos baseline y métricas apropiadas para datos desbalanceados y variables continuas. Los resultados evidencian que, con las variables disponibles, no existe señal predictiva suficiente para modelar de forma confiable el riesgo individual. En consecuencia, se concluye que este tipo de datos es más adecuado para análisis descriptivo, evaluación de factibilidad y soporte a decisiones estratégicas, que para predicción clínica directa.

El proyecto resalta la importancia de una formulación correcta del problema, la evaluación honesta de modelos y la toma de decisiones basadas en evidencia, evitando conclusiones engañosas derivadas de métricas inapropiadas.

---

## Contexto y objetivo

En el sector salud es común disponer de grandes volúmenes de datos administrativos derivados de registros de atención, diagnósticos y características demográficas. Sin embargo, la disponibilidad de datos no garantiza que estos sean adecuados para construir modelos de machine learning predictivos, especialmente cuando el fenómeno a modelar es clínicamente complejo.

El objetivo principal de este proyecto es evaluar, de manera rigurosa y reproducible, si un conjunto de datos administrativos de salud permite desarrollar modelos predictivos de riesgo individual, o si sus limitaciones estructurales impiden dicho enfoque. Más que forzar un modelo, el propósito es determinar la viabilidad real del problema desde una perspectiva técnica y metodológica.

---

## Arquitectura y estructura del proyecto

El proyecto está estructurado siguiendo buenas prácticas de ingeniería de datos y análisis reproducible. Se implementó un pipeline ETL por capas que permite trazabilidad, control de calidad y separación clara de responsabilidades entre etapas del proceso. La estructura general incluye módulos de ingesta, transformación, validación, análisis exploratorio, generación de features, entrenamiento de modelos, evaluación y reporte de resultados.

Cada etapa del pipeline es reproducible, configurable mediante archivos YAML y acompañada de validaciones que permiten identificar inconsistencias desde fases tempranas. Esta arquitectura facilita el diagnóstico de problemas, la iteración controlada y la documentación clara de decisiones técnicas.

---

## Preparación y calidad de los datos

Durante el proceso ETL se aplicaron múltiples controles de calidad y validación, incluyendo la verificación de esquemas mediante contratos de datos, revisión de valores faltantes y atípicos, normalización de tipos de datos y generación de reportes automáticos de calidad. Estas validaciones permitieron asegurar que los resultados posteriores no estuvieran influenciados por errores básicos de ingesta o procesamiento.

La separación entre datos crudos y transformados permitió auditar cada decisión aplicada sobre el dataset, garantizando transparencia y reproducibilidad en todo el flujo de trabajo.

---

## Enfoque de modelado

Se evaluaron dos enfoques principales de modelado supervisado:

En primer lugar, se abordó el problema como una tarea de clasificación, intentando predecir niveles de riesgo categóricos. Dado el fuerte desbalance de clases y la naturaleza difusa de las categorías intermedias, se emplearon métricas como ROC-AUC y PR-AUC para evitar interpretaciones engañosas basadas en accuracy.

Posteriormente, el problema fue reformulado como una tarea de regresión continua utilizando un score de riesgo numérico. Se entrenaron modelos baseline de regresión y se evaluaron mediante métricas como MAE, RMSE y R², con el objetivo de determinar si existía una relación cuantificable entre las variables disponibles y el score de riesgo.

En ambos casos, se aplicaron estrategias de partición realistas de los datos (split por entidad) para evitar fuga de información y asegurar una evaluación honesta del desempeño.

---

## Resultados obtenidos

Los modelos entrenados no lograron superar baselines simples ni el desempeño esperado por azar. En particular, los modelos de clasificación obtuvieron métricas cercanas a ROC-AUC ≈ 0.5, mientras que los modelos de regresión presentaron valores de R² cercanos a cero o negativos. El error medio absoluto resultó comparable a la desviación estándar del target, lo que indica ausencia de capacidad predictiva útil.

Estos resultados demuestran que, con las variables administrativas disponibles, no existe señal suficiente para modelar el riesgo individual de manera confiable.

---

## Conclusiones técnicas

A partir de los experimentos realizados, se concluye que los datos administrativos analizados no son adecuados para el desarrollo de modelos predictivos de riesgo clínico a nivel individual. La ausencia de señal predictiva sugiere que el riesgo es un fenómeno complejo que no puede ser inferido únicamente a partir de variables demográficas y administrativas.

Este resultado no representa un fallo del proceso, sino una conclusión válida basada en evaluaciones rigurosas y métricas apropiadas. El proyecto demuestra la importancia de evaluar la factibilidad de un problema de machine learning antes de su despliegue y resalta que determinar la inviabilidad de un modelo también constituye un resultado profesional relevante.

---

## Aprendizajes clave

Este proyecto permitió consolidar aprendizajes fundamentales en ciencia de datos aplicada, entre ellos: no todo dataset es adecuado para machine learning predictivo; la formulación correcta del problema es más importante que el modelo utilizado; el uso de métricas inadecuadas puede ocultar la ausencia de señal; la ingeniería de datos y la validación son pasos críticos previos al modelado; y concluir que un modelo no es viable es una decisión técnica válida y profesional.

---

## Próximos pasos

Para mejorar la capacidad predictiva en un escenario futuro, sería necesario incorporar variables clínicas más detalladas, información longitudinal y series temporales, datos de laboratorio y procedimientos, así como enfoques causales o modelos basados en secuencias. Estas extensiones están fuera del alcance de los datos actuales, pero representan direcciones claras para trabajos posteriores.

---

## Ejecución del proyecto

El proyecto puede ejecutarse de forma reproducible siguiendo estos pasos generales: configuración del entorno, ejecución del pipeline ETL por capas, generación de variables analíticas y ejecución de los scripts de entrenamiento y evaluación. La configuración de rutas y parámetros se gestiona mediante archivos YAML para facilitar la replicabilidad.
