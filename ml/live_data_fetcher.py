"""
Live Data Fetcher - Obtiene datos en vivo desde la NBA API.

Polls del scoreboard para detectar partidos en progreso y obtiene
box scores actualizados para alimentar el modelo de predicción en vivo.
"""

import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, Optional, List
import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def obtener_partidos_en_vivo(game_date: str = None) -> List[Dict]:
    """
    Obtiene la lista de partidos del día con su estado.

    Args:
        game_date: Fecha en formato YYYY-MM-DD. Si None, usa hoy.

    Returns:
        Lista de dicts con info de cada partido.
    """
    if game_date is None:
        game_date = datetime.now().strftime("%Y-%m-%d")

    try:
        from utils.nba_cdn import get_scoreboard
        data = get_scoreboard(game_date)
        games = data.get("scoreboard", {}).get("games", [])

        result = []
        for game in games:
            home = game.get("homeTeam", {}) or {}
            away = game.get("awayTeam", {}) or {}

            result.append(
                {
                    "game_id": game.get("gameId"),
                    "game_date": game_date,
                    "home_team": home.get("teamName", ""),
                    "home_abbr": home.get("teamCity", ""),
                    "home_score": home.get("score", 0),
                    "visitor_team": away.get("teamName", ""),
                    "visitor_abbr": away.get("teamCity", ""),
                    "visitor_score": away.get("score", 0),
                    "game_status": game.get("gameStatus", 0),
                    "game_status_text": game.get("gameStatusText", ""),
                    "period": game.get("period", 0),
                    "game_clock": game.get("gameClock", ""),
                    "arena": game.get("arenaName", ""),
                }
            )

        return result

    except Exception as e:
        print(f"Error obteniendo scoreboard: {e}")
        return []


def obtener_box_score_en_vivo(game_id: str) -> Optional[Dict]:
    """
    Obtiene el box score de un partido en vivo.

    Args:
        game_id: ID del partido.

    Returns:
        dict con stats del partido o None si falla.
    """
    try:
        from utils.nba_cdn import get_box_score_teams
        return get_box_score_teams(game_id)
    except Exception as e:
        print(f"Error obteniendo box score {game_id}: {e}")
        return None


def parsear_para_prediccion_en_vivo(
    scoreboard_data: Dict, box_score_data: Dict = None
) -> Optional[Dict]:
    """
    Parsea datos del scoreboard y box score para alimentar el modelo en vivo.

    Returns:
        dict con parámetros para predecir_en_vivo()
    """
    if not scoreboard_data:
        return None

    game_status = scoreboard_data.get("game_status", 0)
    if game_status != 2:
        return None

    period = scoreboard_data.get("period", 1)
    period = min(period, 3)

    home_score = int(scoreboard_data.get("home_score", 0) or 0)
    visitor_score = int(scoreboard_data.get("visitor_score", 0) or 0)

    home_fg_pct = 0.47
    visitor_fg_pct = 0.47

    if box_score_data:
        if box_score_data.get("home") and box_score_data["home"].get("fg_pct"):
            home_fg_pct = float(box_score_data["home"]["fg_pct"])
        if box_score_data.get("visitor") and box_score_data["visitor"].get("fg_pct"):
            visitor_fg_pct = float(box_score_data["visitor"]["fg_pct"])

    return {
        "quarter": period,
        "home_score": home_score,
        "visitor_score": visitor_score,
        "home_fg_pct": home_fg_pct,
        "visitor_fg_pct": visitor_fg_pct,
        "home_team": scoreboard_data.get("home_team", ""),
        "visitor_team": scoreboard_data.get("visitor_team", ""),
        "game_id": scoreboard_data.get("game_id", ""),
    }


def monitorear_partidos_en_vivo(callback=None, interval_seconds=30):
    """
    Monitorea partidos en vivo continuamente.

    Args:
        callback: Función que recibe dict con datos del partido en vivo.
        interval_seconds: Segundos entre cada polling.
    """
    print(f"Iniciando monitoreo de partidos en vivo (cada {interval_seconds}s)...")

    while True:
        try:
            game_date = datetime.now().strftime("%Y-%m-%d")
            partidos = obtener_partidos_en_vivo(game_date)

            en_vivo = [p for p in partidos if p.get("game_status") == 2]

            for partido in en_vivo:
                game_id = partido.get("game_id")
                box_score = obtener_box_score_en_vivo(game_id)

                datos = parsear_para_prediccion_en_vivo(partido, box_score)
                if datos and callback:
                    callback(datos)

            time.sleep(interval_seconds)

        except KeyboardInterrupt:
            print("Monitoreo detenido.")
            break
        except Exception as e:
            print(f"Error en monitoreo: {e}")
            time.sleep(interval_seconds)


if __name__ == "__main__":
    print("=== NBA Live Data Fetcher ===")
    game_date = datetime.now().strftime("%Y-%m-%d")
    print(f"Fecha: {game_date}")

    partidos = obtener_partidos_en_vivo(game_date)
    if partidos:
        print(f"\nPartidos encontrados: {len(partidos)}")
        for p in partidos:
            status_text = {1: "Pre-game", 2: "En Vivo", 3: "Finalizado"}.get(
                p.get("game_status"), "Desconocido"
            )
            print(f"  {p['visitor_team']} @ {p['home_team']} - {status_text}")
            print(f"    Marcador: {p['visitor_score']}-{p['home_score']}")
            print(f"    Periodo: {p['period']} | Tiempo: {p['game_clock']}")

            if p.get("game_status") == 2:
                bs = obtener_box_score_en_vivo(p["game_id"])
                if bs:
                    if bs.get("home"):
                        h = bs["home"]
                        print(f"    Home FG%: {h.get('fg_pct', 0):.3f}")
                    if bs.get("visitor"):
                        v = bs["visitor"]
                        print(f"    Visitor FG%: {v.get('fg_pct', 0):.3f}")
    else:
        print("No hay partidos hoy.")
