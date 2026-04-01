"""
Acceso a datos de la NBA a través del CDN público de Akamai (cdn.nba.com).

Este módulo reemplaza las llamadas a nba_api.stats.endpoints que internamente
usan stats.nba.com — un dominio que bloquea peticiones desde servidores cloud
como Railway. El CDN de la NBA expone los mismos datos sin restricciones de IP.

Endpoints:
  - Scoreboard (hoy):  https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json
  - Box score (vivo):  https://cdn.nba.com/static/json/liveData/boxscore/boxscore_{gameId}.json
    (disponible solo cuando el partido está en curso o recién finalizado)
"""

import pandas as pd
import requests
from datetime import datetime
from typing import Optional

_SCOREBOARD_URL = (
    "https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json"
)
_BOXSCORE_URL = (
    "https://cdn.nba.com/static/json/liveData/boxscore/boxscore_{game_id}.json"
)
_TIMEOUT = 10


def get_scoreboard(date_str: str = None) -> dict:
    """
    Retorna el scoreboard de hoy con la misma estructura que
    scoreboardv3.ScoreboardV3().get_dict().

    El parámetro date_str se acepta por compatibilidad pero se ignora:
    el CDN solo expone el día actual. Para fechas pasadas se retorna
    {"scoreboard": {"games": []}} para que el código llamador lo maneje.
    """
    hoy = datetime.now().strftime("%Y-%m-%d")
    if date_str and date_str != hoy:
        return {"scoreboard": {"games": []}}

    r = requests.get(_SCOREBOARD_URL, timeout=_TIMEOUT)
    r.raise_for_status()
    return r.json()


def get_live_team_stats(game_id: str) -> Optional[dict]:
    """
    Retorna estadísticas de equipo del partido indicado mientras está en curso
    o justo después de finalizar.

    Retorna None si el partido aún no ha empezado (CDN devuelve 403 en pre-game).

    Estructura de retorno:
        {
            "period": int,
            "home":    {"score": int, "fg_pct": float, "fg3_pct": float},
            "visitor": {"score": int, "fg_pct": float, "fg3_pct": float},
        }
    """
    try:
        r = requests.get(
            _BOXSCORE_URL.format(game_id=game_id), timeout=_TIMEOUT
        )
        r.raise_for_status()
    except Exception:
        return None

    g = r.json().get("game", {})

    def _team_stats(team: dict) -> dict:
        s = team.get("statistics", {})
        return {
            "score":   int(team.get("score", 0) or 0),
            "fg_pct":  float(s.get("fieldGoalsPercentage") or 0.47),
            "fg3_pct": float(s.get("threePointersPercentage") or 0.35),
        }

    return {
        "period":  int(g.get("period", 0) or 0),
        "home":    _team_stats(g.get("homeTeam", {})),
        "visitor": _team_stats(g.get("awayTeam", {})),
    }


def get_box_score_teams(game_id: str) -> Optional[dict]:
    """
    Retorna estadísticas de equipo con el mismo esquema que producía
    obtener_box_score_en_vivo() en live_data_fetcher.py:
        {
            "game_id": str,
            "home":    {"team_name", "team_city", "fg_pct", "fg3_pct", "pts", ...},
            "visitor": {...},
            "timestamp": str,
        }

    Retorna None si el box score no está disponible (partido no iniciado).
    """
    try:
        r = requests.get(
            _BOXSCORE_URL.format(game_id=game_id), timeout=_TIMEOUT
        )
        r.raise_for_status()
    except Exception:
        return None

    g = r.json().get("game", {})

    def _parse(team: dict) -> dict:
        s = team.get("statistics", {})
        return {
            "team_name": team.get("teamName", ""),
            "team_city": team.get("teamCity", ""),
            "pts":        int(team.get("score", 0) or 0),
            "fgm":        int(s.get("fieldGoalsMade", 0) or 0),
            "fga":        int(s.get("fieldGoalsAttempted", 0) or 0),
            "fg_pct":     float(s.get("fieldGoalsPercentage") or 0),
            "fg3m":       int(s.get("threePointersMade", 0) or 0),
            "fg3a":       int(s.get("threePointersAttempted", 0) or 0),
            "fg3_pct":    float(s.get("threePointersPercentage") or 0),
            "ftm":        int(s.get("freeThrowsMade", 0) or 0),
            "fta":        int(s.get("freeThrowsAttempted", 0) or 0),
            "ft_pct":     float(s.get("freeThrowsPercentage") or 0),
            "oreb":       int(s.get("reboundsOffensive", 0) or 0),
            "dreb":       int(s.get("reboundsDefensive", 0) or 0),
            "reb":        int(s.get("reboundsTotal", 0) or 0),
            "ast":        int(s.get("assists", 0) or 0),
            "tov":        int(s.get("turnovers", 0) or 0),
            "stl":        int(s.get("steals", 0) or 0),
            "blk":        int(s.get("blocks", 0) or 0),
            "pf":         int(s.get("foulsPersonal", 0) or 0),
            "plus_minus": float(s.get("plusMinusPoints", 0) or 0),
        }

    return {
        "game_id":   game_id,
        "home":      _parse(g.get("homeTeam", {})),
        "visitor":   _parse(g.get("awayTeam", {})),
        "timestamp": datetime.now().isoformat(),
    }


def get_player_stats_df(game_id: str) -> pd.DataFrame:
    """
    Retorna un DataFrame con estadísticas por jugador, compatible con las
    columnas que producía boxscoretraditionalv2.get_data_frames()[0]:
        PLAYER_NAME, TEAM_ABBREVIATION, MIN, PTS, REB, AST, STL, BLK, FG_PCT

    Retorna DataFrame vacío si el box score no está disponible.
    """
    try:
        r = requests.get(
            _BOXSCORE_URL.format(game_id=game_id), timeout=_TIMEOUT
        )
        r.raise_for_status()
    except Exception:
        return pd.DataFrame()

    g = r.json().get("game", {})
    rows = []

    for team in [g.get("homeTeam", {}), g.get("awayTeam", {})]:
        abbr = team.get("teamTricode", "")
        for p in team.get("players", []):
            if not p.get("played", "0") == "1":
                continue
            s = p.get("statistics", {})
            # minutesCalculated tiene formato "PT30M" → convertir a "30"
            min_raw = p.get("statistics", {}).get("minutesCalculated", "PT0M")
            min_str = min_raw.replace("PT", "").replace("M", "") if min_raw else "0"
            rows.append({
                "PLAYER_NAME":       p.get("name", ""),
                "TEAM_ABBREVIATION": abbr,
                "MIN":               min_str,
                "PTS":               int(s.get("points", 0) or 0),
                "REB":               int(s.get("reboundsTotal", 0) or 0),
                "AST":               int(s.get("assists", 0) or 0),
                "STL":               int(s.get("steals", 0) or 0),
                "BLK":               int(s.get("blocks", 0) or 0),
                "FG_PCT":            float(s.get("fieldGoalsPercentage") or 0),
            })

    return pd.DataFrame(rows)
