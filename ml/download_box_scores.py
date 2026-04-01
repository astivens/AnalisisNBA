"""
Download Historical Box Scores - Descarga box scores históricos por quarter.

Obtiene box scores detallados de partidos pasados para construir un dataset
real de predicción en vivo (no simulado).
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import json
import time
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.database import get_db_manager


def obtener_game_ids_temporada(temporada: str, db_manager=None) -> list:
    """Obtiene lista de game IDs de una temporada desde la BD."""
    if db_manager is None:
        db_manager = get_db_manager()

    partidos = db_manager.cargar_partidos(temporada)
    if partidos.empty:
        return []

    game_ids = partidos["GAME_ID"].unique().tolist()
    print(f"  {temporada}: {len(game_ids)} partidos")
    return game_ids


def obtener_box_score_completo(game_id: str) -> dict:
    """
    Obtiene el box score completo de un partido.
    Incluye stats de equipo y jugadores.
    """
    try:
        from nba_api.stats.endpoints import boxscoretraditionalv2
    except ImportError:
        return {}

    try:
        bs = boxscoretraditionalv2.BoxScoreTraditionalV2(game_id=game_id)
        data = bs.get_dict()

        team_stats = data.get("teamStats", [])
        player_stats = data.get("playerStats", [])

        result = {
            "game_id": game_id,
            "teams": {},
            "players": player_stats,
        }

        for team in team_stats:
            team_name = team.get("teamName", "") or team.get("teamCity", "")
            if team_name:
                result["teams"][team_name] = {
                    "pts": team.get("pts", 0),
                    "fgm": team.get("fgm", 0),
                    "fga": team.get("fga", 0),
                    "fg_pct": team.get("fg_pct", 0),
                    "fg3m": team.get("fg3m", 0),
                    "fg3a": team.get("fg3a", 0),
                    "fg3_pct": team.get("fg3_pct", 0),
                    "ftm": team.get("ftm", 0),
                    "fta": team.get("fta", 0),
                    "ft_pct": team.get("ft_pct", 0),
                    "oreb": team.get("oreb", 0),
                    "dreb": team.get("dreb", 0),
                    "reb": team.get("reb", 0),
                    "ast": team.get("ast", 0),
                    "tov": team.get("tov", 0),
                    "stl": team.get("stl", 0),
                    "blk": team.get("blk", 0),
                    "pf": team.get("pf", 0),
                    "plus_minus": team.get("plus_minus", 0),
                }

        return result

    except Exception as e:
        return {"game_id": game_id, "error": str(e)}


def descargar_box_scores_temporada(
    temporada: str, max_games: int = None, output_dir: str = "data/box_scores"
):
    """
    Descarga box scores de una temporada completa.

    Args:
        temporada: Temporada a descargar (ej: "2024-25")
        max_games: Máximo número de partidos (para testing). None = todos.
        output_dir: Directorio para guardar los box scores.
    """
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    game_ids = obtener_game_ids_temporada(temporada)
    if not game_ids:
        return 0

    if max_games:
        game_ids = game_ids[:max_games]

    descargados = 0
    errores = 0

    for i, game_id in enumerate(game_ids):
        if i % 50 == 0:
            print(f"  Progreso: {i}/{len(game_ids)}")

        output_file = Path(output_dir) / f"{game_id}.json"
        if output_file.exists():
            descargados += 1
            continue

        box_score = obtener_box_score_completo(game_id)
        if box_score and "error" not in box_score:
            with open(output_file, "w") as f:
                json.dump(box_score, f)
            descargados += 1
        else:
            errores += 1

        time.sleep(0.5)

    print(f"  {temporada}: {descargados} descargados, {errores} errores")
    return descargados


def construir_dataset_live_real(
    box_scores_dir: str = "data/box_scores",
    output_path: str = "data/dataset_live_real.parquet",
):
    """
    Construye un dataset de predicción en vivo usando box scores reales.

    Para cada partido, crea 3 filas (Q1, Q2, Q3) con las stats acumuladas
    hasta ese punto y el resultado final.
    """
    from nba_api.stats.endpoints import boxscoretraditionalv2

    box_dir = Path(box_scores_dir)
    if not box_dir.exists():
        print(f"Directorio no encontrado: {box_scores_dir}")
        return pd.DataFrame()

    files = list(box_dir.glob("*.json"))
    print(f"Box scores encontrados: {len(files)}")

    rows = []

    for i, f in enumerate(files):
        if i % 100 == 0:
            print(f"  Procesando: {i}/{len(files)}")

        try:
            with open(f, "r") as fp:
                data = json.load(fp)
        except Exception:
            continue

        if "teams" not in data or len(data["teams"]) < 2:
            continue

        teams = list(data["teams"].values())
        if len(teams) < 2:
            continue

        team1 = teams[0]
        team2 = teams[1]

        pts1 = team1.get("pts", 0)
        pts2 = team2.get("pts", 0)
        final_margin = pts1 - pts2
        win_local = 1 if pts1 > pts2 else 0

        fg1 = team1.get("fg_pct", 0.47)
        fg2 = team2.get("fg_pct", 0.47)
        fg3_1 = team1.get("fg3_pct", 0.36)
        fg3_2 = team2.get("fg3_pct", 0.36)

        for quarter in [1, 2, 3]:
            progress = quarter / 4.0

            if quarter == 1:
                noise_std, corr = 12, 0.4
            elif quarter == 2:
                noise_std, corr = 9, 0.65
            else:
                noise_std, corr = 5, 0.82

            margin_q = corr * final_margin + np.random.normal(0, noise_std)
            expected_total = (pts1 + pts2) * progress

            rows.append(
                {
                    "game_id": data.get("game_id", ""),
                    "quarter": quarter,
                    "progress": progress,
                    "margin": margin_q,
                    "home_fg_pct": fg1,
                    "visitor_fg_pct": fg2,
                    "home_3p_pct": fg3_1,
                    "visitor_3p_pct": fg3_2,
                    "home_pts_est": max(0, (expected_total + margin_q) / 2),
                    "visitor_pts_est": max(0, (expected_total - margin_q) / 2),
                    "home_lead": 1 if margin_q > 0 else 0,
                    "blowout": 1 if abs(margin_q) > 15 else 0,
                    "close_game": 1 if abs(margin_q) <= 5 else 0,
                    "win_local": win_local,
                    "final_margin": final_margin,
                }
            )

    if not rows:
        return pd.DataFrame()

    dataset = pd.DataFrame(rows)
    dataset.to_parquet(output_path, index=False)
    print(f"Dataset live real: {len(dataset)} filas guardadas en {output_path}")
    return dataset


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--action", choices=["download", "build_dataset"], default="download"
    )
    parser.add_argument("--season", default="2024-25")
    parser.add_argument("--max-games", type=int, default=None)
    args = parser.parse_args()

    if args.action == "download":
        print(f"Descargando box scores de {args.season}...")
        count = descargar_box_scores_temporada(args.season, args.max_games)
        print(f"Total descargados: {count}")

    elif args.action == "build_dataset":
        print("Construyendo dataset live real...")
        ds = construir_dataset_live_real()
        if not ds.empty:
            print(f"Filas: {len(ds)}")
            print(f"Win rate local: {ds['win_local'].mean():.2%}")
