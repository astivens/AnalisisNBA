# Configuración Railway

Este proyecto está configurado para desplegarse en Railway con las siguientes características:

## Despliegue
- **Builder**: Nixpacks (usa `requirements.txt` en la raíz)
- **App**: Se ejecuta desde la raíz del proyecto (`app.py` + `requirements.txt`)
- **Puerto**: Railway asigna el puerto dinámicamente via **`$PORT`** (no usar 8501 fijo en producción)
- **Framework**: Streamlit

## Base de Datos: PostgreSQL (recomendado)

El despliegue está preparado para usar **PostgreSQL** en Railway. Las tablas se crean automáticamente al arrancar la app.

### Pasos en Railway
1. En el proyecto, **Add Plugin** → **PostgreSQL**.
2. Railway crea el servicio y la variable **`DATABASE_URL`** (se inyecta automáticamente en tu servicio).
3. En **Variables** del servicio de la app, añade (opcional; si existe `DATABASE_URL`, la app usa PostgreSQL por defecto):  
   `DB_TYPE=postgresql`
4. Redeploy. La aplicación usará PostgreSQL y creará las tablas (`equipos`, `partidos`, `ratings_elo`, `factores_cuatro`, `predicciones_partidos`) en el primer arranque.

### Alternativa: SQLite (sin persistencia garantizada)
- Si no añades el plugin PostgreSQL, la app usa **SQLite** por defecto (`DB_TYPE=sqlite`, `data/nba_analytics.db`).
- Los datos se pierden entre reinicios salvo que configures un **Railway Volume** para `data/`.

## Health Check
- **Path**: `/_stcore/health` (endpoint de Streamlit cuando está listo)
- **Timeout**: 300 segundos (Streamlit puede tardar en arrancar)
- Railway espera HTTP 200 antes de enrutar tráfico al dominio

## Restart Policy
- **Tipo**: On failure
- **Máximo reintentos**: 10

## Variables de Entorno
- **PORT**: Lo asigna Railway automáticamente.
- **PostgreSQL**: Añade el plugin PostgreSQL; Railway inyecta **`DATABASE_URL`**. Opcional: `DB_TYPE=postgresql` (por defecto se usa cuando existe `DATABASE_URL`).
- **SQLite** (alternativa): `DB_TYPE=sqlite` si no usas el plugin PostgreSQL.

Opcionales: `STREAMLIT_SERVER_ADDRESS=0.0.0.0`, timeouts de API NBA, cache, equipos por defecto (ver `.env.example`).

**Importante**: No definas `STREAMLIT_SERVER_PORT` ni `PORT` manualmente en Railway; Railway inyecta `PORT` automáticamente y el comando de arranque lo usa.

**Dominio**: Al generar dominio, usa el puerto por defecto o "Use PORT". Si Railway pide un puerto fijo, usa el valor de `PORT` que aparece en Variables (p. ej. 8080).

## Archivos Ignorados (.railwayignore)
- Archivos de desarrollo (.venv, node_modules, etc.)
- Archivos de configuración local (.env, .gitignore)
- Archivos Docker (Dockerfile, docker-compose.yml)
- Bases de datos temporales (*.db, *.sqlite3)

## Para Desplegar
1. Instalar Railway CLI: `npm install -g @railway/cli`
2. Iniciar sesión: `railway login`
3. Conectar proyecto: `railway init`
4. Desplegar: `railway up`

O conectar el repositorio desde el Dashboard de Railway (Deploy from GitHub repo).

## Características
- Sincronización automática de datos NBA
- Actualización en background cada 20 segundos
- Historial de predicciones persistente
- Rankings Elo actualizados
- Análisis 4 Factores con visualizaciones interactivas

## Por qué la carga puede ser más lenta que en local

En producción (Railway) la app puede tardar más que en desarrollo local por:

1. **PostgreSQL en red**: Cada consulta a la BD implica latencia de red (vs SQLite local en disco).
2. **API de NBA**: La primera carga o cuando la BD está vacía llama a la API externa, que puede ser lenta o tener rate limits.
3. **Cálculo de Elo**: Carga partidos de varias temporadas desde la BD para calcular ratings.
4. **Cold start**: El contenedor puede estar "frío" en la primera petición.

**Optimizaciones aplicadas**: prioridad a BD sobre API, sync en background, cache del estado de datos (30s), animación de carga.
