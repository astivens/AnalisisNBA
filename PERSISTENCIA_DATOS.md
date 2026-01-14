# 💾 Sistema de Persistencia de Datos

## 📋 Resumen

Se ha implementado un sistema completo de persistencia de datos que guarda información en archivos JSON para evitar recálculos innecesarios y mejorar el rendimiento.

## 🗂️ Estructura de Archivos

```
data/
├── elo_ratings_[temporada].json      # Ratings Elo por temporada
├── partidos/
│   └── resultados_[temporada].json   # Resultados de partidos
└── estadisticas/
    └── estadisticas_[temporada].json # Estadísticas de equipos
```

## 📊 Datos que se Persisten

### 1. **Ratings Elo** (`data/elo_ratings_*.json`)
- **Qué se guarda**: Ratings Elo de todos los equipos por temporada
- **Cuándo se guarda**: Después de calcular/actualizar ratings
- **Cuándo se carga**: Al iniciar la aplicación
- **Estructura**:
```json
{
  "temporada": "2023-24",
  "fecha_actualizacion": "2024-01-15T10:30:00",
  "ratings": {
    "Boston Celtics": 1650.5,
    "Denver Nuggets": 1620.3,
    ...
  }
}
```

### 2. **Resultados de Partidos** (`data/partidos/resultados_*.json`)
- **Qué se guarda**: Todos los resultados de partidos de la temporada
- **Cuándo se guarda**: Después de obtener resultados de la API
- **Cuándo se carga**: Antes de calcular ratings Elo
- **Ventaja**: Evita múltiples llamadas a la API
- **Actualización inteligente**: Solo agrega partidos nuevos, no duplica

### 3. **Estadísticas de Equipos** (`data/estadisticas/estadisticas_*.json`)
- **Qué se guarda**: Estadísticas completas de todos los equipos
- **Cuándo se guarda**: Después de obtener datos de la API
- **Cuándo se carga**: Como respaldo si falla la API
- **Ventaja**: Funciona offline si hay datos guardados

## 🔄 Flujo de Persistencia

### Obtención de Resultados de Partidos

1. **Intenta cargar** resultados guardados
2. **Obtiene nuevos** resultados de la API
3. **Combina** resultados guardados + nuevos (sin duplicados)
4. **Guarda** resultados actualizados

### Cálculo de Ratings Elo

1. **Intenta cargar** ratings guardados
2. **Verifica** si hay partidos nuevos comparando fechas
3. **Recalcula** solo si hay partidos nuevos
4. **Guarda** ratings actualizados

### Obtención de Estadísticas

1. **Intenta obtener** de la API
2. **Si falla**, intenta cargar datos guardados
3. **Guarda** datos obtenidos exitosamente

## ⚡ Optimizaciones

### Actualización Inteligente de Ratings

- Solo recalcula ratings si hay partidos nuevos
- Compara la fecha del último partido guardado vs nuevos
- Evita recálculos innecesarios

### Combinación de Resultados

- Elimina duplicados automáticamente (por GAME_ID)
- Mantiene orden cronológico
- Preserva todos los datos históricos

### Fallback a Datos Guardados

- Si la API falla, usa datos guardados
- Permite que la app funcione offline
- Muestra advertencia al usuario

## 🛠️ Funciones Principales

### `utils/persistence.py`

- `guardar_dataframe()`: Guarda cualquier DataFrame en JSON
- `cargar_dataframe()`: Carga DataFrame desde JSON
- `guardar_resultados_partidos()`: Guarda resultados de partidos
- `cargar_resultados_partidos()`: Carga resultados de partidos
- `actualizar_resultados_partidos()`: Combina resultados nuevos con guardados
- `obtener_ultima_fecha_partido()`: Obtiene fecha del último partido
- `guardar_estadisticas_equipos()`: Guarda estadísticas de equipos
- `cargar_estadisticas_equipos()`: Carga estadísticas de equipos
- `limpiar_datos_antiguos()`: Elimina archivos antiguos (opcional)

## 📈 Beneficios

1. **Rendimiento**: Evita recálculos innecesarios
2. **Resiliencia**: Funciona aunque falle la API
3. **Velocidad**: Carga datos guardados más rápido que API
4. **Eficiencia**: Reduce llamadas a la API
5. **Historial**: Mantiene datos históricos completos

## 🔧 Configuración

### Habilitar/Deshabilitar Persistencia

En las funciones principales:
- `obtener_datos_nba(usar_persistencia=True)`
- `obtener_resultados_temporada(usar_persistencia=True)`
- `obtener_ratings_elo_actualizados(usar_persistencia=True)`

### Limpieza de Datos Antiguos

```python
from utils.persistence import limpiar_datos_antiguos

# Eliminar archivos más antiguos de 30 días
limpiar_datos_antiguos(dias_antiguedad=30)
```

## 🚀 En Railway

- Los archivos se guardan en el sistema de archivos de Railway
- Persisten entre reinicios del servicio
- Para persistencia permanente, considera usar Railway Volumes

## 📝 Notas

- Los archivos JSON son legibles y editables manualmente
- El formato es compatible con pandas
- Se mantiene compatibilidad con el cache de Streamlit
- Los datos se actualizan automáticamente cuando hay información nueva

