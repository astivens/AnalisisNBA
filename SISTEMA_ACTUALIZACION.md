# 🔄 Sistema de Actualización Inteligente

## 🎯 Objetivo

Mantener todos los datos actualizados automáticamente, actualizando solo lo necesario y evitando recálculos innecesarios.

## 📊 Estrategia por Tipo de Dato

### 1. **Estadísticas de Equipos**
- **Frecuencia de actualización**: Cada 1 hora
- **Razón**: Las estadísticas cambian poco durante el día
- **Detección**: Compara timestamp de última actualización

### 2. **Resultados de Partidos**
- **Frecuencia de actualización**: Cada 6 horas
- **Razón**: Los partidos se juegan varias veces al día
- **Detección**: Compara fecha del último partido guardado vs disponible

### 3. **Ratings Elo**
- **Frecuencia de actualización**: Cada 12 horas (o cuando hay partidos nuevos)
- **Razón**: Solo cambia cuando hay nuevos resultados
- **Detección**: Compara fecha del último partido vs última actualización de Elo

### 4. **4 Factores Calculados**
- **Frecuencia de actualización**: Cada 1 hora (o cuando cambian estadísticas)
- **Razón**: Depende de las estadísticas de equipos
- **Detección**: Verifica si las estadísticas de equipos se actualizaron

## 🔍 Cómo Funciona

### Detección Automática

```python
from utils.data_updater import DataUpdater

updater = DataUpdater()

# Verificar estado
estado = updater.obtener_estado_actualizacion('2023-24')

# Actualizar solo lo necesario
resultado = updater.actualizar_solo_necesario('2023-24')
```

### Flujo de Actualización

```
1. Usuario abre la app
   ↓
2. Sistema verifica estado de cada dato
   ↓
3. Para cada tipo de dato:
   - ¿Necesita actualización?
     ├─ NO → Usar datos guardados (rápido)
     └─ SÍ → Actualizar (en segundo plano si es posible)
   ↓
4. Mostrar estado al usuario
   ↓
5. Permitir actualización manual si es necesario
```

## ⚙️ Configuración

### Duración de Cache (en `data_updater.py`)

```python
CACHE_DURATION = {
    'equipos': timedelta(hours=1),      # 1 hora
    'partidos': timedelta(hours=6),    # 6 horas
    'ratings_elo': timedelta(hours=12), # 12 horas
    'factores_cuatro': timedelta(hours=1)  # 1 hora
}
```

### Ajustar Frecuencias

Puedes modificar estos valores según tus necesidades:

- **Más frecuente**: Reducir horas (ej: `timedelta(hours=0.5)`)
- **Menos frecuente**: Aumentar horas (ej: `timedelta(hours=24)`)

## 🎮 Uso en la Aplicación

### Actualización Automática

La aplicación verifica automáticamente al cargar:
- Si los datos necesitan actualización
- Actualiza en segundo plano si es necesario
- Muestra estado visual al usuario

### Actualización Manual

El usuario puede:
- **Actualizar**: Actualiza solo lo que necesita
- **Forzar Todo**: Fuerza actualización completa

## 📈 Ventajas

1. **Eficiencia**: Solo actualiza lo necesario
2. **Rapidez**: Usa datos guardados cuando están actualizados
3. **Automático**: Funciona sin intervención del usuario
4. **Transparente**: Muestra estado claro al usuario
5. **Flexible**: Permite actualización manual cuando se necesita

## 🔄 Ejemplo de Flujo

### Escenario 1: Datos Actualizados

```
Usuario abre app
  ↓
Sistema verifica:
  - Equipos: Actualizados hace 30 min ✅
  - Partidos: Actualizados hace 2 horas ✅
  - Elo: Actualizado hace 5 horas ✅
  ↓
Usa datos guardados (instantáneo)
```

### Escenario 2: Necesita Actualización

```
Usuario abre app
  ↓
Sistema verifica:
  - Equipos: Actualizados hace 2 horas ❌
  - Partidos: Actualizados hace 8 horas ❌
  - Elo: Actualizado hace 15 horas ❌
  ↓
Actualiza en segundo plano:
  - Obtiene nuevos datos de API
  - Procesa partidos nuevos
  - Recalcula Elo solo si hay partidos nuevos
  ↓
Guarda y muestra datos actualizados
```

## 🚨 Manejo de Errores

Si falla la actualización:
- ✅ Usa datos guardados (fallback)
- ⚠️ Muestra advertencia al usuario
- 🔄 Permite reintento manual

## 📝 Logs y Monitoreo

El sistema registra:
- Qué se actualizó
- Qué no se actualizó (y por qué)
- Errores si los hay

## 🎯 Resultado

- **Datos siempre actualizados** (dentro de las ventanas configuradas)
- **Rendimiento óptimo** (solo actualiza lo necesario)
- **Experiencia fluida** (actualización en segundo plano)
- **Control del usuario** (puede forzar actualización)

