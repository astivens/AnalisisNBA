# 💾 Datos que Guarda la Aplicación

## 📊 Resumen General

La aplicación guarda **3 tipos principales de datos** en la base de datos SQLite:

1. **Estadísticas de Equipos** (tabla `equipos`)
2. **Resultados de Partidos** (tabla `partidos`)
3. **Ratings Elo** (tabla `ratings_elo`)

Además, mantiene **archivos JSON como respaldo** (fallback).

---

## 1️⃣ Estadísticas de Equipos

### Tabla: `equipos`

**¿Qué guarda?**
- Todas las estadísticas de cada equipo de la NBA para una temporada específica

**Campos principales:**
```sql
- team_id: ID único del equipo
- nombre: Nombre completo del equipo
- temporada: Temporada (ej: "2023-24")
- datos: JSON con todas las estadísticas
- fecha_actualizacion: Timestamp de última actualización
```

**Datos incluidos en el JSON:**
- **Básicas:**
  - `TEAM_NAME`: Nombre del equipo
  - `GP`: Juegos Jugados
  - `W`: Victorias
  - `L`: Derrotas
  - `W_PCT`: Porcentaje de Victoria

- **Avanzadas:**
  - `PACE`: Ritmo de Juego
  - `E_OFF_RATING`: Rating Ofensivo
  - `E_DEF_RATING`: Rating Defensivo

- **Para 4 Factores:**
  - `FGM`: Tiros Convertidos
  - `FGA`: Tiros Intentados
  - `FG3M`: Triples Convertidos
  - `FG3A`: Triples Intentados
  - `FTM`: Tiros Libres Convertidos
  - `FTA`: Tiros Libres Intentados
  - `OREB`: Rebotes Ofensivos
  - `DREB`: Rebotes Defensivos
  - `AST`: Asistencias
  - `TOV`: Pérdidas
  - `FG3_PCT`: Porcentaje de Triples

**¿Cuándo se guarda?**
- Cada vez que se obtienen datos de la API de NBA
- Se actualiza cuando hay nuevos datos disponibles

**Volumen estimado:**
- ~30 equipos por temporada
- ~2-5 KB por equipo
- **Total: ~100-150 KB por temporada**

---

## 2️⃣ Resultados de Partidos

### Tabla: `partidos`

**¿Qué guarda?**
- Todos los resultados de partidos de la temporada

**Campos:**
```sql
- game_id: ID único del partido
- temporada: Temporada (ej: "2023-24")
- fecha: Fecha del partido (YYYY-MM-DD)
- equipo_local: Nombre del equipo local
- equipo_visitante: Nombre del equipo visitante
- puntos_local: Puntos del equipo local
- puntos_visitante: Puntos del equipo visitante
- datos_completos: JSON con datos adicionales del partido
- fecha_actualizacion: Timestamp de última actualización
```

**Datos adicionales en JSON:**
- `GAME_ID`: ID del partido
- `HOME_ABBR`: Abreviación equipo local
- `VISITOR_ABBR`: Abreviación equipo visitante
- Cualquier otro dato del partido disponible

**¿Cuándo se guarda?**
- Cuando se obtienen resultados de la API
- Se combinan con resultados existentes (sin duplicados)
- Se actualiza cuando hay partidos nuevos

**Volumen estimado:**
- ~1,230 partidos por temporada regular
- ~500 bytes por partido
- **Total: ~600-700 KB por temporada**

---

## 3️⃣ Ratings Elo

### Tabla: `ratings_elo`

**¿Qué guarda?**
- Rating Elo actualizado de cada equipo por temporada

**Campos:**
```sql
- equipo: Nombre del equipo
- temporada: Temporada (ej: "2023-24")
- rating: Rating Elo (número decimal, ej: 1650.5)
- fecha_actualizacion: Timestamp de última actualización
```

**¿Qué es el Rating Elo?**
- Sistema de calificación que mide la fuerza relativa de cada equipo
- Se actualiza después de cada partido
- Rating base: 1500 puntos
- Rango típico: 1300-1700 puntos

**¿Cuándo se guarda?**
- Después de calcular/actualizar ratings Elo
- Solo se recalcula si hay partidos nuevos
- Se guarda automáticamente después del cálculo

**Volumen estimado:**
- ~30 equipos por temporada
- ~100 bytes por rating
- **Total: ~3 KB por temporada**

---

## 📁 Estructura de Archivos

