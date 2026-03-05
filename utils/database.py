"""
Módulo de base de datos con abstracción para SQLite/PostgreSQL
Diseñado para facilitar migración futura si es necesario
"""

import sqlite3
import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List, Tuple
import json
import os

import psycopg2
import psycopg2.extras
from psycopg2 import sql
import os
from urllib.parse import urlparse

# Configuración de base de datos desde variables de entorno
# Por defecto: sqlite si no hay DATABASE_URL (p. ej. despliegue sin PostgreSQL); postgresql si hay DATABASE_URL
DATABASE_URL = os.getenv("DATABASE_URL")
DB_TYPE = os.getenv("DB_TYPE", "postgresql" if DATABASE_URL else "sqlite").lower()  # 'sqlite' o 'postgresql'
DB_PATH = os.getenv("DB_PATH", "data/nba_analytics.db")

# Directorio para base de datos
DATA_DIR = Path("data")
try:
    DATA_DIR.mkdir(exist_ok=True)
    # Asegurar permisos del directorio
    import os

    os.chmod(DATA_DIR, 0o755)
except Exception:
    pass

# Configurar PostgreSQL si se proporciona DATABASE_URL
if DATABASE_URL and DB_TYPE == "postgresql":
    parsed = urlparse(DATABASE_URL)
    DB_HOST = parsed.hostname
    DB_PORT = parsed.port or 5432
    DB_NAME = parsed.path.lstrip("/")
    DB_USER = parsed.username
    DB_PASSWORD = parsed.password
    DB_PATH = None  # No usar path para PostgreSQL
else:
    # Ruta completa para SQLite
    if DB_PATH and not os.path.isabs(DB_PATH):
        DB_PATH = DATA_DIR / DB_PATH
    elif DB_PATH:
        DB_PATH = Path(DB_PATH)

    # Asegurar que el directorio padre existe
    if DB_PATH is not None:
        try:
            DB_PATH.parent.mkdir(parents=True, exist_ok=True)
            os.chmod(DB_PATH.parent, 0o755)
        except Exception:
            pass


