# 📊 Diagrama Visual del Sistema

## 🔄 Flujo Principal Completo

```
┌─────────────────────────────────────────────────────────────┐
│                    USUARIO                                  │
│              (Abre navegador)                               │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│              STREAMLIT APP (app.py)                         │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  Sidebar: Selección de Temporada y Equipos           │  │
│  │  - Estado de Actualización                            │  │
│  │  - Botones de Actualización                          │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  Área Principal:                                     │  │
│  │  - Comparación de Equipos                            │  │
│  │  - Visualizaciones                                   │  │
│  │  - Predicción                                        │  │
│  └──────────────────────────────────────────────────────┘  │
└────────────────────┬────────────────────────────────────────┘
                     │
        ┌────────────┴────────────┐
        │                         │
        ▼                         ▼
┌──────────────┐         ┌──────────────────┐
│ OBTENER      │         │ PROCESAR         │
│ DATOS        │         │ Y CALCULAR       │
└──────┬───────┘         └────────┬─────────┘
       │                         │
       │                         │
       ▼                         ▼
┌──────────────────────────────────────────┐
│      SISTEMA DE PERSISTENCIA             │
│                                           │
│  ┌────────────┐      ┌──────────────┐    │
│  │  SQLite    │      │  JSON        │    │
│  │  (Principal)│     │  (Fallback)  │    │
│  └────────────┘      └──────────────┘    │
└──────────────────────────────────────────┘
```

## 📦 Componentes y sus Interacciones

```
┌──────────────────────────────────────────────────────────────┐
│                        app.py                                 │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  main()                                                 │ │
│  │    ├─ obtener_datos_nba()                              │ │
│  │    ├─ procesar_datos_nba()                              │ │
│  │    ├─ agregar_ratings_elo()                            │ │
│  │    ├─ render_comparison_tabs()                          │ │
│  │    └─ render_prediction_section()                       │ │
│  └────────────────────────────────────────────────────────┘ │
└────────────┬─────────────────────────────────────────────────┘
             │
    ┌────────┴────────┐
    │                 │
    ▼                 ▼
┌─────────┐    ┌──────────────┐
│ utils/  │    │  analysis/   │
│         │    │              │
│ - nba_  │    │ - four_      │
│   api   │    │   factors    │
│ - game_ │    │ - elo        │
│   results│   │ - visualiz. │
│ - data_ │    │              │
│   processing│              │
│ - database│                │
│ - data_ │                  │
│   updater│                 │
└─────────┘    └──────────────┘
```

## 💾 Sistema de Persistencia

```
┌─────────────────────────────────────────────────────────────┐
│                    APLICACIÓN                               │
│  (Necesita datos)                                           │
└────────────────────┬────────────────────────────────────────┘
                     │
        ┌────────────┴────────────┐
        │                         │
        ▼                         ▼
┌──────────────┐         ┌──────────────┐
│  INTENTAR    │         │  INTENTAR    │
│  CARGAR      │         │  CARGAR      │
│  DESDE       │         │  DESDE       │
│  SQLite      │         │  JSON        │
└──────┬───────┘         └──────┬───────┘
       │                        │
       │ (si existe)            │ (si falla SQLite)
       │                        │
       ▼                        ▼
┌──────────────────────────────────────────┐
│         USAR DATOS GUARDADOS              │
│         (RÁPIDO - 0.1-0.3 seg)            │
└──────────────────────────────────────────┘
       │
       │ (si no existe o desactualizado)
       ▼
┌──────────────────────────────────────────┐
│      OBTENER DE API                      │
│      (LENTO - 2-30 seg)                  │
│                                           │
│  1. Obtener datos                        │
│  2. Procesar                             │
│  3. Calcular (si es necesario)           │
│  4. Guardar en SQLite                    │
└──────────────────────────────────────────┘
```

## 🔄 Sistema de Actualización

```
┌─────────────────────────────────────────────────────────────┐
│              AL CARGAR LA APLICACIÓN                        │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│        DataUpdater.obtener_estado_actualizacion()           │
│                                                              │
│  Para cada tipo de dato:                                     │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  ¿Última actualización < CACHE_DURATION?             │  │
│  │  ├─ SÍ → ✅ Usar datos guardados                     │  │
│  │  └─ NO → ⚠️ Marcar para actualizar                  │  │
│  └──────────────────────────────────────────────────────┘  │
└────────────────────┬────────────────────────────────────────┘
                     │
        ┌────────────┴────────────┐
        │                         │
        ▼                         ▼
┌──────────────┐         ┌──────────────┐
│  DATOS       │         │  DATOS        │
│  ACTUALIZADOS│         │  DESACTUALIZADOS│
│              │         │               │
│  Usar BD     │         │  Actualizar:  │
│  (Rápido)    │         │  1. Obtener   │
│              │         │  2. Procesar  │
│              │         │  3. Guardar   │
└──────────────┘         └───────────────┘
```

