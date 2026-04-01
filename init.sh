#!/bin/bash
# Script de inicialización para Railway
set -e

echo "🚀 Inicializando NBA Analytics..."

# Crear directorios necesarios
mkdir -p data data/logs data/box_scores configs

# Inicializar sistema de autenticación
echo "🔐 Inicializando sistema de autenticación..."
python3 -c "
from auth import init_auth, create_admin_user
import os
init_auth()
admin_pass = os.getenv('ADMIN_PASSWORD', 'NBA2026!')
create_admin_user('admin', admin_pass)
print('✅ Auth system initialized')
"

# Limpiar sesiones expiradas
echo "🧹 Limpiando sesiones expiradas..."
python3 -c "
from auth import cleanup_expired_sessions
cleanup_expired_sessions()
print('✅ Sesiones limpiadas')
"

# Verificar archivos críticos
echo "📦 Verificando archivos..."
for f in data/model_produccion.joblib data/dataset_partidos.parquet data/live_model_q1.joblib data/live_model_q2.joblib data/live_model_q3.joblib; do
    if [ -f "$f" ]; then
        echo "  ✅ $f"
    else
        echo "  ⚠️ $f NO ENCONTRADO"
    fi
done

echo "✅ Inicialización completa"
