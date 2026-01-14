"""
Módulo para obtener resultados históricos de partidos de la NBA
"""

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import streamlit as st
from datetime import datetime, timedelta

from config import (
    NBA_HEADERS,
    REQUEST_CONNECT_TIMEOUT,
    REQUEST_READ_TIMEOUT,
    NBA_API_TIMEOUT,
    NBA_LEAGUE_ID,
    NBA_DEFAULT_SEASON_TYPE,
    CACHE_DATA_TTL
)

try:
    from nba_api.stats.endpoints import scoreboardv2, teamgamelog
    from nba_api.stats.static import teams
    NBA_API_AVAILABLE = True
except ImportError:
    NBA_API_AVAILABLE = False


@st.cache_data(ttl=CACHE_DATA_TTL)
def obtener_resultados_temporada(temporada='2023-24', usar_persistencia=True):
    """
    Obtiene todos los resultados de partidos de la temporada.
    
    Args:
        temporada (str): Temporada a obtener en formato "YYYY-YY"
        
    Returns:
        pd.DataFrame: DataFrame con resultados de partidos
    """
    resultados = []
    
    if not NBA_API_AVAILABLE:
        st.warning("⚠️ nba_api no está disponible. Instala con: pip install nba-api")
        return pd.DataFrame()
    
    try:
        # Obtener lista de equipos
        equipos_nba = teams.get_teams()
        team_ids = {team['id']: team['abbreviation'] for team in equipos_nba}
        
        # Obtener resultados de cada equipo (todos los equipos para mayor precisión)
        for team_id, team_abbr in team_ids.items():
            try:
                # Obtener log de partidos del equipo
                game_log = teamgamelog.TeamGameLog(
                    team_id=team_id,
                    season=temporada,
                    season_type_all_star=NBA_DEFAULT_SEASON_TYPE,
                    timeout=NBA_API_TIMEOUT
                )
                df_log = game_log.get_data_frames()[0]
                
                if df_log.empty:
                    continue
                
                # Procesar cada partido
                for _, partido in df_log.iterrows():
                    game_id = partido.get('Game_ID', '')
                    game_date = partido.get('GAME_DATE', '')
                    matchup = partido.get('MATCHUP', '')
                    wl = partido.get('WL', '')
                    pts = partido.get('PTS', 0)
                    
                    # Parsear matchup (formato: "LAL @ GSW" o "GSW vs. LAL")
                    if '@' in matchup:
                        visitor_abbr, home_abbr = matchup.split(' @ ')
                        is_home = False
                    elif 'vs.' in matchup:
                        home_abbr, visitor_abbr = matchup.split(' vs. ')
                        is_home = True
                    else:
                        continue
                    
                    # Obtener nombre completo del equipo
                    home_team = None
                    visitor_team = None
                    for team in equipos_nba:
                        if team['abbreviation'] == home_abbr.strip():
                            home_team = team['full_name']
                        if team['abbreviation'] == visitor_abbr.strip():
                            visitor_team = team['full_name']
                    
                    if not home_team or not visitor_team:
                        continue
                    
                    # Determinar puntuaciones
                    if is_home:
                        home_score = pts
                        visitor_score = None  # Necesitamos obtenerlo del otro equipo
                    else:
                        visitor_score = pts
                        home_score = None
                    
                    # Buscar partido correspondiente para obtener ambas puntuaciones
                    resultado = {
                        'GAME_ID': game_id,
                        'GAME_DATE': game_date,
                        'HOME_TEAM': home_team,
                        'VISITOR_TEAM': visitor_team,
                        'HOME_ABBR': home_abbr.strip(),
                        'VISITOR_ABBR': visitor_abbr.strip(),
                        'HOME_SCORE': home_score,
                        'VISITOR_SCORE': visitor_score,
                        'RESULT': wl
                    }
                    
                    # Buscar si ya existe este partido en resultados
                    partido_existente = None
                    for i, res in enumerate(resultados):
                        if res['GAME_ID'] == game_id:
                            partido_existente = i
                            break
                    
                    if partido_existente is not None:
                        # Completar información del partido existente
                        if resultados[partido_existente]['HOME_SCORE'] is None:
                            resultados[partido_existente]['HOME_SCORE'] = home_score
                        if resultados[partido_existente]['VISITOR_SCORE'] is None:
                            resultados[partido_existente]['VISITOR_SCORE'] = visitor_score
                    else:
                        resultados.append(resultado)
                
            except Exception as e:
                # Continuar con el siguiente equipo si hay error
                continue
        
        # Convertir a DataFrame
        if resultados:
            df_resultados = pd.DataFrame(resultados)
            # Eliminar duplicados
            df_resultados = df_resultados.drop_duplicates(subset=['GAME_ID'], keep='first')
            # Filtrar partidos con puntuaciones completas
            df_resultados = df_resultados[
                (df_resultados['HOME_SCORE'].notna()) & 
                (df_resultados['VISITOR_SCORE'].notna())
            ]
            
            # Guardar resultados si está habilitada la persistencia
            if usar_persistencia:
                from utils.persistence import guardar_resultados_partidos
                guardar_resultados_partidos(df_resultados, temporada)
            
            return df_resultados
        else:
            return pd.DataFrame()
            
    except Exception as e:
        st.error(f"Error al obtener resultados: {type(e).__name__}: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=CACHE_DATA_TTL)
def obtener_resultados_simplificado(temporada='2023-24', usar_persistencia=True):
    """
    Versión simplificada que obtiene resultados usando el scoreboard.
    Más rápido pero puede tener menos datos históricos.
    
    Args:
        temporada (str): Temporada a obtener
        
    Returns:
        pd.DataFrame: DataFrame con resultados de partidos
    """
    if not NBA_API_AVAILABLE:
        return pd.DataFrame()
    
    resultados = []
    
    try:
        # Obtener partidos de los últimos días (método más simple)
        # Para una implementación completa, necesitaríamos iterar sobre toda la temporada
        # Por ahora, obtenemos partidos recientes como ejemplo
        
        # Obtener lista de equipos para mapeo
        equipos_nba = teams.get_teams()
        team_abbr_to_name = {team['abbreviation']: team['full_name'] for team in equipos_nba}
        
        # Obtener partidos de los últimos días
        # NOTA: Actualmente se obtienen los últimos 30 días para evitar sobrecargar la API
        # Para mayor precisión del Elo, se recomienda usar toda la temporada con obtener_resultados_temporada()
        fecha_inicio = datetime.now() - timedelta(days=30)
        fecha_actual = datetime.now()
        
        fecha_iter = fecha_inicio
        while fecha_iter <= fecha_actual:
            fecha_str = fecha_iter.strftime('%Y-%m-%d')
            try:
                scoreboard = scoreboardv2.ScoreboardV2(game_date=fecha_str)
                data = scoreboard.get_dict()
                
                if 'resultSets' in data and len(data['resultSets']) > 0:
                    juegos = data['resultSets'][0]['rowSet']
                    
                    for juego in juegos:
                        game_id = juego[2] if len(juego) > 2 else None
                        game_date = fecha_str
                        visitor_abbr = juego[4] if len(juego) > 4 else ''
                        home_abbr = juego[6] if len(juego) > 6 else ''
                        visitor_score = juego[9] if len(juego) > 9 else None
                        home_score = juego[10] if len(juego) > 10 else None
                        game_status = juego[3] if len(juego) > 3 else ''
                        
                        # Solo incluir partidos finalizados
                        if game_status == 'Final' and visitor_score is not None and home_score is not None:
                            visitor_team = team_abbr_to_name.get(visitor_abbr, visitor_abbr)
                            home_team = team_abbr_to_name.get(home_abbr, home_abbr)
                            
                            resultados.append({
                                'GAME_ID': game_id,
                                'GAME_DATE': game_date,
                                'HOME_TEAM': home_team,
                                'VISITOR_TEAM': visitor_team,
                                'HOME_ABBR': home_abbr,
                                'VISITOR_ABBR': visitor_abbr,
                                'HOME_SCORE': home_score,
                                'VISITOR_SCORE': visitor_score
                            })
            except:
                pass
            
            fecha_iter += timedelta(days=1)
        
        if resultados:
            df_resultados = pd.DataFrame(resultados)
            df_resultados = df_resultados.drop_duplicates(subset=['GAME_ID'], keep='first')
            
            # Guardar resultados si está habilitada la persistencia
            if usar_persistencia:
                from utils.persistence import guardar_resultados_partidos
                guardar_resultados_partidos(df_resultados, temporada)
            
            return df_resultados
        else:
            return pd.DataFrame()
            
    except Exception as e:
        return pd.DataFrame()

