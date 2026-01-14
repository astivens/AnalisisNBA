# 🐳 Configuración Docker para Análisis NBA

## 📋 Requisitos

- Docker Desktop instalado
- Docker Compose (incluido en Docker Desktop)

## 🚀 Uso Rápido

### Desarrollo Local

```bash
# Construir y ejecutar
docker-compose up --build

# Ejecutar en segundo plano
docker-compose up -d

# Ver logs
docker-compose logs -f

# Detener
docker-compose down
```

La aplicación estará disponible en: `http://localhost:8501`

### Producción

```bash
# Construir imagen
docker build -t nba-analytics:latest .

# Ejecutar contenedor
docker run -d \
  --name nba-analytics \
  -p 8501:8501 \
  -v $(pwd)/data:/app/data \
  nba-analytics:latest
```

## 📁 Estructura de Volúmenes

Los datos se persisten en el directorio `./data` que se monta como volumen:

```
./data/
├── nba_analytics.db    # Base de datos SQLite
├── elo_ratings_*.json  # Ratings Elo (backup JSON)
└── partidos/           # Resultados de partidos
```

## 🔧 Configuración

### Variables de Entorno

Puedes configurar variables de entorno en `docker-compose.yml`:

```yaml
environment:
  - DB_TYPE=sqlite          # 'sqlite' o 'postgresql'
  - DB_PATH=data/nba_analytics.db
  - STREAMLIT_SERVER_PORT=8501
```

### Puerto Personalizado

Para cambiar el puerto, modifica `docker-compose.yml`:

```yaml
ports:
  - "8080:8501"  # Puerto_host:Puerto_contenedor
```

## 🗄️ Migración a PostgreSQL (Futuro)

Cuando necesites migrar a PostgreSQL:

1. **Descomentar servicio PostgreSQL en `docker-compose.yml`**
2. **Configurar variables de entorno**:
   ```yaml
   environment:
     - DB_TYPE=postgresql
     - DB_HOST=postgres
     - DB_NAME=nba_analytics
     - DB_USER=nba_user
     - DB_PASSWORD=${POSTGRES_PASSWORD}
   ```
3. **Ejecutar con perfil PostgreSQL**:
   ```bash
   docker-compose --profile postgres up
   ```

## 🚂 Despliegue en Railway con Docker

Railway detectará automáticamente el `Dockerfile` y lo usará para construir la imagen.

### Configuración en Railway:

1. **Conectar repositorio** a Railway
2. **Railway detectará** el Dockerfile automáticamente
3. **Configurar variables de entorno** (opcional):
   - `DB_TYPE=sqlite`
   - `DB_PATH=data/nba_analytics.db`
4. **Agregar volumen persistente** (opcional, para datos):
   - Railway → Tu Proyecto → Volumes → Add Volume
   - Montar en `/app/data`

## 🔍 Comandos Útiles

### Desarrollo

```bash
# Reconstruir después de cambios
docker-compose build --no-cache

# Ejecutar comando en el contenedor
docker-compose exec nba-analytics bash

# Ver logs en tiempo real
docker-compose logs -f nba-analytics

# Limpiar todo (incluyendo volúmenes)
docker-compose down -v
```

### Producción

```bash
# Inspeccionar imagen
docker inspect nba-analytics:latest

# Ver logs del contenedor
docker logs -f nba-analytics

# Ejecutar shell en contenedor
docker exec -it nba-analytics bash

# Backup de base de datos
docker exec nba-analytics cp /app/data/nba_analytics.db /app/data/backup.db
```

## 🐛 Solución de Problemas

### Error: Puerto ya en uso

```bash
# Cambiar puerto en docker-compose.yml
ports:
  - "8502:8501"  # Usar puerto diferente
```

### Error: Permisos en volumen

```bash
# Ajustar permisos del directorio data
chmod -R 755 data/
```

### Error: Contenedor no inicia

```bash
# Ver logs detallados
docker-compose logs nba-analytics

# Reconstruir sin cache
docker-compose build --no-cache
docker-compose up
```

### Limpiar Docker

```bash
# Eliminar contenedores parados
docker container prune

# Eliminar imágenes no usadas
docker image prune

# Limpiar todo (¡cuidado!)
docker system prune -a
```

## 📊 Healthcheck

El contenedor incluye un healthcheck que verifica que Streamlit esté funcionando:

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "import requests; requests.get('http://localhost:8501/_stcore/health')"]
  interval: 30s
  timeout: 10s
  retries: 3
```

Verificar estado:
```bash
docker ps  # Verá "healthy" si todo está bien
```

## 🔐 Seguridad

### Buenas Prácticas:

1. **No incluir secretos** en el Dockerfile
2. **Usar variables de entorno** para configuración sensible
3. **No exponer puertos** innecesarios
4. **Usar usuario no-root** (opcional, agregar al Dockerfile)

### Ejemplo de usuario no-root:

```dockerfile
# Agregar al Dockerfile
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app
USER appuser
```

## 📝 Notas

- Los datos en `./data` persisten entre reinicios
- El código se copia al construir la imagen (no se monta en producción)
- Para desarrollo, puedes descomentar el mount de código en `docker-compose.yml`
- Railway usará el Dockerfile automáticamente

