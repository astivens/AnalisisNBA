# Diseño de nueva arquitectura y mejoras del modelo de predicción

Este documento explica la reestructuración propuesta de AnalisisNBA y el nuevo pipeline de predicción para que cualquier contribuidor pueda entender, modificar y extender el sistema. Se basa en buenas prácticas de ciclo de vida de machine learning y en literatura de modelos para predicción de partidos deportivos. [web:3][web:38][web:40][web:41][web:45]

---

## 1. Contexto y objetivos

### 1.1. Estado actual (resumen)

- Frontend y backend integrados en una aplicación Streamlit (`app.py`).
- Lógica de negocio organizada en los módulos:
  - `analysis/four_factors.py`: cálculo de 4 Factores (PETC, TP, PRO, TTL). [web:1][web:5][web:9]
  - `analysis/elo.py`: sistema Elo mejorado (toda la temporada, K por margen, ventaja de casa específica por equipo). [web:2][web:6][web:10][web:14]
  - Otros módulos de análisis y visualización.
- Sistema de persistencia en `data/` usando SQLite y JSON:
  - Ratings Elo por temporada.
  - Resultados de partidos.
  - Estadísticas de equipos.
- Predicción actual:
  - Combina 4 Factores y Elo con una regla fija (aprox. 60 % 4 Factores, 40 % Elo) para producir una probabilidad de victoria por equipo. [web:1][web:2]

### 1.2. Problemas detectados

- Los pesos 60/40 están fijados a mano y no se han aprendido a partir de datos. [web:1]
- No existe un modelo estadístico entrenado de forma explícita ni un dataset histórico estructurado. [web:3][web:40]
- No hay separación clara entre:
  - Capa de analítica descriptiva (gráficos, tablas).
  - Capa de modelo predictivo (ML).
- Evaluación parcial del rendimiento (accuracy diario), pero sin métricas específicas de calidad de probabilidad (log-loss, Brier score) ni calibración sistemática. [web:3][web:12][web:41]

### 1.3. Objetivos de la reestructuración

1. Introducir un pipeline de machine learning completo para la predicción de partidos:
   - Dataset histórico reproducible.
   - Entrenamiento versionado (regresión logística y modelos de boosting).
   - Calibración de probabilidades.
   - Evaluación robusta con validación temporal. [web:3][web:38][web:41]
2. Mantener la UX actual de la app (tablas, gráficos, explicaciones), pero cambiar la “fuente de verdad” de la probabilidad por la salida del modelo entrenado.
3. Documentar la arquitectura para que otros contribuidores puedan:
   - Añadir nuevas features al modelo.
   - Entrenar nuevas versiones.
   - Depurar y monitorizar el rendimiento en producción. [web:41][web:43]

---

## 2. Nueva arquitectura de carpetas y módulos

### 2.1. Estructura propuesta

```text
AnalisisNBA/
├── app.py                  # App Streamlit (UI y orquestación ligera)
├── config.py               # Configuración general
├── analysis/               # Análisis descriptivo y lógica estadística clásica
│   ├── four_factors.py
│   ├── elo.py
│   ├── visualizations.py
│   └── model_current.py    # Modelo 4F+Elo actual (baseline)
├── ml/                     # NUEVO: pipeline de ML para predicción
│   ├── dataset_builder.py  # Construcción de dataset histórico
│   ├── model_training.py   # Entrenamiento y calibración
│   ├── model_inference.py  # Inferencia en tiempo real
│   └── model_evaluation.py # Evaluación y reporting
├── utils/
│   ├── nba_api.py
│   ├── game_results.py
│   ├── data_processing.py
│   ├── database.py
│   └── data_updater.py
└── data/
    ├── elo_ratings_*.json
    ├── partidos/
    ├── estadisticas/
    ├── dataset_partidos.parquet   # NUEVO: dataset para ML
    └── model_produccion.joblib    # NUEVO: modelo entrenado
```

### 2.2. Principios de diseño

- **Separación de responsabilidades**: `analysis/` se centra en métricas y visualización; `ml/` gestiona exclusivamente el ciclo de vida del modelo predictivo. [web:38][web:41][web:43]
- **Reutilización**: el pipeline ML reutiliza la lógica ya existente de cálculo de Elo, 4 Factores y stats, evitando duplicar código. [web:1][web:2][web:17]
- **Reproducibilidad**: cualquier persona puede regenerar el dataset y reentrenar el modelo con uno o dos comandos, siempre a partir de fuentes de datos versionadas en `data/`. [web:41][web:43]

