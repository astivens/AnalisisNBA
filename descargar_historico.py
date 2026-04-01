"""
Script para descargar y guardar datos históricos de la NBA desde 2020.
Obtiene resultados de partidos y estadísticas por equipo usando LeagueGameFinder.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
from datetime import datetime
from nba_api.stats.endpoints import leaguegamefinder
from nba_api.stats.static import teams as nba_teams
from config import NBA_LEAGUE_ID, NBA_DEFAULT_SEASON_TYPE, NBA_API_TIMEOUT
from utils.database import get_db_manager

TEMPORADAS = [
    "2020-21",
    "2021-22",
    "2022-23",
    "2023-24",
    "2024-25",
    "2025-26",
]


def obtener_gamelogs_temporada(temporada):
    """Obtiene todos los game logs de una temporada."""
    print(f"  Descargando {temporada}...")
    try:
        finder = leaguegamefinder.LeagueGameFinder(
            season_nullable=temporada,
            season_type_nullable=NBA_DEFAULT_SEASON_TYPE,
            league_id_nullable=NBA_LEAGUE_ID,
            timeout=NBA_API_TIMEOUT,
        )
        df = finder.get_data_frames()[0]
        if df.empty:
            print(f"    Sin datos para {temporada}")
            return pd.DataFrame()

        equipos = nba_teams.get_teams()
        abbr_to_name = {t["abbreviation"]: t["full_name"] for t in equipos}

        df = df[df["GAME_ID"].notna()].copy()
        df["GAME_DATE"] = pd.to_datetime(df["GAME_DATE"])
        df = df.sort_values("GAME_DATE")

        games = {}
        for _, row in df.iterrows():
            gid = row["GAME_ID"]
            matchup = row.get("MATCHUP", "")
            abbr = row.get("TEAM_ABBREVIATION", "")
            team_name = abbr_to_name.get(abbr, abbr)

            if gid not in games:
                games[gid] = {
                    "GAME_ID": gid,
                    "GAME_DATE": row["GAME_DATE"],
                }

            if "vs." in matchup:
                games[gid]["HOME_TEAM"] = team_name
                games[gid]["HOME_ABBR"] = abbr
                games[gid]["HOME_SCORE"] = row.get("PTS", 0)
                games[gid]["HOME_FGM"] = row.get("FGM", 0)
                games[gid]["HOME_FGA"] = row.get("FGA", 0)
                games[gid]["HOME_FG3M"] = row.get("FG3M", 0)
                games[gid]["HOME_FG3A"] = row.get("FG3A", 0)
                games[gid]["HOME_FTM"] = row.get("FTM", 0)
                games[gid]["HOME_FTA"] = row.get("FTA", 0)
                games[gid]["HOME_OREB"] = row.get("OREB", 0)
                games[gid]["HOME_DREB"] = row.get("DREB", 0)
                games[gid]["HOME_REB"] = row.get("REB", 0)
                games[gid]["HOME_AST"] = row.get("AST", 0)
                games[gid]["HOME_TOV"] = row.get("TOV", 0)
                games[gid]["HOME_STL"] = row.get("STL", 0)
                games[gid]["HOME_BLK"] = row.get("BLK", 0)
                games[gid]["HOME_PF"] = row.get("PF", 0)
            elif "@" in matchup:
                games[gid]["VISITOR_TEAM"] = team_name
                games[gid]["VISITOR_ABBR"] = abbr
                games[gid]["VISITOR_SCORE"] = row.get("PTS", 0)
                games[gid]["VISITOR_FGM"] = row.get("FGM", 0)
                games[gid]["VISITOR_FGA"] = row.get("FGA", 0)
                games[gid]["VISITOR_FG3M"] = row.get("FG3M", 0)
                games[gid]["VISITOR_FG3A"] = row.get("FG3A", 0)
                games[gid]["VISITOR_FTM"] = row.get("FTM", 0)
                games[gid]["VISITOR_FTA"] = row.get("FTA", 0)
                games[gid]["VISITOR_OREB"] = row.get("OREB", 0)
                games[gid]["VISITOR_DREB"] = row.get("DREB", 0)
                games[gid]["VISITOR_REB"] = row.get("REB", 0)
                games[gid]["VISITOR_AST"] = row.get("AST", 0)
                games[gid]["VISITOR_TOV"] = row.get("TOV", 0)
                games[gid]["VISITOR_STL"] = row.get("STL", 0)
                games[gid]["VISITOR_BLK"] = row.get("BLK", 0)
                games[gid]["VISITOR_PF"] = row.get("PF", 0)

        rows = [
            g
            for g in games.values()
            if all(
                k in g
                for k in ("HOME_TEAM", "VISITOR_TEAM", "HOME_SCORE", "VISITOR_SCORE")
            )
        ]

        if not rows:
            return pd.DataFrame()

        resultado = pd.DataFrame(rows)
        resultado["GAME_DATE"] = pd.to_datetime(resultado["GAME_DATE"])
        resultado = resultado.sort_values("GAME_DATE").reset_index(drop=True)
        print(f"    {len(resultado)} partidos")
        return resultado

    except Exception as e:
        print(f"    Error: {e}")
        return pd.DataFrame()


def main():
    db = get_db_manager()
    all_partidos = []

    for temporada in TEMPORADAS:
        df = obtener_gamelogs_temporada(temporada)
        if not df.empty:
            df["GAME_DATE"] = df["GAME_DATE"].dt.strftime("%Y-%m-%d")
            df_save = df.copy()
            for col in ["HOME_SCORE", "VISITOR_SCORE"]:
                if col in df_save.columns:
                    df_save[col] = (
                        pd.to_numeric(df_save[col], errors="coerce")
                        .fillna(0)
                        .astype(int)
                    )
            df_save["season"] = temporada
            all_partidos.append(df)
            db.guardar_partidos(df_save, temporada)
            print(f"    Guardados en BD")
        import time

        time.sleep(1)

    if all_partidos:
        combined = pd.concat(all_partidos, ignore_index=True)
        print(
            f"\nTotal: {len(combined)} partidos de {combined['season'].nunique()} temporadas"
        )
        print(f"Rango: {combined['GAME_DATE'].min()} a {combined['GAME_DATE'].max()}")

        stats = db.obtener_estadisticas_db()
        print(f"Temporadas en BD: {stats['temporadas']}")
        print(f"Partidos en BD: {stats['num_partidos']}")
    else:
        print("No se descargaron datos.")


if __name__ == "__main__":
    main()
