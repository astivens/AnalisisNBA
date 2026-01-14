"""
Factory para crear instancias de base de datos según configuración
Facilita migración entre SQLite y PostgreSQL
"""

import os
from typing import Optional
from utils.database import DatabaseManager

# Intentar importar PostgreSQL (opcional)
try:
    import psycopg2
    POSTGRESQL_AVAILABLE = True
except ImportError:
    POSTGRESQL_AVAILABLE = False


def get_database_manager() -> DatabaseManager:
    """
    Obtiene el gestor de base de datos según la configuración.
    
    Variables de entorno:
    - DB_TYPE: 'sqlite' (default) o 'postgresql'
    - DB_PATH: Ruta para SQLite o connection string para PostgreSQL
    
    Returns:
        DatabaseManager: Instancia del gestor de base de datos
    """
    db_type = os.getenv('DB_TYPE', 'sqlite').lower()
    
    if db_type == 'postgresql' and POSTGRESQL_AVAILABLE:
        # Para PostgreSQL futuro, crear una clase PostgreSQLDatabaseManager
        # Por ahora, usar SQLite como fallback
        from utils.database_postgresql import PostgreSQLDatabaseManager
        return PostgreSQLDatabaseManager()
    else:
        # SQLite (default)
        return DatabaseManager()