class DatabaseManager:
    """
    Gestor de base de datos con abstracción para facilitar migración futura.
    Actualmente usa SQLite, pero el diseño permite cambiar a PostgreSQL fácilmente.
    """

    def __init__(self, db_path: Optional[Path] = None):
        """
        Inicializa el gestor de base de datos.

        Args:
            db_path: Ruta al archivo de base de datos (default: data/nba_analytics.db)
        """
        # Convertir a Path si es necesario
        if db_path:
            self.db_path = Path(db_path)
        else:
            self.db_path = Path(DB_PATH)

        # Convertir a ruta absoluta para evitar problemas
        if not self.db_path.is_absolute():
            self.db_path = Path.cwd() / self.db_path

        # Asegurar que el directorio existe (Railway usa /workspace)
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            # Ajustar permisos para Railway
            import os

            os.chmod(self.db_path.parent, 0o755)
        except Exception as e:
            # Si falla, intentar con ruta en directorio actual
            try:
                self.db_path = Path.cwd() / "data" / "nba_analytics.db"
                self.db_path.parent.mkdir(parents=True, exist_ok=True)
                os.chmod(self.db_path.parent, 0o755)
            except Exception:
                # Ignorar errores de permisos en Railway
                pass

        self._init_database()

    def _get_connection(self):
        """Obtiene una conexión a la base de datos."""
        # Asegurar que el directorio existe
        db_dir = self.db_path.parent
        if not db_dir.exists():
            try:
                db_dir.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                raise Exception(f"No se pudo crear directorio {db_dir}: {e}")

        # Convertir a string absoluto para evitar problemas de rutas
        db_path_str = str(self.db_path.absolute())

        try:
            # Intentar conectar
            conn = sqlite3.connect(db_path_str, timeout=10.0)
            conn.row_factory = sqlite3.Row
            return conn
        except sqlite3.OperationalError as e:
            # Si falla, verificar permisos y crear archivo si no existe
            try:
                # Crear archivo vacío si no existe
                if not Path(db_path_str).exists():
                    Path(db_path_str).touch()
                    # Intentar ajustar permisos (puede fallar, ignorar)
                    try:
                        import os

                        os.chmod(db_path_str, 0o644)
                    except Exception:
                        pass

                # Reintentar conexión
                conn = sqlite3.connect(db_path_str, timeout=10.0)
                conn.row_factory = sqlite3.Row
                return conn
            except Exception as e2:
                raise Exception(
                    f"No se pudo conectar a BD en {db_path_str}. Error original: {e}. Error al reintentar: {e2}"
                )

    def _init_database(self):
        """Inicializa las tablas de la base de datos."""
        conn = self._get_connection()
        cursor = conn.cursor()

        # Tabla de equipos
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS equipos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                team_id TEXT UNIQUE NOT NULL,
                nombre TEXT NOT NULL,
                temporada TEXT NOT NULL,
                datos TEXT,  -- JSON con todas las estadísticas
                fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(team_id, temporada)
            )
        """)

        # Tabla de partidos
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS partidos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_id TEXT UNIQUE NOT NULL,
                temporada TEXT NOT NULL,
                fecha TEXT NOT NULL,
                equipo_local TEXT NOT NULL,
                equipo_visitante TEXT NOT NULL,
                puntos_local INTEGER,
                puntos_visitante INTEGER,
                datos_completos TEXT,  -- JSON con datos adicionales
                fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Tabla de ratings Elo
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ratings_elo (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                equipo TEXT NOT NULL,
                temporada TEXT NOT NULL,
                rating REAL NOT NULL,
                fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(equipo, temporada)
            )
        """)

        # Tabla de 4 Factores calculados
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS factores_cuatro (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                equipo TEXT NOT NULL,
                temporada TEXT NOT NULL,
                petc REAL NOT NULL,
                tp REAL NOT NULL,
                pro REAL NOT NULL,
                ttl REAL NOT NULL,
                score_ponderado REAL,
                fecha_calculo TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(equipo, temporada)
            )
        """)

        # Tabla de historial de predicciones por partido (solo partidos reales)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS predicciones_partidos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_id TEXT UNIQUE NOT NULL,
                temporada TEXT NOT NULL,
                game_date TEXT,
                equipo_local TEXT,
                equipo_visitante TEXT,
                puntos_local INTEGER,
                puntos_visitante INTEGER,
                predicho_ganador TEXT,
                prob_predicha REAL,
                ganador_real TEXT,
                acerto INTEGER,
                fecha_prediccion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Índices para optimizar consultas
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_partidos_temporada ON partidos(temporada)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_partidos_fecha ON partidos(fecha)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_equipos_temporada ON equipos(temporada)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_elo_temporada ON ratings_elo(temporada)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_factores_temporada ON factores_cuatro(temporada)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_pred_temporada ON predicciones_partidos(temporada)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_pred_fecha ON predicciones_partidos(game_date)"
        )

        conn.commit()
        conn.close()

    # ========== MÉTODOS PARA EQUIPOS ==========

    def guardar_equipos(self, df_equipos: pd.DataFrame, temporada: str):
        """
        Guarda estadísticas de equipos en la base de datos.

        Args:
            df_equipos: DataFrame con estadísticas de equipos
            temporada: Temporada actual
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        for _, row in df_equipos.iterrows():
            team_id = str(row.get("TEAM_ID", ""))
            nombre = row.get("TEAM_NAME", row.get("Equipo", ""))
            datos_json = json.dumps(row.to_dict(), default=str)

            cursor.execute(
                """
                INSERT OR REPLACE INTO equipos 
                (team_id, nombre, temporada, datos, fecha_actualizacion)
                VALUES (?, ?, ?, ?, ?)
            """,
                (team_id, nombre, temporada, datos_json, datetime.now()),
            )

        conn.commit()
        conn.close()

    def cargar_equipos(self, temporada: str) -> pd.DataFrame:
        """
        Carga estadísticas de equipos desde la base de datos.

        Args:
            temporada: Temporada a cargar

        Returns:
            DataFrame con estadísticas de equipos o DataFrame vacío
        """
        conn = self._get_connection()

        query = "SELECT datos FROM equipos WHERE temporada = ?"
        df = pd.read_sql_query(query, conn, params=(temporada,))

        conn.close()

        if df.empty:
            return pd.DataFrame()

        # Reconstruir DataFrame desde JSON
        equipos_data = []
        for datos_json in df["datos"]:
            equipos_data.append(json.loads(datos_json))

        return pd.DataFrame(equipos_data) if equipos_data else pd.DataFrame()

    # ========== MÉTODOS PARA PARTIDOS ==========

    def guardar_partidos(self, df_partidos: pd.DataFrame, temporada: str):
        """
        Guarda resultados de partidos en la base de datos.

        Args:
            df_partidos: DataFrame con resultados de partidos
            temporada: Temporada actual
        """
        if df_partidos.empty:
            return

        conn = self._get_connection()
        cursor = conn.cursor()

        for _, row in df_partidos.iterrows():
            game_id = str(row.get("GAME_ID", ""))
            fecha = row.get("GAME_DATE", "")
            equipo_local = row.get("HOME_TEAM", "")
            equipo_visitante = row.get("VISITOR_TEAM", "")
            puntos_local = row.get("HOME_SCORE")
            puntos_visitante = row.get("VISITOR_SCORE")
            datos_json = json.dumps(row.to_dict(), default=str)

            cursor.execute(
                """
                INSERT OR REPLACE INTO partidos 
                (game_id, temporada, fecha, equipo_local, equipo_visitante, 
                 puntos_local, puntos_visitante, datos_completos, fecha_actualizacion)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    game_id,
                    temporada,
                    fecha,
                    equipo_local,
                    equipo_visitante,
                    puntos_local,
                    puntos_visitante,
                    datos_json,
                    datetime.now(),
                ),
            )

        conn.commit()
        conn.close()

    def cargar_partidos(self, temporada: str) -> pd.DataFrame:
        """
        Carga resultados de partidos desde la base de datos.

        Args:
            temporada: Temporada a cargar

        Returns:
            DataFrame con resultados de partidos o DataFrame vacío
        """
        conn = self._get_connection()

        query = """
            SELECT game_id, fecha, equipo_local, equipo_visitante, 
                   puntos_local, puntos_visitante, datos_completos
            FROM partidos 
            WHERE temporada = ?
            ORDER BY fecha
        """
        df = pd.read_sql_query(query, conn, params=(temporada,))

        conn.close()

        if df.empty:
            return pd.DataFrame()

        # Reconstruir DataFrame desde JSON si es necesario
        # O usar las columnas directas
        if "datos_completos" in df.columns:
            # Opción: usar datos_completos o columnas directas
            df_result = pd.DataFrame()
            for _, row in df.iterrows():
                datos = json.loads(row["datos_completos"])
                df_result = pd.concat(
                    [df_result, pd.DataFrame([datos])], ignore_index=True
                )
            return df_result

        # Renombrar columnas para compatibilidad
        df = df.rename(
            columns={
                "game_id": "GAME_ID",
                "fecha": "GAME_DATE",
                "equipo_local": "HOME_TEAM",
                "equipo_visitante": "VISITOR_TEAM",
                "puntos_local": "HOME_SCORE",
                "puntos_visitante": "VISITOR_SCORE",
            }
        )

        return df

    def obtener_ultima_fecha_partido(self, temporada: str) -> Optional[str]:
        """
        Obtiene la fecha del último partido en la base de datos.

        Args:
            temporada: Temporada a consultar

        Returns:
            Fecha del último partido en formato YYYY-MM-DD o None
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT MAX(fecha) as ultima_fecha 
            FROM partidos 
            WHERE temporada = ?
        """,
            (temporada,),
        )

        result = cursor.fetchone()
        conn.close()

        return result[0] if result and result[0] else None

    # ========== MÉTODOS PARA RATINGS ELO ==========

    def guardar_ratings_elo(self, ratings: Dict[str, float], temporada: str):
        """
        Guarda ratings Elo en la base de datos.

        Args:
            ratings: Diccionario con ratings Elo por equipo
            temporada: Temporada actual
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        for equipo, rating in ratings.items():
            cursor.execute(
                """
                INSERT OR REPLACE INTO ratings_elo 
                (equipo, temporada, rating, fecha_actualizacion)
                VALUES (?, ?, ?, ?)
            """,
                (equipo, temporada, rating, datetime.now()),
            )

        conn.commit()
        conn.close()

    def cargar_ratings_elo(self, temporada: str) -> Dict[str, float]:
        """
        Carga ratings Elo desde la base de datos.

        Args:
            temporada: Temporada a cargar

        Returns:
            Diccionario con ratings Elo por equipo o diccionario vacío
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT equipo, rating 
            FROM ratings_elo 
            WHERE temporada = ?
        """,
            (temporada,),
        )

        results = cursor.fetchall()
        conn.close()

        return {row[0]: row[1] for row in results} if results else {}

    # ========== MÉTODOS PARA 4 FACTORES ==========

    def guardar_factores_cuatro(self, factores_list: List[Dict], temporada: str):
        """
        Guarda los 4 Factores calculados en la base de datos.

        Args:
            factores_list: Lista de diccionarios con factores por equipo
            temporada: Temporada actual
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        for factores in factores_list:
            cursor.execute(
                """
                INSERT OR REPLACE INTO factores_cuatro 
                (equipo, temporada, petc, tp, pro, ttl, score_ponderado, fecha_calculo)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    factores.get("equipo", ""),
                    temporada,
                    factores.get("petc", 0),
                    factores.get("tp", 0),
                    factores.get("pro", 0),
                    factores.get("ttl", 0),
                    factores.get("score_ponderado", 0),
                    datetime.now(),
                ),
            )

        conn.commit()
        conn.close()

    # ========== MÉTODOS PARA HISTORIAL DE PREDICCIONES ==========

    def upsert_prediccion_partido(self, data: Dict):
        """
        Inserta o actualiza una predicción asociada a un partido (por GAME_ID).
        En actualización, no sobrescribe puntos/ganador_real/acerto con NULL:
        así se preservan los resultados reales ya guardados.

        data esperado (claves opcionales):
          - GAME_ID, temporada, GAME_DATE, HOME_TEAM, VISITOR_TEAM, HOME_SCORE, VISITOR_SCORE
          - predicho_ganador, prob_predicha, ganador_real, acerto
        """
        game_id = str(data.get("GAME_ID", "") or "")
        temporada = str(data.get("temporada", "") or "")
        if not game_id or not temporada:
            return

        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO predicciones_partidos (
                game_id, temporada, game_date, equipo_local, equipo_visitante,
                puntos_local, puntos_visitante,
                predicho_ganador, prob_predicha, ganador_real, acerto,
                fecha_prediccion, fecha_actualizacion
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            ON CONFLICT(game_id) DO UPDATE SET
                temporada = excluded.temporada,
                game_date = excluded.game_date,
                equipo_local = excluded.equipo_local,
                equipo_visitante = excluded.equipo_visitante,
                puntos_local = COALESCE(excluded.puntos_local, predicciones_partidos.puntos_local),
                puntos_visitante = COALESCE(excluded.puntos_visitante, predicciones_partidos.puntos_visitante),
                predicho_ganador = excluded.predicho_ganador,
                prob_predicha = excluded.prob_predicha,
                ganador_real = COALESCE(excluded.ganador_real, predicciones_partidos.ganador_real),
                acerto = COALESCE(excluded.acerto, predicciones_partidos.acerto),
                fecha_actualizacion = CURRENT_TIMESTAMP
        """,
            (
                game_id,
                temporada,
                str(data.get("GAME_DATE", "") or ""),
                str(data.get("HOME_TEAM", "") or ""),
                str(data.get("VISITOR_TEAM", "") or ""),
                data.get("HOME_SCORE"),
                data.get("VISITOR_SCORE"),
                str(data.get("predicho_ganador", "") or ""),
                float(data.get("prob_predicha"))
                if data.get("prob_predicha") is not None
                else None,
                str(data.get("ganador_real", "") or "")
                if data.get("ganador_real") is not None
                else None,
                int(data.get("acerto")) if data.get("acerto") is not None else None,
            ),
        )

        conn.commit()
        conn.close()

    def cargar_predicciones_partidos(self, temporada: str) -> pd.DataFrame:
        """Carga historial de predicciones por partido para una temporada."""
        conn = self._get_connection()
        query = """
            SELECT
                game_id as GAME_ID,
                temporada,
                game_date as GAME_DATE,
                equipo_local as HOME_TEAM,
                equipo_visitante as VISITOR_TEAM,
                puntos_local as HOME_SCORE,
                puntos_visitante as VISITOR_SCORE,
                predicho_ganador,
                prob_predicha,
                ganador_real,
                acerto,
                fecha_prediccion,
                fecha_actualizacion
            FROM predicciones_partidos
            WHERE temporada = ?
            ORDER BY COALESCE(game_date, '') DESC, fecha_prediccion DESC
        """
        df = pd.read_sql_query(query, conn, params=(temporada,))
        conn.close()
        return df

    def cargar_factores_cuatro(self, temporada: str) -> pd.DataFrame:
        """
        Carga los 4 Factores calculados desde la base de datos.

        Args:
            temporada: Temporada a cargar

        Returns:
            DataFrame con factores o DataFrame vacío
        """
        conn = self._get_connection()

        query = """
            SELECT equipo, petc, tp, pro, ttl, score_ponderado, fecha_calculo
            FROM factores_cuatro
            WHERE temporada = ?
        """
        df = pd.read_sql_query(query, conn, params=(temporada,))

        conn.close()

        return df

    # ========== MÉTODOS DE UTILIDAD ==========

    def limpiar_datos_antiguos(self, temporadas_a_mantener: int = 5):
        """
        Elimina datos de temporadas antiguas, manteniendo solo las N más recientes.

        Args:
            temporadas_a_mantener: Número de temporadas a mantener
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        # Obtener temporadas ordenadas
        cursor.execute(
            "SELECT DISTINCT temporada FROM partidos ORDER BY temporada DESC"
        )
        temporadas = [row[0] for row in cursor.fetchall()]

        if len(temporadas) > temporadas_a_mantener:
            temporadas_a_eliminar = temporadas[temporadas_a_mantener:]

            for temporada in temporadas_a_eliminar:
                cursor.execute("DELETE FROM partidos WHERE temporada = ?", (temporada,))
                cursor.execute("DELETE FROM equipos WHERE temporada = ?", (temporada,))
                cursor.execute(
                    "DELETE FROM ratings_elo WHERE temporada = ?", (temporada,)
                )

        conn.commit()
        conn.close()

    def obtener_estadisticas_db(self) -> Dict:
        """
        Obtiene estadísticas de la base de datos.

        Returns:
            Diccionario con estadísticas (tamaño, número de registros, etc.)
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        stats = {
            "tamaño_mb": self.db_path.stat().st_size / (1024 * 1024)
            if self.db_path.exists()
            else 0,
            "num_equipos": cursor.execute("SELECT COUNT(*) FROM equipos").fetchone()[0],
            "num_partidos": cursor.execute("SELECT COUNT(*) FROM partidos").fetchone()[
                0
            ],
            "num_ratings": cursor.execute(
                "SELECT COUNT(*) FROM ratings_elo"
            ).fetchone()[0],
            "temporadas": [
                row[0]
                for row in cursor.execute(
                    "SELECT DISTINCT temporada FROM partidos"
                ).fetchall()
            ],
        }

        conn.close()
        return stats


# Instancia global del gestor de base de datos (SQLite o PostgreSQL)
_db_manager: Optional[object] = None


def get_db_manager():
    """Obtiene la instancia global del gestor de base de datos (SQLite o PostgreSQL según DB_TYPE y DATABASE_URL)."""
    global _db_manager
    if _db_manager is None:
        if DATABASE_URL and DB_TYPE == "postgresql":
            from utils.database_postgresql import PostgreSQLDatabaseManager
            _db_manager = PostgreSQLDatabaseManager()
        else:
            _db_manager = DatabaseManager()
    return _db_manager
