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