### Base de Datos SQLite (Principal)
```
data/
└── nba_analytics.db    # Base de datos única con todas las temporadas
    ├── equipos         # Tabla con estadísticas de equipos
    ├── partidos        # Tabla con resultados de partidos
    └── ratings_elo     # Tabla con ratings Elo
```

### Archivos JSON (Respaldo/Fallback)
```
data/
├── estadisticas/
│   └── estadisticas_2023_24.json    # Estadísticas de equipos
├── partidos/
│   └── resultados_2023_24.json       # Resultados de partidos
└── elo_ratings_2023_24.json          # Ratings Elo
```

---

## 🔄 Flujo de Guardado

### 1. Al iniciar la aplicación:
```
Usuario abre app
  ↓
Intenta cargar desde SQLite
  ↓
Si no hay datos → Obtiene de API → Guarda en SQLite
Si hay datos → Usa datos guardados
```

### 2. Al obtener datos de la API:
```
Obtener datos de API
  ↓
Procesar datos
  ↓
Guardar en SQLite (tabla equipos)
  ↓
Si falla → Guardar en JSON (fallback)
```

### 3. Al obtener resultados de partidos:
```
Obtener resultados de API
  ↓
Combinar con datos existentes (sin duplicados)
  ↓
Guardar en SQLite (tabla partidos)
  ↓
Calcular ratings Elo
  ↓
Guardar ratings en SQLite (tabla ratings_elo)
```

---

## 📊 Ejemplo de Datos Guardados

### Tabla `equipos`:
```json
{
  "team_id": "1610612738",
  "nombre": "Boston Celtics",
  "temporada": "2023-24",
  "datos": {
    "TEAM_NAME": "Boston Celtics",
    "GP": 82,
    "W": 64,
    "L": 18,
    "W_PCT": 0.780,
    "PACE": 98.5,
    "E_OFF_RATING": 118.2,
    "E_DEF_RATING": 110.5,
    "FGM": 42.3,
    "FGA": 88.1,
    ...
  }
}
```

### Tabla `partidos`:
```json
{
  "game_id": "0022300123",
  "temporada": "2023-24",
  "fecha": "2023-10-24",
  "equipo_local": "Boston Celtics",
  "equipo_visitante": "New York Knicks",
  "puntos_local": 108,
  "puntos_visitante": 104
}
```

### Tabla `ratings_elo`:
```json
{
  "equipo": "Boston Celtics",
  "temporada": "2023-24",
  "rating": 1650.5
}
```

---

## 💾 Tamaño Total Estimado

### Por temporada:
- **Equipos**: ~100-150 KB
- **Partidos**: ~600-700 KB
- **Ratings Elo**: ~3 KB
- **Total**: ~700-850 KB por temporada

### Múltiples temporadas:
- **5 temporadas**: ~3.5-4.5 MB
- **10 temporadas**: ~7-9 MB
- **20 temporadas**: ~14-18 MB

---

## 🔍 Consultas Útiles

### Ver todos los equipos:
```sql
SELECT nombre, temporada, fecha_actualizacion 
FROM equipos 
WHERE temporada = '2023-24';
```

### Ver partidos de un equipo:
```sql
SELECT fecha, equipo_local, equipo_visitante, 
       puntos_local, puntos_visitante 
FROM partidos 
WHERE (equipo_local = 'Boston Celtics' 
   OR equipo_visitante = 'Boston Celtics')
  AND temporada = '2023-24'
ORDER BY fecha;
```

### Ver ratings Elo:
```sql
SELECT equipo, rating, fecha_actualizacion 
FROM ratings_elo 
WHERE temporada = '2023-24'
ORDER BY rating DESC;
```

### Estadísticas de la BD:
```python
from utils.database import get_db_manager
db = get_db_manager()
stats = db.obtener_estadisticas_db()
print(stats)
```

---

## ✅ Ventajas del Sistema

1. **Persistencia**: Los datos no se pierden entre reinicios
2. **Rendimiento**: SQLite es rápido para consultas
3. **Respaldo**: JSON como fallback si falla la BD
4. **Eficiencia**: Solo recalcula cuando hay datos nuevos
5. **Historial**: Mantiene datos de múltiples temporadas

---

## 🎯 Resumen

La aplicación guarda:
- ✅ **Estadísticas completas** de todos los equipos
- ✅ **Todos los resultados** de partidos de la temporada
- ✅ **Ratings Elo actualizados** de cada equipo
- ✅ **Múltiples temporadas** en la misma base de datos
- ✅ **Respaldo en JSON** para mayor seguridad

Todo esto se guarda automáticamente y persiste entre reinicios del contenedor Docker.

