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
    from nba_api.stats.endpoints import scoreboardv2, scoreboardv3, teamgamelog, leaguegamefinder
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
        st.warning("nba_api no está disponible. Instala con: pip install nba-api")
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


def obtener_resultados_temporada_completa(temporada='2023-24', db_manager=None):
    """
    Obtiene todos los partidos finalizados de una temporada usando LeagueGameFinder.
    Mucho más rápido que iterar equipo por equipo. Intenta cargar desde DB primero.

    Args:
        temporada: Temporada en formato "YYYY-YY"
        db_manager: Instancia de DB manager para cache (opcional)

    Returns:
        pd.DataFrame con columnas: GAME_ID, GAME_DATE, HOME_TEAM, VISITOR_TEAM,
                                    HOME_ABBR, VISITOR_ABBR, HOME_SCORE, VISITOR_SCORE
    """
    if db_manager:
        try:
            cached = db_manager.cargar_partidos(temporada)
            if not cached.empty and len(cached) > 100:
                return cached
        except Exception:
            pass

    if not NBA_API_AVAILABLE:
        return pd.DataFrame()

    try:
        equipos_nba = teams.get_teams()
        abbr_to_name = {t["abbreviation"]: t["full_name"] for t in equipos_nba}

        finder = leaguegamefinder.LeagueGameFinder(
            season_nullable=temporada,
            season_type_nullable=NBA_DEFAULT_SEASON_TYPE,
            league_id_nullable=NBA_LEAGUE_ID,
            timeout=NBA_API_TIMEOUT,
        )
        df = finder.get_data_frames()[0]

        if df.empty:
            return pd.DataFrame()

        df = df[df["GAME_ID"].notna()].copy()
        df["GAME_DATE"] = pd.to_datetime(df["GAME_DATE"])
        df = df.sort_values("GAME_DATE")

        _BOX_STATS = ["FGM", "FGA", "FG3M", "FG3A", "FTM", "FTA",
                      "OREB", "DREB", "REB", "AST", "TOV", "STL", "BLK", "PF"]

        games = {}
        for _, row in df.iterrows():
            gid = row["GAME_ID"]
            matchup = row.get("MATCHUP", "")
            abbr = row.get("TEAM_ABBREVIATION", "")
            pts = row.get("PTS", 0)

            if gid not in games:
                games[gid] = {"GAME_ID": gid, "GAME_DATE": row["GAME_DATE"]}

            if "vs." in matchup:
                games[gid]["HOME_ABBR"] = abbr
                games[gid]["HOME_SCORE"] = pts
                games[gid]["HOME_TEAM"] = abbr_to_name.get(abbr, abbr)
                for s in _BOX_STATS:
                    games[gid][f"HOME_{s}"] = row.get(s, 0)
            elif "@" in matchup:
                games[gid]["VISITOR_ABBR"] = abbr
                games[gid]["VISITOR_SCORE"] = pts
                games[gid]["VISITOR_TEAM"] = abbr_to_name.get(abbr, abbr)
                for s in _BOX_STATS:
                    games[gid][f"VISITOR_{s}"] = row.get(s, 0)

        rows = [
            g for g in games.values()
            if all(k in g for k in ("HOME_TEAM", "VISITOR_TEAM", "HOME_SCORE", "VISITOR_SCORE"))
        ]

        if not rows:
            return pd.DataFrame()

        resultado = pd.DataFrame(rows)
        resultado["GAME_DATE"] = pd.to_datetime(resultado["GAME_DATE"])
        resultado = resultado.sort_values("GAME_DATE").reset_index(drop=True)

        if db_manager:
            try:
                db_manager.guardar_partidos(resultado, temporada)
            except Exception:
                pass

        return resultado

    except Exception:
        return pd.DataFrame()


def obtener_partidos_hoy_finalizados():
    """
    Obtiene los partidos de hoy que ya finalizaron (gameStatus == 3) desde ScoreboardV3.
    Mismo esquema que el resto de resultados: GAME_ID, GAME_DATE, HOME_TEAM, VISITOR_TEAM,
    HOME_ABBR, VISITOR_ABBR, HOME_SCORE, VISITOR_SCORE.

    Returns:
        pd.DataFrame con partidos finalizados de hoy, o vacío si no hay o falla.
    """
    try:
        from utils.nba_cdn import get_scoreboard
        data = get_scoreboard()
        games = data.get("scoreboard", {}).get("games", [])

        rows = []
        for juego in games:
            if juego.get("gameStatus") != 3:
                continue
            game_id = juego.get("gameId")
            home = juego.get("homeTeam", {})
            away = juego.get("awayTeam", {})

            home_name = f"{home.get('teamCity', '')} {home.get('teamName', '')}".strip()
            away_name = f"{away.get('teamCity', '')} {away.get('teamName', '')}".strip()
            if not home_name and home.get("teamTricode"):
                home_name = next(
                    (t["full_name"] for t in teams.get_teams() if t["abbreviation"] == home.get("teamTricode")),
                    home.get("teamTricode", ""),
                )
            if not away_name and away.get("teamTricode"):
                away_name = next(
                    (t["full_name"] for t in teams.get_teams() if t["abbreviation"] == away.get("teamTricode")),
                    away.get("teamTricode", ""),
                )

            home_score = home.get("score")
            visitor_score = away.get("score")
            if home_score is None or visitor_score is None:
                continue

            rows.append({
                "GAME_ID": game_id,
                "GAME_DATE": hoy_str,
                "HOME_TEAM": home_name,
                "VISITOR_TEAM": away_name,
                "HOME_ABBR": home.get("teamTricode", ""),
                "VISITOR_ABBR": away.get("teamTricode", ""),
                "HOME_SCORE": int(home_score),
                "VISITOR_SCORE": int(visitor_score),
            })

        if not rows:
            return pd.DataFrame()

        df = pd.DataFrame(rows)
        df["GAME_DATE"] = pd.to_datetime(df["GAME_DATE"])
        return df

    except Exception:
        return pd.DataFrame()