## 🎯 Modelo de Predicción

```
┌─────────────────────────────────────────────────────────────┐
│              PREDICCIÓN DE RESULTADO                         │
└────────────────────┬────────────────────────────────────────┘
                     │
        ┌────────────┴────────────┐
        │                         │
        ▼                         ▼
┌──────────────┐         ┌──────────────┐
│  4 FACTORES  │         │  SISTEMA ELO  │
│              │         │              │
│  - PETC (40%)│         │  - Rating    │
│  - TP (25%)  │         │  - Histórico │
│  - PRO (20%) │         │  - Reciente  │
│  - TTL (15%) │         │              │
│              │         │              │
│  Score A     │         │  Elo A       │
│  Score B     │         │  Elo B       │
│              │         │              │
│  Prob_A =    │         │  Prob_A =    │
│  f(score)    │         │  f(elo_diff) │
└──────┬───────┘         └──────┬───────┘
       │                        │
       │  60%                   │  40%
       │                        │
       └────────┬───────────────┘
                │
                ▼
┌──────────────────────────────────────────┐
│   PROBABILIDAD COMBINADA                 │
│                                           │
│   Prob_Final =                           │
│     (Prob_4Factores × 0.6) +             │
│     (Prob_Elo × 0.4)                     │
│                                           │
│   Ejemplo:                               │
│   - 4 Factores: 65%                      │
│   - Elo: 55%                             │
│   - Final: (65% × 0.6) + (55% × 0.4)    │
│         = 39% + 22% = 61%                │
└──────────────────────────────────────────┘
```

## 🗄️ Estructura de Base de Datos

```
┌─────────────────────────────────────────────────────────────┐
│              nba_analytics.db (SQLite)                       │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  TABLA: equipos                                       │  │
│  │  - team_id, nombre, temporada                        │  │
│  │  - datos (JSON con estadísticas)                      │  │
│  │  - fecha_actualizacion                                │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  TABLA: partidos                                      │  │
│  │  - game_id, temporada, fecha                         │  │
│  │  - equipo_local, equipo_visitante                    │  │
│  │  - puntos_local, puntos_visitante                    │  │
│  │  - fecha_actualizacion                                │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  TABLA: ratings_elo                                   │  │
│  │  - equipo, temporada                                  │  │
│  │  - rating (REAL)                                     │  │
│  │  - fecha_actualizacion                                │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  TABLA: factores_cuatro                               │  │
│  │  - equipo, temporada                                  │  │
│  │  - petc, tp, pro, ttl (REAL)                         │  │
│  │  - score_ponderado                                    │  │
│  │  - fecha_calculo                                      │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## 🔄 Ciclo de Vida de los Datos

```
┌─────────────────────────────────────────────────────────────┐
│                    INICIO DE APLICACIÓN                     │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│  VERIFICAR ESTADO DE ACTUALIZACIÓN                          │
│  (DataUpdater)                                              │
└────────────────────┬────────────────────────────────────────┘
                     │
        ┌────────────┴────────────┐
        │                         │
        ▼                         ▼
┌──────────────┐         ┌──────────────┐
│  ACTUALIZADO │         │ DESACTUALIZADO│
│              │         │              │
│  Cargar BD   │         │  Obtener API │
│  (0.1 seg)   │         │  (2-30 seg)  │
└──────┬───────┘         └──────┬───────┘
       │                        │
       │                        ▼
       │              ┌──────────────────┐
       │              │  Procesar        │
       │              │  Calcular        │
       │              │  Guardar BD      │
       │              └──────┬───────────┘
       │                     │
       └──────────┬──────────┘
                  │
                  ▼
┌──────────────────────────────────────────┐
│         USAR DATOS                       │
│         (Para predicción y visualización)│
└──────────────────────────────────────────┘
```

## 🎮 Flujo de Usuario Típico

```
USUARIO
  │
  ├─ 1. Abre http://localhost:8502
  │     │
  │     └─ App carga (verifica actualización)
  │
  ├─ 2. Ve estado de actualización en sidebar
  │     │
  │     ├─ ✅ Equipos actualizados
  │     ├─ ⚠️ Partidos necesitan actualización
  │     └─ ✅ Elo actualizado
  │
  ├─ 3. Selecciona temporada (2023-24)
  │     │
  │     └─ Sistema carga datos (desde BD o API)
  │
  ├─ 4. Selecciona equipos
  │     │
  │     ├─ Equipo A: Boston Celtics
  │     └─ Equipo B: Denver Nuggets
  │
  ├─ 5. Ve comparación
  │     │
  │     ├─ Tabla de estadísticas
  │     ├─ Gráficos de 4 Factores
  │     └─ Comparación de Elo
  │
  └─ 6. Ve predicción
        │
        └─ "Boston Celtics: 61% probabilidad"
           (Combinación de 4 Factores + Elo)
