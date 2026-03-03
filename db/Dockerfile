# Base de datos PostgreSQL para NBA Analytics
# Fichero Dockerfile para el servicio de base de datos
FROM postgres:15-alpine

# Variables de entorno para la configuración de PostgreSQL
ENV POSTGRES_DB=nba_analytics
ENV POSTGRES_USER=nba_user
ENV POSTGRES_PASSWORD=nba_password

# Exponer puerto
EXPOSE 5432

# Copiar scripts SQL (si existen)
# COPY ./init/*.sql /docker-entrypoint-initdb.d/

# Comando por defecto
CMD ["postgres"]