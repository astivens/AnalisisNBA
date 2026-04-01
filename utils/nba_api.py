"""
Módulo para conexión y obtención de datos de la API de NBA
"""

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import streamlit as st

from config import (
    NBA_API_BASE_URL,
    NBA_LEAGUE_ID,
    NBA_DEFAULT_SEASON_TYPE,
    NBA_HEADERS,
    REQUEST_CONNECT_TIMEOUT,
    REQUEST_READ_TIMEOUT,
    NBA_API_TIMEOUT,
    RETRY_TOTAL,
    RETRY_BACKOFF_FACTOR,
    RETRY_STATUS_FORCELIST,
    CACHE_DATA_TTL
)

try:
    from nba_api.stats.endpoints import leaguedashteamstats
    NBA_API_AVAILABLE = True
except ImportError:
    NBA_API_AVAILABLE = False


def _calcular_stats_desde_partidos(temporada: str) -> pd.DataFrame:
    """
    Calcula estadísticas agregadas de equipos a partir de los partidos
    almacenados en la BD. Se usa como fallback cuando stats.nba.com
    no es accesible (p. ej. Railway bloquea IPs cloud).

    Devuelve un DataFrame con las mismas columnas que leaguedashteamstats:
    TEAM_NAME, GP, W, L, W_PCT, FGM, FGA, FG3M, FG3A, FTM, FTA,
    OREB, DREB, AST, TOV, FG3_PCT, PACE, E_OFF_RATING, E_DEF_RATING, OPP_OREB
    """
    try:
        from utils.database import get_db_manager
        db = get_db_manager()
        df = db.cargar_partidos(temporada)
        if df.empty:
            return pd.DataFrame()
    except Exception:
        return pd.DataFrame()

    required = {"HOME_TEAM", "VISITOR_TEAM", "HOME_SCORE", "VISITOR_SCORE"}
    if not required.issubset(df.columns):
        return pd.DataFrame()

    _NUM = lambda df, col: pd.to_numeric(df.get(col, 0), errors="coerce").fillna(0)

    import math

    def _safe(val) -> float:
        """Convierte a float descartando NaN/None → 0."""
        try:
            v = float(val)
            return 0.0 if math.isnan(v) or math.isinf(v) else v
        except (TypeError, ValueError):
            return 0.0

    stats: dict = {}
    # Contadores de juegos con box-score válido por equipo (para promediar solo esos)
    stats_gp: dict = {}

    for _, row in df.iterrows():
        for side, opp in [("HOME", "VISITOR"), ("VISITOR", "HOME")]:
            team = row.get(f"{side}_TEAM", "")
            if not team:
                continue
            if team not in stats:
                stats[team] = {
                    "GP": 0, "W": 0, "PTS": 0, "PTS_OPP": 0,
                    "FGM": 0, "FGA": 0, "FG3M": 0, "FG3A": 0,
                    "FTM": 0, "FTA": 0, "OREB": 0, "DREB": 0,
                    "AST": 0, "TOV": 0, "OPP_OREB": 0,
                }
                stats_gp[team] = 0  # partidos con box-score válido
            s = stats[team]
            pts = _safe(row.get(f"{side}_SCORE", 0))
            pts_opp = _safe(row.get(f"{opp}_SCORE", 0))
            s["GP"] += 1
            s["PTS"] += pts
            s["PTS_OPP"] += pts_opp
            if pts > pts_opp:
                s["W"] += 1
            fgm_val = _safe(row.get(f"{side}_FGM"))
            if fgm_val > 0:  # solo sumar si el partido tiene box-score real
                stats_gp[team] += 1
                for stat in ["FGM", "FGA", "FG3M", "FG3A", "FTM", "FTA",
                             "OREB", "DREB", "AST", "TOV"]:
                    s[stat] += _safe(row.get(f"{side}_{stat}"))
            s["OPP_OREB"] += _safe(row.get(f"{opp}_OREB"))

    if not stats:
        return pd.DataFrame()

    rows = []
    for team, s in stats.items():
        gp = max(s["GP"], 1)
        # Para box-score stats, usar solo los partidos con datos reales
        bs_gp = max(stats_gp.get(team, 0), 1)
        fgm_pg = s["FGM"] / bs_gp
        fga_pg = s["FGA"] / bs_gp
        fg3m_pg = s["FG3M"] / bs_gp
        fg3a_pg = s["FG3A"] / bs_gp
        fta_pg = s["FTA"] / bs_gp
        oreb_pg = s["OREB"] / bs_gp
        tov_pg = s["TOV"] / bs_gp
        pts_pg = s["PTS"] / gp
        pts_opp_pg = s["PTS_OPP"] / gp

        poss = fga_pg + 0.44 * fta_pg - oreb_pg + tov_pg
        poss = max(poss, 1)
        pace = poss * 2

        rows.append({
            "TEAM_NAME": team,
            "GP": gp,
            "W": s["W"],
            "L": gp - s["W"],
            "W_PCT": s["W"] / gp,
            "FGM": fgm_pg,
            "FGA": fga_pg,
            "FG3M": fg3m_pg,
            "FG3A": fg3a_pg,
            "FTM": s["FTM"] / bs_gp,
            "FTA": fta_pg,
            "OREB": oreb_pg,
            "DREB": s["DREB"] / bs_gp,
            "AST": s["AST"] / bs_gp,
            "TOV": tov_pg,
            "FG3_PCT": fg3m_pg / fg3a_pg if fg3a_pg > 0 else 0.0,
            "PACE": pace,
            "E_OFF_RATING": (pts_pg / poss) * 100,
            "E_DEF_RATING": (pts_opp_pg / poss) * 100,
            "OPP_OREB": s["OPP_OREB"] / gp,
            "TEAM_ID": 0,
        })

    return pd.DataFrame(rows)