```

## 🔧 Arquitectura de Despliegue

```
┌─────────────────────────────────────────────────────────────┐
│                    RAILWAY / SERVIDOR                       │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  CONTENEDOR DOCKER                                    │  │
│  │                                                       │  │
│  │  ┌───────────────────────────────────────────────┐  │  │
│  │  │  Streamlit App (Puerto 8501)                 │  │  │
│  │  │  - app.py                                     │  │  │
│  │  │  - Módulos de análisis                        │  │  │
│  │  │  - Utilidades                                 │  │  │
│  │  └───────────────────────────────────────────────┘  │  │
│  │                                                       │  │
│  │  ┌───────────────────────────────────────────────┐  │  │
│  │  │  SQLite Database                              │  │  │
│  │  │  /app/data/nba_analytics.db                  │  │  │
│  │  └───────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  VOLUMEN PERSISTENTE                                 │  │
│  │  ./data:/app/data                                    │  │
│  │  (Montado desde host)                                │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
         │
         │ (HTTP requests)
         ▼
┌─────────────────────────────────────────────────────────────┐
│                    API DE NBA                                │
│              stats.nba.com                                   │
└─────────────────────────────────────────────────────────────┘
```

## 📊 Flujo de Datos Detallado

```
┌─────────────┐
│  API NBA    │
└──────┬──────┘
       │ (obtener_datos_nba)
       ▼
┌─────────────┐
│ Estadísticas│
│ Base +      │
│ Avanzadas   │
└──────┬──────┘
       │
       ▼
┌─────────────┐      ┌─────────────┐
│ Procesar    │─────▶│ Guardar en  │
│ Datos       │      │ SQLite      │
│ (renombrar) │      │ (equipos)   │
└──────┬──────┘      └─────────────┘
       │
       ▼
┌─────────────┐
│ Calcular    │      ┌─────────────┐
│ 4 Factores  │─────▶│ Guardar en  │
│             │      │ SQLite      │
│             │      │ (factores)  │
└─────────────┘      └─────────────┘

┌─────────────┐
│  API NBA    │
└──────┬──────┘
       │ (obtener_resultados)
       ▼
┌─────────────┐      ┌─────────────┐
│ Resultados  │─────▶│ Guardar en  │
│ Partidos    │      │ SQLite      │
│             │      │ (partidos)  │
└──────┬──────┘      └─────────────┘
       │
       ▼
┌─────────────┐      ┌─────────────┐
│ Calcular    │─────▶│ Guardar en  │
│ Ratings Elo │      │ SQLite      │
│             │      │ (ratings)   │
└─────────────┘      └─────────────┘
```

## 🎯 Resumen Visual

```
┌─────────────────────────────────────────────────────────────┐
│                    SISTEMA COMPLETO                          │
│                                                              │
│  ENTRADA:                                                    │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                   │
│  │ API NBA  │  │ Usuario  │  │ BD      │                   │
│  │ (Datos)  │  │ (Acción) │  │ (Cache) │                   │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘                   │
│       │             │             │                         │
│       └──────┬──────┴─────────────┘                         │
│              │                                               │
│              ▼                                               │
│  ┌───────────────────────────────────────┐                 │
│  │      PROCESAMIENTO Y ANÁLISIS          │                 │
│  │  - 4 Factores                         │                 │
│  │  - Sistema Elo                        │                 │
│  │  - Predicción Combinada               │                 │
│  └───────────────┬───────────────────────┘                   │
│                  │                                           │
│                  ▼                                           │
│  ┌───────────────────────────────────────┐                 │
│  │         SALIDA                        │                 │
│  │  - Visualizaciones                    │                 │
│  │  - Predicciones                       │                 │
│  │  - Comparaciones                     │                 │
│  └───────────────────────────────────────┘                   │
│                                                              │
│  PERSISTENCIA:                                               │
│  ┌───────────────────────────────────────┐                 │
│  │  SQLite ←→ JSON (Fallback)            │                 │
│  │  (Datos procesados guardados)          │                 │
│  └───────────────────────────────────────┘                   │
└─────────────────────────────────────────────────────────────┘
```

