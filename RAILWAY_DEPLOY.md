# 🚂 Guía de Despliegue en Railway

## 📋 Requisitos Previos

1. Cuenta en [Railway](https://railway.app)
2. Repositorio Git (GitHub, GitLab, etc.)
3. Proyecto configurado localmente

## 🚀 Pasos para Desplegar

### Opción 1: Desde GitHub (Recomendado)

1. **Sube tu código a GitHub**
   ```bash
   git add .
   git commit -m "Preparado para Railway"
   git push origin main
   ```

2. **Conecta Railway con GitHub**
   - Ve a [Railway Dashboard](https://railway.app/dashboard)
   - Haz clic en "New Project"
   - Selecciona "Deploy from GitHub repo"
   - Autoriza Railway y selecciona tu repositorio

3. **Railway detectará automáticamente**
   - Detectará `Procfile` o `railway.json`
   - Instalará dependencias de `requirements.txt`
   - Desplegará la aplicación

### Opción 2: Desde CLI de Railway

1. **Instala Railway CLI**
   ```bash
   npm i -g @railway/cli
   ```

2. **Inicia sesión**
   ```bash
   railway login
   ```

3. **Inicializa proyecto**
   ```bash
   railway init
   ```

4. **Despliega**
   ```bash
   railway up
   ```

## ⚙️ Configuración

### Variables de Entorno (Opcional)

Railway configurará automáticamente:
- `PORT`: Puerto asignado por Railway

No necesitas configurar nada adicional, pero puedes agregar variables personalizadas en:
- Railway Dashboard → Tu Proyecto → Variables

### Archivos de Configuración

- **Procfile**: Define el comando de inicio
- **railway.json**: Configuración de Railway
- **railway.toml**: Configuración alternativa
- **requirements.txt**: Dependencias Python
- **runtime.txt**: Versión de Python (opcional)

## 📁 Estructura de Archivos para Railway

```
AnalisisNBA/
├── app.py                 # Aplicación principal
├── Procfile               # Comando de inicio para Railway
├── railway.json           # Configuración Railway
├── railway.toml           # Configuración alternativa
├── requirements.txt       # Dependencias
├── runtime.txt            # Versión Python (opcional)
├── .gitignore            # Archivos a ignorar
└── data/                 # Directorio para datos (se crea automáticamente)
    └── elo_ratings_*.json # Ratings Elo guardados
```

## 🔧 Comandos Útiles

### Ver logs
```bash
railway logs
```

### Abrir shell en Railway
```bash
railway shell
```

### Ver estado del servicio
```bash
railway status
```

## 🐛 Solución de Problemas

### Error: Puerto no disponible
- Railway asigna el puerto automáticamente via `$PORT`
- El Procfile ya está configurado correctamente

### Error: Dependencias no encontradas
- Verifica que `requirements.txt` esté actualizado
- Railway instalará automáticamente las dependencias

### Error: Streamlit no inicia
- Verifica que el comando en Procfile sea correcto
- Revisa los logs: `railway logs`

### Datos no persisten
- Los archivos en `data/` se guardan en el sistema de archivos de Railway
- Para persistencia permanente, considera usar Railway Volumes

## 📊 Monitoreo

- **Logs**: Disponibles en Railway Dashboard
- **Métricas**: CPU, Memoria, Red en el dashboard
- **Uptime**: Railway monitorea automáticamente

## 🔄 Actualizaciones

Cada push a la rama principal desplegará automáticamente:
```bash
git push origin main
```

Railway detectará los cambios y redesplegará automáticamente.

## 💰 Costos

- Railway ofrece un plan gratuito generoso
- Incluye $5 de crédito mensual
- Perfecto para aplicaciones pequeñas/medianas

## 📝 Notas Importantes

1. **Cache**: Los datos se cachean por 1 hora (configurable en `config.py`)
2. **Ratings Elo**: Se guardan en `data/elo_ratings_*.json`
3. **API de NBA**: Puede tener rate limits, la app maneja reintentos automáticos
4. **Persistencia**: Los archivos en `data/` persisten entre reinicios

## 🎯 Próximos Pasos

Después del despliegue:
1. Verifica que la app funcione correctamente
2. Configura un dominio personalizado (opcional)
3. Monitorea los logs para detectar errores
4. Ajusta recursos si es necesario

