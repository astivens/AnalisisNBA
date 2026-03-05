"""
Gestor de base de datos PostgreSQL para Análisis NBA.
Misma interfaz que DatabaseManager (SQLite) para uso con get_db_manager().
"""

import os
import json
from datetime import datetime
from typing import Dict, List, Optional

import pandas as pd
import psycopg2
from sqlalchemy import create_engine

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("DATABASE_URL es obligatorio para PostgreSQL")

# SQLAlchemy engine para pandas.read_sql_query (evita warnings con psycopg2 directo)
_SA_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1) if DATABASE_URL.startswith("postgres://") else DATABASE_URL
_ENGINE = create_engine(_SA_URL)


class PostgreSQLDatabaseManager:
    """
    Gestor de base de datos PostgreSQL con la misma interfaz que DatabaseManager (SQLite).
    """

    def __init__(self):
        self._init_database()

    def _get_connection(self):
        """Obtiene una conexión a PostgreSQL."""
        conn = psycopg2.connect(DATABASE_URL)
        return conn

    def _init_database(self):
        """Inicializa las tablas en PostgreSQL."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS equipos (
                id SERIAL PRIMARY KEY,
                team_id TEXT NOT NULL,
                nombre TEXT NOT NULL,
                temporada TEXT NOT NULL,
                datos TEXT,
                fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(team_id, temporada)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS partidos (
                id SERIAL PRIMARY KEY,
                game_id TEXT UNIQUE NOT NULL,
                temporada TEXT NOT NULL,
                fecha TEXT NOT NULL,
                equipo_local TEXT NOT NULL,
                equipo_visitante TEXT NOT NULL,
                puntos_local INTEGER,
                puntos_visitante INTEGER,
                datos_completos TEXT,
                fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ratings_elo (
                id SERIAL PRIMARY KEY,
                equipo TEXT NOT NULL,
                temporada TEXT NOT NULL,
                rating REAL NOT NULL,
                fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(equipo, temporada)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS factores_cuatro (
                id SERIAL PRIMARY KEY,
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

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS predicciones_partidos (
                id SERIAL PRIMARY KEY,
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

        for idx in [
            "CREATE INDEX IF NOT EXISTS idx_partidos_temporada ON partidos(temporada)",
            "CREATE INDEX IF NOT EXISTS idx_partidos_fecha ON partidos(fecha)",
            "CREATE INDEX IF NOT EXISTS idx_equipos_temporada ON equipos(temporada)",
            "CREATE INDEX IF NOT EXISTS idx_elo_temporada ON ratings_elo(temporada)",
            "CREATE INDEX IF NOT EXISTS idx_factores_temporada ON factores_cuatro(temporada)",
            "CREATE INDEX IF NOT EXISTS idx_pred_temporada ON predicciones_partidos(temporada)",
            "CREATE INDEX IF NOT EXISTS idx_pred_fecha ON predicciones_partidos(game_date)",
        ]:
            try:
                cursor.execute(idx)
            except Exception:
                pass

        conn.commit()
        cursor.close()
        conn.close()

    # ========== MÉTODOS PARA EQUIPOS ==========

    def guardar_equipos(self, df_equipos: pd.DataFrame, temporada: str):
        conn = self._get_connection()
        cursor = conn.cursor()

        for _, row in df_equipos.iterrows():
            team_id = str(row.get("TEAM_ID", ""))
            nombre = row.get("TEAM_NAME", row.get("Equipo", ""))
            datos_json = json.dumps(row.to_dict(), default=str)

            cursor.execute(
                """
                INSERT INTO equipos (team_id, nombre, temporada, datos, fecha_actualizacion)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (team_id, temporada) DO UPDATE SET
                    nombre = EXCLUDED.nombre,
                    datos = EXCLUDED.datos,
                    fecha_actualizacion = EXCLUDED.fecha_actualizacion
                """,
                (team_id, nombre, temporada, datos_json, datetime.now()),
            )

        conn.commit()
        cursor.close()
        conn.close()

    def cargar_equipos(self, temporada: str) -> pd.DataFrame:
        query = "SELECT datos FROM equipos WHERE temporada = %s"
        df = pd.read_sql_query(query, _ENGINE, params=(temporada,))

        if df.empty:
            return pd.DataFrame()

        equipos_data = [json.loads(datos_json) for datos_json in df["datos"]]
        return pd.DataFrame(equipos_data) if equipos_data else pd.DataFrame()

    # ========== MÉTODOS PARA PARTIDOS ==========

    def guardar_partidos(self, df_partidos: pd.DataFrame, temporada: str):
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
                INSERT INTO partidos (
                    game_id, temporada, fecha, equipo_local, equipo_visitante,
                    puntos_local, puntos_visitante, datos_completos, fecha_actualizacion
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (game_id) DO UPDATE SET
                    temporada = EXCLUDED.temporada,
                    fecha = EXCLUDED.fecha,
                    equipo_local = EXCLUDED.equipo_local,
                    equipo_visitante = EXCLUDED.equipo_visitante,
                    puntos_local = EXCLUDED.puntos_local,
                    puntos_visitante = EXCLUDED.puntos_visitante,
                    datos_completos = EXCLUDED.datos_completos,
                    fecha_actualizacion = EXCLUDED.fecha_actualizacion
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
        cursor.close()
        conn.close()

    def cargar_partidos(self, temporada: str) -> pd.DataFrame:
        query = """
            SELECT game_id, fecha, equipo_local, equipo_visitante,
                   puntos_local, puntos_visitante, datos_completos
            FROM partidos
            WHERE temporada = %s
            ORDER BY fecha
        """
        df = pd.read_sql_query(query, _ENGINE, params=(temporada,))

        if df.empty:
            return pd.DataFrame()

        if "datos_completos" in df.columns:
            df_result = pd.DataFrame()
            for _, row in df.iterrows():
                datos = json.loads(row["datos_completos"])
                df_result = pd.concat(
                    [df_result, pd.DataFrame([datos])], ignore_index=True
                )
            return df_result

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
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT MAX(fecha) AS ultima_fecha
            FROM partidos
            WHERE temporada = %s
            """,
            (temporada,),
        )
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        return result[0] if result and result[0] else None

    # ========== MÉTODOS PARA RATINGS ELO ==========

    def guardar_ratings_elo(self, ratings: Dict[str, float], temporada: str):
        conn = self._get_connection()
        cursor = conn.cursor()

        for equipo, rating in ratings.items():
            cursor.execute(
                """
                INSERT INTO ratings_elo (equipo, temporada, rating, fecha_actualizacion)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (equipo, temporada) DO UPDATE SET
                    rating = EXCLUDED.rating,
                    fecha_actualizacion = EXCLUDED.fecha_actualizacion
                """,
                (equipo, temporada, rating, datetime.now()),
            )

        conn.commit()
        cursor.close()
        conn.close()

    def cargar_ratings_elo(self, temporada: str) -> Dict[str, float]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT equipo, rating FROM ratings_elo WHERE temporada = %s",
            (temporada,),
        )
        results = cursor.fetchall()
        cursor.close()
        conn.close()
        return {row[0]: row[1] for row in results} if results else {}

    # ========== MÉTODOS PARA 4 FACTORES ==========

    def guardar_factores_cuatro(self, factores_list: List[Dict], temporada: str):
        conn = self._get_connection()
        cursor = conn.cursor()

        for factores in factores_list:
            cursor.execute(
                """
                INSERT INTO factores_cuatro (
                    equipo, temporada, petc, tp, pro, ttl, score_ponderado, fecha_calculo
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (equipo, temporada) DO UPDATE SET
                    petc = EXCLUDED.petc,
                    tp = EXCLUDED.tp,
                    pro = EXCLUDED.pro,
                    ttl = EXCLUDED.ttl,
                    score_ponderado = EXCLUDED.score_ponderado,
                    fecha_calculo = EXCLUDED.fecha_calculo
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
        cursor.close()
        conn.close()

    def cargar_factores_cuatro(self, temporada: str) -> pd.DataFrame:
        query = """
            SELECT equipo, petc, tp, pro, ttl, score_ponderado, fecha_calculo
            FROM factores_cuatro
            WHERE temporada = %s
        """
        df = pd.read_sql_query(query, _ENGINE, params=(temporada,))
        return df

    # ========== MÉTODOS PARA HISTORIAL DE PREDICCIONES ==========

    def upsert_prediccion_partido(self, data: Dict):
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
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            ON CONFLICT (game_id) DO UPDATE SET
                temporada = EXCLUDED.temporada,
                game_date = EXCLUDED.game_date,
                equipo_local = EXCLUDED.equipo_local,
                equipo_visitante = EXCLUDED.equipo_visitante,
                puntos_local = COALESCE(EXCLUDED.puntos_local, predicciones_partidos.puntos_local),
                puntos_visitante = COALESCE(EXCLUDED.puntos_visitante, predicciones_partidos.puntos_visitante),
                predicho_ganador = EXCLUDED.predicho_ganador,
                prob_predicha = EXCLUDED.prob_predicha,
                ganador_real = COALESCE(EXCLUDED.ganador_real, predicciones_partidos.ganador_real),
                acerto = COALESCE(EXCLUDED.acerto, predicciones_partidos.acerto),
                fecha_actualizacion = CURRENT_TIMESTAMP,
                fecha_prediccion = predicciones_partidos.fecha_prediccion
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
        cursor.close()
        conn.close()

    def cargar_predicciones_partidos(self, temporada: str) -> pd.DataFrame:
        query = """
            SELECT
                game_id AS "GAME_ID",
                temporada,
                game_date AS "GAME_DATE",
                equipo_local AS "HOME_TEAM",
                equipo_visitante AS "VISITOR_TEAM",
                puntos_local AS "HOME_SCORE",
                puntos_visitante AS "VISITOR_SCORE",
                predicho_ganador,
                prob_predicha,
                ganador_real,
                acerto,
                fecha_prediccion,
                fecha_actualizacion
            FROM predicciones_partidos
            WHERE temporada = %s
            ORDER BY COALESCE(game_date, '') DESC, fecha_prediccion DESC
        """
        df = pd.read_sql_query(query, _ENGINE, params=(temporada,))
        return df

    # ========== MÉTODOS DE UTILIDAD ==========

    def limpiar_datos_antiguos(self, temporadas_a_mantener: int = 5):
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT DISTINCT temporada FROM partidos ORDER BY temporada DESC"
        )
        temporadas = [row[0] for row in cursor.fetchall()]

        if len(temporadas) > temporadas_a_mantener:
            temporadas_a_eliminar = temporadas[temporadas_a_mantener:]
            for temporada in temporadas_a_eliminar:
                cursor.execute("DELETE FROM partidos WHERE temporada = %s", (temporada,))
                cursor.execute("DELETE FROM equipos WHERE temporada = %s", (temporada,))
                cursor.execute(
                    "DELETE FROM ratings_elo WHERE temporada = %s", (temporada,)
                )

        conn.commit()
        cursor.close()
        conn.close()

    def obtener_estadisticas_db(self) -> Dict:
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM equipos")
        num_equipos = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM partidos")
        num_partidos = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM ratings_elo")
        num_ratings = cursor.fetchone()[0]
        cursor.execute("SELECT DISTINCT temporada FROM partidos")
        temporadas = [row[0] for row in cursor.fetchall()]

        cursor.close()
        conn.close()

        return {
            "tamaño_mb": 0,
            "num_equipos": num_equipos,
            "num_partidos": num_partidos,
            "num_ratings": num_ratings,
            "temporadas": temporadas,
        }