@st.cache_data(ttl=CACHE_DATA_TTL)
def obtener_datos_nba(temporada='2023-24', usar_persistencia=True):
    """
    Obtiene y procesa las estadísticas avanzadas desde la API de NBA.
    Si usar_persistencia=True, intenta primero desde BD (rápido) y solo llama API si está vacía.
    
    Args:
        temporada (str): Temporada a obtener en formato "YYYY-YY"
        
    Returns:
        pd.DataFrame: DataFrame con los datos de los equipos procesados
    """
    # Priorizar BD si hay datos guardados (carga mucho más rápida)
    if usar_persistencia:
        try:
            from utils.database import get_db_manager
            db = get_db_manager()
            df_cached = db.cargar_equipos(temporada)
            if not df_cached.empty:
                return df_cached
        except Exception:
            pass

    # Método 1: Intentar con requests directo
    session = requests.Session()
    retry_strategy = Retry(
        total=RETRY_TOTAL,
        backoff_factor=RETRY_BACKOFF_FACTOR,
        status_forcelist=RETRY_STATUS_FORCELIST,
        allowed_methods=["GET", "HEAD"]
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    
    # Obtener estadísticas base (necesarias para 4 Factores)
    params_base = {
        'LeagueID': NBA_LEAGUE_ID,
        'MeasureType': 'Base', 
        'PerMode': 'PerGame',      
        'Season': temporada,
        'SeasonType': NBA_DEFAULT_SEASON_TYPE,
        'PORound': '0'
    }
    
    # Obtener estadísticas avanzadas
    params_advanced = {
        'LeagueID': NBA_LEAGUE_ID,
        'MeasureType': 'Advanced', 
        'PerMode': 'PerGame',      
        'Season': temporada,
        'SeasonType': NBA_DEFAULT_SEASON_TYPE,
        'PORound': '0'
    }
    
    try:
        # Intentar método 1: requests directo
        # Primero obtener estadísticas base
        response_base = session.get(
            NBA_API_BASE_URL,
            headers=NBA_HEADERS,
            params=params_base,
            timeout=(REQUEST_CONNECT_TIMEOUT, REQUEST_READ_TIMEOUT),
            verify=True
        )
        response_base.raise_for_status()
        data_base = response_base.json()
        team_stats_base = data_base['resultSets'][0]
        df_base = pd.DataFrame(team_stats_base['rowSet'], columns=team_stats_base['headers'])
        
        # Luego obtener estadísticas avanzadas
        response_advanced = session.get(
            NBA_API_BASE_URL,
            headers=NBA_HEADERS,
            params=params_advanced,
            timeout=(REQUEST_CONNECT_TIMEOUT, REQUEST_READ_TIMEOUT),
            verify=True
        )
        response_advanced.raise_for_status()
        data_advanced = response_advanced.json()
        team_stats_advanced = data_advanced['resultSets'][0]
        df_advanced = pd.DataFrame(team_stats_advanced['rowSet'], columns=team_stats_advanced['headers'])
        
        # Combinar ambos DataFrames usando TEAM_ID como clave
        columnas_base = ['TEAM_ID', 'TEAM_NAME', 'GP', 'W', 'L', 'W_PCT', 'AST', 'TOV', 'FG3_PCT',
                         'FGM', 'FGA', 'FG3M', 'FG3A', 'FTM', 'FTA', 'OREB', 'DREB']
        columnas_base_disponibles = [col for col in columnas_base if col in df_base.columns]
        
        columnas_advanced = ['TEAM_ID', 'PACE', 'E_OFF_RATING', 'E_DEF_RATING']
        columnas_advanced_disponibles = [col for col in columnas_advanced if col in df_advanced.columns]
        
        df_nba = pd.merge(
            df_base[columnas_base_disponibles],
            df_advanced[columnas_advanced_disponibles],
            on='TEAM_ID',
            how='inner'
        )
        
        session.close()
        
    except Exception as e:
        session.close()
        
        # Método 2: Usar nba_api como alternativa
        if NBA_API_AVAILABLE:
            try:
                st.info("Intentando método alternativo con nba_api...")
                
                # Obtener estadísticas base (incluyendo datos para 4 Factores)
                stats_base = leaguedashteamstats.LeagueDashTeamStats(
                    league_id_nullable=NBA_LEAGUE_ID,
                    measure_type_detailed_defense='Base',
                    per_mode_detailed='PerGame',
                    season=temporada,
                    season_type_all_star=NBA_DEFAULT_SEASON_TYPE,
                    timeout=NBA_API_TIMEOUT
                )
                df_base = stats_base.get_data_frames()[0]
                
                # Obtener estadísticas avanzadas (PACE, Ratings)
                stats_advanced = leaguedashteamstats.LeagueDashTeamStats(
                    league_id_nullable=NBA_LEAGUE_ID,
                    measure_type_detailed_defense='Advanced',
                    per_mode_detailed='PerGame',
                    season=temporada,
                    season_type_all_star=NBA_DEFAULT_SEASON_TYPE,
                    timeout=NBA_API_TIMEOUT
                )
                df_advanced = stats_advanced.get_data_frames()[0]
                
                # Seleccionar columnas necesarias (incluyendo las de 4 Factores)
                columnas_base = ['TEAM_ID', 'TEAM_NAME', 'GP', 'W', 'L', 'W_PCT', 'AST', 'TOV', 'FG3_PCT',
                                 'FGM', 'FGA', 'FG3M', 'FG3A', 'FTM', 'FTA', 'OREB', 'DREB']
                columnas_base_disponibles = [col for col in columnas_base if col in df_base.columns]
                
                columnas_advanced = ['TEAM_ID', 'PACE', 'E_OFF_RATING', 'E_DEF_RATING']
                columnas_advanced_disponibles = [col for col in columnas_advanced if col in df_advanced.columns]
                
                # Combinar ambos DataFrames usando TEAM_ID como clave
                df_nba = pd.merge(
                    df_base[columnas_base_disponibles],
                    df_advanced[columnas_advanced_disponibles],
                    on='TEAM_ID',
                    how='inner'
                )
                
                st.success("Datos obtenidos usando nba_api")
            except Exception as e2:
                st.error(f"Ambos métodos fallaron. Error en nba_api: {type(e2).__name__}: {e2}")
                st.error(f"Error inicial en requests: {type(e).__name__}")
                # Intentar cargar datos guardados como último recurso
                if usar_persistencia:
                    try:
                        from utils.database import get_db_manager
                        db = get_db_manager()
                        df_nba = db.cargar_equipos(temporada)
                        if not df_nba.empty:
                            st.warning("Usando datos guardados debido a error en API")
                            return df_nba
                    except Exception:
                        pass
                    # Intentar JSON independientemente de si la BD devolvió vacío o lanzó excepción
                    try:
                        from utils.persistence import cargar_estadisticas_equipos
                        df_nba = cargar_estadisticas_equipos(temporada)
                        if not df_nba.empty:
                            st.warning("Usando datos guardados (JSON) debido a error en API")
                            return df_nba
                    except Exception:
                        pass
                    # Último recurso: calcular stats desde los partidos almacenados
                    df_nba = _calcular_stats_desde_partidos(temporada)
                    if not df_nba.empty:
                        st.warning("Estadísticas calculadas desde historial de partidos (sin acceso a API)")
                        return df_nba
                return pd.DataFrame()
        else:
            st.error(f"Error al obtener datos. Causa: {type(e).__name__}: {e}")
            if usar_persistencia:
                try:
                    from utils.database import get_db_manager
                    db = get_db_manager()
                    df_nba = db.cargar_equipos(temporada)
                    if not df_nba.empty:
                        st.warning("Usando datos guardados debido a error en API")
                        return df_nba
                except Exception:
                    pass
                try:
                    from utils.persistence import cargar_estadisticas_equipos
                    df_nba = cargar_estadisticas_equipos(temporada)
                    if not df_nba.empty:
                        st.warning("Usando datos guardados (JSON) debido a error en API")
                        return df_nba
                except Exception:
                    pass
            st.info("Tip: Instala nba_api ejecutando: pip install nba-api")
            df_nba = _calcular_stats_desde_partidos(temporada)
            if not df_nba.empty:
                st.warning("Estadísticas calculadas desde historial de partidos (sin acceso a API)")
                return df_nba
            return pd.DataFrame()
    
    # Guardar datos obtenidos si está habilitada la persistencia
    if usar_persistencia and not df_nba.empty:
        try:
            # Intentar guardar en base de datos primero
            from utils.database import get_db_manager
            db = get_db_manager()
            db.guardar_equipos(df_nba, temporada)
        except Exception:
            # Fallback a JSON si falla BD
            from utils.persistence import guardar_estadisticas_equipos
            guardar_estadisticas_equipos(df_nba, temporada)
    
    return df_nba