---

## 3. Fuentes de datos y construcción del dataset

### 3.1. Dataset interno (recomendado)

El dataset principal se genera a partir de los datos que ya usa y persiste la propia aplicación:

- La app obtiene estadísticas de la NBA a través de la librería `nba_api`, un cliente Python para `stats.nba.com`. [web:50][web:61][web:62]
- El sistema de actualización actual guarda en SQLite y JSON:
  - Resultados de partidos por temporada.
  - Estadísticas de equipos por partido.
  - Ratings Elo por equipo y fecha. [web:17]

A partir de estas fuentes internas, `ml/dataset_builder.py` construirá un dataset histórico donde cada fila es un partido terminado con:

- Variable objetivo: `win_local` (1 si gana el local, 0 si pierde).
- Features calculadas **antes** del tip-off:
  - Elo_pre local y visitante, y `elo_diff`. [web:2][web:14]
  - 4 Factores ofensivos y defensivos rolling (ventana de N partidos) y sus diferencias local − visitante. [web:1][web:5][web:9]
  - Offensive/Defensive Rating, Net Rating y Pace rolling, más diferencias. [web:3][web:40]
  - Días de descanso, indicadores de back‑to‑back y otras variables de calendario. [web:4][web:8]

El script guarda el resultado en `data/dataset_partidos.parquet` (o CSV), que es el dataset que se utilizará para entrenar los modelos.

### 3.2. Datasets externos (opcionales)

Para prototipos rápidos o validación comparativa se pueden usar datasets públicos:

- Kaggle: bases completas de partidos y boxscores, por ejemplo “NBA data from 1996‑2021” y “NBA Database”. [web:60][web:63]
- BigDataBall: colecciones de datos de partidos y cuotas de apuestas en formato Excel/CSV. [web:51]

Estos datasets permiten probar modelos de forma independiente al pipeline interno, aunque a largo plazo la referencia debe ser el dataset interno para garantizar consistencia con las métricas que muestra la app.

---

## 4. Pipeline de datos (detalle)

### 4.1. Script `ml/dataset_builder.py`

Responsabilidad: generar un dataset tabular donde cada fila represente un partido ya disputado, con todas las features calculadas con información disponible **antes** del partido. [web:3][web:40][web:41]

Pasos:

1. Cargar resultados de partidos por temporada desde SQLite/JSON usando `utils/game_results.py` y `utils/database.py`. [web:17]
2. Para cada partido:
   - Identificar `game_id`, `season`, fecha, equipo local, equipo visitante, resultado final.
   - Obtener `elo_local_pre` y `elo_visitante_pre` desde los JSON/SQLite de Elo. [web:2][web:14]
   - Obtener histórico de partidos anteriores de cada equipo desde la base de datos.
   - Calcular medias móviles de los últimos N partidos para:
     - 4 Factores ofensivos y defensivos. [web:1][web:5][web:9]
     - Offensive Rating, Defensive Rating, Net Rating, Pace. [web:3][web:40]
   - Calcular contexto de calendario:
     - Días de descanso por equipo.
     - Flags de back‑to‑back, etc. [web:4][web:8]
3. Construir las diferencias local − visitante para todas las métricas relevantes.
4. Definir `win_local` como 1 si el local ganó, 0 en caso contrario.
5. Guardar el dataset en `data/dataset_partidos.parquet` e incluir metadatos (temporadas, ventana usada, fecha de generación).

Condiciones para contribuidores:

- Nunca usar estadísticas posteriores al partido que se está etiquetando (evitar fugas de información). [web:3][web:40][web:41]
- Documentar cualquier nueva columna en `ML_FEATURES.md`.

---

## 5. Pipeline de modelado ML

### 5.1. División temporal de datos

Se usa validación basada en tiempo:

- Train: temporadas antiguas (p.ej. 2015–2021).
- Validation: temporada 2022.
- Test: temporada 2023/2024. [web:3][web:40][web:41]

### 5.2. Modelo baseline: regresión logística

