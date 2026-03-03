# 🏀 Análisis de Datos NBA

Aplicación web interactiva para análisis y comparación de estadísticas de equipos de la NBA, construida con Streamlit.

## 📋 Características

- 📊 **Análisis en tiempo real**: Datos actualizados desde la API oficial de la NBA
- 🔄 **Detección automática de temporada**: Selecciona automáticamente la temporada más reciente disponible
- 📈 **Visualizaciones interactivas**: Gráficos dinámicos con Plotly
- 🎯 **Modelo de predicción avanzado**: Combina **4 Factores** (60%) + **Sistema Elo** (40%)
- 🏀 **Los 4 Factores**: PETC, TP, PRO, TTL según metodología de Oliver (2004)
- ⚔️ **Sistema Elo mejorado**: 
  - Usa toda la temporada (no solo 30 días)
  - Factor K ajustado según margen de victoria
  - Ventaja de casa específica por equipo
  - Persistencia en SQLite con actualización inteligente
- 💾 **Persistencia inteligente**: SQLite para datos procesados, actualización selectiva
- 🔄 **Sistema de actualización automática**: Detecta cambios y actualiza solo lo necesario
- 📊 **Comparación de equipos**: Comparación detallada entre dos equipos
- 🐳 **Docker ready**: Configurado para despliegue con Docker y Railway

## 🚀 Despliegue en Railway

### Opción 1: Despliegue directo con Railway CLI
1. Instala Railway CLI:
   ```bash
   npm install -g @railway/cli
   ```

2. Inicia sesión en Railway:
   ```bash
   railway login
   ```

3. Crea un nuevo proyecto en Railway:
   ```bash
   railway init
   ```

4. Despliega la aplicación:
   ```bash
   railway up
   ```

### Opción 2: Despliegue mediante repositorio GitHub
1. Conecta tu repositorio de GitHub a Railway
2. Railway detectará automáticamente el archivo `railway.toml`
3. La aplicación se construirá y desplegará automáticamente

### Configuración Railway
La aplicación ya está configurada para Railway:
- `railway.toml`: Configuración de build y deploy
- `Procfile`: Comando de inicio para Streamlit
- `.env`: Variables de entorno necesarias
- `requirements.txt`: Dependencias Python
- `runtime.txt`: Versión de Python (3.13.0)

### Variables de Entorno
Railway detectará automáticamente las variables de entorno desde el archivo `.env`:
- `PORT`: Puerto asignado por Railway
- `STREAMLIT_SERVER_PORT`: Puerto de Streamlit
- `STREAMLIT_SERVER_ADDRESS`: Dirección del servidor

### Verificación del Despliegue
Una vez desplegado, Railway proporcionará una URL pública donde podrás acceder a tu aplicación de análisis NBA.

## 🐳 Docker

## 🏗️ Estructura del Proyecto

```
AnalisisNBA/
├── app.py                 # Archivo principal de Streamlit
├── config.py              # Configuración y constantes
├── requirements.txt       # Dependencias del proyecto
├── Procfile               # Configuración para Railway
├── railway.json           # Configuración Railway
├── utils/                 # Utilidades
│   ├── __init__.py
│   ├── season_utils.py   # Funciones para manejo de temporadas
│   ├── nba_api.py        # Conexión a la API de NBA
│   ├── data_processing.py # Procesamiento de datos
│   └── game_results.py   # Obtención de resultados de partidos
├── analysis/              # Módulos de análisis
│   ├── __init__.py
│   ├── predictions.py    # Modelos de predicción
│   ├── visualizations.py # Funciones de visualización
│   ├── four_factors.py   # Cálculo de los 4 Factores
│   ├── elo.py            # Sistema Elo mejorado
│   └── ELO_EXPLICACION.md # Documentación del sistema Elo
├── ui/                    # Componentes de UI
│   ├── components.py
│   └── styles.py
├── data/                  # Datos persistentes (se crea automáticamente)
│   └── elo_ratings_*.json # Ratings Elo guardados
└── venv/                  # Entorno virtual
```

## 🚀 Instalación y Uso

### Requisitos Previos