- Entrada: vector de features de diferencias local − visitante. [web:3][web:40]
- Salida: probabilidad de victoria del equipo local.
- Implementado en `ml/model_training.py` con:
  - Entrenamiento en train.
  - Selección de hiperparámetros mínima (regularización).
  - Evaluación en validation y test con accuracy, log-loss y Brier score. [web:3][web:12][web:41]

El modelo se serializa como `data/model_logistica_raw.joblib`.

### 5.3. Modelos avanzados (boosting / ensembles)

- Opciones: `HistGradientBoostingClassifier`, XGBoost, LightGBM. [web:37][web:40][web:45][web:48]
- Mismo split temporal que la logística.
- Tuning ligero de hiperparámetros.
- Evaluación con las mismas métricas.

### 5.4. Calibración de probabilidades

- Uso de `CalibratedClassifierCV` (sigmoid o isotonic) sobre el conjunto de validation. [web:3][web:7][web:41]
- El modelo final de producción es el modelo base + calibrador, guardado como `data/model_produccion.joblib` junto con un JSON de metadatos.

### 5.5. Evaluación comparativa

`ml/model_evaluation.py` ofrece funciones para comparar:

- Modelo actual 60/40 (`analysis/model_current.py`).
- Logística sin calibrar.
- Logística calibrada.
- Modelo avanzado calibrado.

Las decisiones de promoción a producción se basan principalmente en log-loss y Brier score, manteniendo un accuracy competitivo. [web:3][web:40]

---

## 6. Inferencia y conexión con la app

### 6.1. `ml/model_inference.py`

Funciones:

- `cargar_modelo` para leer `model_produccion.joblib`.
- `construir_features_partido` para generar las mismas features que en el dataset, usando `four_factors.py`, `elo.py` y utilidades de `utils/`. [web:17][web:40]
- `predecir_partido` que devuelve la probabilidad calibrada de victoria del local.

### 6.2. Cambios en `app.py`

- Sustituir la lógica 60/40 por una llamada a `predecir_partido`.
- Mantener los gráficos y tablas existentes (4 Factores, Elo, eficiencia, ritmo, creación) como explicación del porqué de la predicción.
- Actualizar los textos explicativos para reflejar que la probabilidad viene de un modelo entrenado y calibrado.

---

## 7. Monitorización y ciclo de vida del modelo

### 7.1. Logging de predicciones

- Guardar en SQLite/JSON cada predicción generada:
  - Fecha, temporada, equipos.
  - Probabilidades estimadas.
  - Resultado real cuando esté disponible.

### 7.2. Métricas en la UI

- Extender la vista de “Evolución temporal” para mostrar:
  - Accuracy.
  - Log-loss medio.
  - Brier score.
  - Número de partidos evaluados. [web:3][web:12][web:41]

### 7.3. Reentrenamiento periódico

- Reentrenar al inicio de cada temporada con todos los datos históricos hasta la anterior. [web:3][web:40][web:45]
- CLI sugerido:

```bash
python -m ml.model_training --config configs/ml_config.yaml
```

que ejecute dataset_builder → entrenamiento → evaluación → actualización de `model_produccion.joblib` y `MODEL_CHANGELOG.md`.

---

## 8. Guía rápida para contribuidores

1. **Añadir feature nueva**  
   - Implementar en `dataset_builder.py`.  
   - Añadir al listado de features en `model_training.py`.  
   - Regenerar dataset y reentrenar.  
   - Reflejar el cálculo en `model_inference.py`.  

2. **Entrenar un modelo nuevo**  
   - Actualizar datos en `data/`.  
   - Ejecutar script de entrenamiento.  
   - Revisar reporte y, si mejora métricas, promover a producción.

3. **Depuración**  
   - Verificar integridad del dataset.  
   - Comprobar que las features en inferencia coinciden con las del dataset.  
   - Revisar que el modelo correcto se carga en producción.

---

## 9. Resumen

La clave del nuevo diseño es que AnalisisNBA genera su propio dataset histórico a partir de sus fuentes internas (nba_api + persistencia), entrena modelos ML sobre ese dataset y usa esos modelos para producir probabilidades calibradas, manteniendo toda la capa de análisis y visualización que ya existe. [web:3][web:38][web:40][web:41][web:45][web:61]