**Para Docker:**
- Docker Desktop instalado ([Descargar Docker](https://www.docker.com/products/docker-desktop))
- Docker Compose (incluido en Docker Desktop)

**Para Instalación Local:**
- Python 3.11 o superior ([Descargar Python](https://www.python.org/downloads/))
- pip (incluido con Python)
- Git (opcional, para clonar el repositorio)

### Opción 1: Usar Docker (Recomendado) 🐳

La forma más fácil de ejecutar la aplicación es usando Docker. No necesitas instalar Python ni dependencias manualmente.

#### Paso 1: Clonar el Repositorio

```bash
git clone <url-del-repositorio>
cd AnalisisNBA
```

Si no tienes Git, puedes descargar el proyecto como ZIP y descomprimirlo.

#### Paso 2: Construir y Ejecutar

```bash
# Construir la imagen y ejecutar el contenedor
docker-compose up --build
```

**Primera vez:** Esto puede tardar 2-5 minutos mientras descarga e instala dependencias.

#### Paso 3: Abrir en el Navegador

Una vez que veas el mensaje "You can now view your Streamlit app", abre:
```
http://localhost:8502
```

#### Comandos Útiles de Docker

```bash
# Detener la aplicación
docker-compose down

# Ejecutar en segundo plano (sin bloquear terminal)
docker-compose up -d

# Ver logs en tiempo real
docker-compose logs -f nba-analytics

# Reiniciar la aplicación
docker-compose restart nba-analytics

# Reconstruir desde cero (si hay problemas)
docker-compose down
docker-compose up --build --force-recreate
```

#### Solución de Problemas Docker

**Error: "Port already in use"**
```bash
# Cambiar el puerto en docker-compose.yml
# O detener el proceso que usa el puerto 8502
```

**Error: "Cannot connect to Docker daemon"**
- Asegúrate de que Docker Desktop esté ejecutándose
- En Linux, puede necesitar: `sudo systemctl start docker`

**Error: "Permission denied"**
```bash
# En Linux, puede necesitar permisos
sudo chown -R $USER:$USER data/
```

### Opción 2: Instalación Local (Para Desarrollo)

Si quieres editar el código o desarrollar nuevas funcionalidades, instálalo localmente.

#### Paso 1: Clonar el Repositorio

```bash
git clone <url-del-repositorio>
cd AnalisisNBA
```

#### Paso 2: Crear Entorno Virtual

**Linux/Mac:**
```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

**Verificar que funciona:**
```bash
python --version  # Debe mostrar Python 3.11 o superior
which python      # Debe apuntar al venv (Linux/Mac)
where python      # Debe apuntar al venv (Windows)
```

#### Paso 3: Instalar Dependencias

```bash
# Actualizar pip primero
pip install --upgrade pip

# Instalar todas las dependencias
pip install -r requirements.txt
```

**Esto instalará:**
- streamlit (framework web)
- pandas (análisis de datos)
- plotly (gráficos interactivos)
- numpy (cálculos numéricos)
- requests (llamadas HTTP)
- nba-api (cliente API NBA)
- Y otras dependencias necesarias

**Tiempo estimado:** 1-3 minutos dependiendo de tu conexión.

#### Paso 4: Crear Directorio de Datos

```bash
# Linux/Mac
mkdir -p data

# Windows
mkdir data
```

Este directorio almacenará:
- Base de datos SQLite (`nba_analytics.db`)
- Archivos JSON de respaldo
- Datos persistentes

#### Paso 5: Ejecutar la Aplicación

```bash
streamlit run app.py
```

**Primera ejecución:**
- Streamlit abrirá automáticamente tu navegador
- Si no se abre, ve manualmente a: `http://localhost:8501`
- La primera carga puede tardar 20-45 segundos (obtiene datos de API)

#### Solución de Problemas Instalación Local

**Error: "python: command not found"**
- Asegúrate de tener Python instalado
- En Linux/Mac, prueba con `python3` en lugar de `python`
- Agrega Python al PATH si es necesario

**Error: "pip: command not found"**
```bash
# Linux/Mac
python3 -m ensurepip --upgrade

# Windows
python -m ensurepip --upgrade
```

**Error: "ModuleNotFoundError"**
```bash
# Asegúrate de estar en el entorno virtual
# Reinstala dependencias
pip install -r requirements.txt --force-reinstall
```

**Error: "Permission denied" al crear directorio data/**
```bash
# Linux/Mac
sudo mkdir -p data
sudo chown -R $USER:$USER data/

# O simplemente crea el directorio manualmente
```

**Error: "Port 8501 already in use"**
```bash
# Opción 1: Usar otro puerto
streamlit run app.py --server.port 8502

# Opción 2: Detener el proceso que usa el puerto
# Linux/Mac:
lsof -ti:8501 | xargs kill -9

# Windows:
netstat -ano | findstr :8501
taskkill /PID <PID> /F
```

**Error al conectar con API de NBA**
- Verifica tu conexión a internet
- La API puede tener límites de rate, espera unos minutos
- La app usará datos guardados como respaldo si están disponibles

### 🛠️ Para Desarrolladores

**Estructura del proyecto:**
```
AnalisisNBA/
├── app.py                 # Aplicación principal Streamlit
├── config.py              # Configuración y constantes
├── analysis/              # Módulos de análisis
│   ├── four_factors.py    # Cálculo de 4 Factores
│   ├── elo.py             # Sistema Elo
│   └── visualizations.py  # Gráficos
├── utils/                 # Utilidades
│   ├── nba_api.py         # Obtención de datos de API
│   ├── game_results.py    # Resultados de partidos
│   ├── data_processing.py # Procesamiento de datos
│   ├── database.py        # Gestión de SQLite
│   └── data_updater.py    # Sistema de actualización
└── data/                  # Datos persistentes (SQLite, JSON)
```

**Editar el código:**
1. Modifica los archivos según necesites
2. Los cambios se reflejan automáticamente (Streamlit recarga)
3. Si cambias dependencias, actualiza `requirements.txt` y reinstala:
   ```bash
   pip install -r requirements.txt
   ```

**Verificar cambios:**
- La app se recarga automáticamente al guardar cambios
- Revisa la consola para errores
- Los datos se guardan en `data/` para persistencia

**Debugging:**
```bash
# Ver logs de la aplicación
# Con Docker:
docker-compose logs -f nba-analytics

# Local: Los logs aparecen en la terminal donde ejecutaste streamlit

# Verificar base de datos
sqlite3 data/nba_analytics.db ".tables"
sqlite3 data/nba_analytics.db "SELECT * FROM equipos LIMIT 5;"

# Limpiar datos (empezar de cero) - CUIDADO: Borra todo
rm -rf data/*.db data/*.json
```

## 📦 Dependencias

- `streamlit` - Framework para aplicaciones web
- `pandas` - Análisis de datos
- `plotly` - Visualizaciones interactivas
- `numpy` - Cálculos numéricos
- `requests` - Solicitudes HTTP
- `nba-api` - Cliente para la API de NBA

## 🔧 Configuración

Las configuraciones principales se encuentran en `config.py`:
- URLs y parámetros de la API
- Timeouts y reintentos
- Mapeo de columnas
- Equipos por defecto

## 💾 Persistencia de Datos

La aplicación incluye un sistema completo de persistencia que guarda datos en archivos JSON:

- **Ratings Elo**: Se guardan automáticamente y solo se recalculan si hay partidos nuevos
- **Resultados de Partidos**: Se guardan para evitar múltiples llamadas a la API
- **Estadísticas de Equipos**: Se guardan como respaldo si falla la API

**Estructura de datos persistentes:**
```
data/
├── elo_ratings_[temporada].json
├── partidos/resultados_[temporada].json
└── estadisticas/estadisticas_[temporada].json
```

Ver [PERSISTENCIA_DATOS.md](PERSISTENCIA_DATOS.md) para más detalles.

## 📖 Cómo Usar la Aplicación

### Paso 1: Seleccionar Temporada
- En el sidebar, selecciona la temporada que quieres analizar
- Por defecto se muestra la temporada más reciente disponible

### Paso 2: Seleccionar Equipos
- Usa los selectores en el sidebar para elegir dos equipos
- Por defecto: Boston Celtics vs Denver Nuggets

### Paso 3: Explorar las Pestañas

**📊 ESTADÍSTICAS GENERALES**
- Comparación lado a lado de estadísticas básicas
- Tabla interactiva con todas las métricas

**🏀 4 FACTORES + ELO**
- Visualización de los 4 Factores (PETC, TP, PRO, TTL)
- Gráficos de barras y radar
- Comparación de ratings Elo
- **Predicción combinada** (60% 4 Factores + 40% Elo)

**📈 RATINGS ELO**
- Ranking completo de todos los equipos
- Comparación directa entre los dos equipos seleccionados

### Paso 4: Interpretar la Predicción

La predicción muestra:
- **Probabilidad de victoria** para cada equipo
- **Score mejorado** basado en 4 Factores + Elo
- **Explicación** del modelo usado

**Ejemplo:**
```
Equipo A: 61% probabilidad
Equipo B: 39% probabilidad

Esto significa que según el modelo combinado:
- 60% del peso viene de los 4 Factores (estilo de juego actual)
- 40% del peso viene del Elo (fuerza histórica)
```

### 🔄 Actualización de Datos

**Automática:**
- El sistema verifica y actualiza datos automáticamente
- Los indicadores en el sidebar muestran el estado:
  - ✅ Verde: Datos actualizados
  - ⚠️ Amarillo: Necesita actualización
  - 🔄 Azul: Actualizando...

**Manual:**
- Botón "ACTUALIZAR DATOS" en el sidebar
- Botón "FORZAR ACTUALIZACIÓN COMPLETA" para refrescar todo

### 💡 Consejos

1. **Primera vez**: La primera carga puede tardar 20-45 segundos (obtiene datos de API)
2. **Cargas siguientes**: Serán mucho más rápidas (usa datos guardados)
3. **Sin conexión**: Si la API falla, usa datos guardados como respaldo
4. **Comparaciones**: Prueba diferentes combinaciones de equipos para ver variaciones

## 📝 Notas

- **Actualización automática**: El sistema detecta y actualiza solo los datos que necesitan actualización
- **Persistencia**: Los datos se guardan en SQLite para rendimiento óptimo
- **Fallbacks**: Múltiples niveles de respaldo (API → SQLite → JSON)
- **Rendimiento**: Carga ~40-200x más rápida con datos guardados
- Los datos provienen de la API oficial de stats.nba.com

## 📚 Documentación

- **[EXPLICACION_SISTEMA_COMPLETA.md](EXPLICACION_SISTEMA_COMPLETA.md)**: Explicación detallada de todo el sistema
- **[SISTEMA_ACTUALIZACION.md](SISTEMA_ACTUALIZACION.md)**: Cómo funciona el sistema de actualización
- **[DATOS_GUARDADOS.md](DATOS_GUARDADOS.md)**: Qué datos se guardan y por qué
- **[ELO_EXPLICACION.md](analysis/ELO_EXPLICACION.md)**: Detalles del sistema Elo
- **[DOCKER_SETUP.md](DOCKER_SETUP.md)**: Guía de uso con Docker
- **[RAILWAY_DEPLOY.md](RAILWAY_DEPLOY.md)**: Guía de despliegue en Railway

## 🐳 Docker

Este proyecto está configurado para ejecutarse con Docker. Ver [DOCKER_SETUP.md](DOCKER_SETUP.md) para instrucciones detalladas.

**Comandos rápidos:**
```bash
# Desarrollo
docker-compose up --build

# Producción
docker build -t nba-analytics .
docker run -p 8501:8501 -v $(pwd)/data:/app/data nba-analytics
```

## 🚀 Despliegue en Railway

Este proyecto está preparado para desplegarse en Railway usando Docker. Ver [RAILWAY_DEPLOY.md](RAILWAY_DEPLOY.md) para instrucciones detalladas.

**Archivos de configuración:**
- `Dockerfile`: Imagen Docker para Railway
- `docker-compose.yml`: Configuración local
- `railway.json`: Configuración de Railway (usa Docker)
- `requirements.txt`: Dependencias Python

**Características del sistema Elo mejorado:**
- ✅ Usa toda la temporada (no solo 30 días)
- ✅ Persistencia en SQLite (con fallback a JSON)
- ✅ Factor K ajustado según margen de victoria
- ✅ Ventaja de casa específica por equipo
- ✅ Base de datos SQLite para mejor rendimiento

## 📄 Licencia

Este proyecto es de código abierto.

