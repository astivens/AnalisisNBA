"""
Dataset Builder v2 - Features avanzadas, enfoque vectorizado.

Usa groupby + rolling de pandas en lugar de iteración fila por fila
para construir el dataset 100x más rápido.
"""

import pandas as pd
import numpy as np
from datetime import datetime
from pathlib import Path
import json
import sys
import os
import warnings

warnings.filterwarnings("ignore", category=UserWarning)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.database import get_db_manager
from analysis.elo import ELO_BASE

MIN_SEASON_YEAR = 2020
WINDOWS = [3, 5, 10]

_timezone_offset = {
    "Atlanta Hawks": -5,
    "Boston Celtics": -5,
    "Brooklyn Nets": -5,
    "Charlotte Hornets": -5,
    "Chicago Bulls": -6,
    "Cleveland Cavaliers": -5,
    "Dallas Mavericks": -6,
    "Denver Nuggets": -7,
    "Detroit Pistons": -5,
    "Golden State Warriors": -8,
    "Houston Rockets": -6,
    "Indiana Pacers": -5,
    "LA Clippers": -8,
    "Los Angeles Clippers": -8,
    "Los Angeles Lakers": -8,
    "Memphis Grizzlies": -6,
    "Miami Heat": -5,
    "Milwaukee Bucks": -6,
    "Minnesota Timberwolves": -6,
    "New Orleans Pelicans": -6,
    "New York Knicks": -5,
    "Oklahoma City Thunder": -6,
    "Orlando Magic": -5,
    "Philadelphia 76ers": -5,
    "Phoenix Suns": -7,
    "Portland Trail Blazers": -8,
    "Sacramento Kings": -8,
    "San Antonio Spurs": -6,
    "Toronto Raptors": -5,
    "Utah Jazz": -7,
    "Washington Wizards": -5,
}


def _obtener_todas_temporadas(db):
    stats = db.obtener_estadisticas_db()
    result = []
    for t in stats.get("temporadas", []):
        try:
            if int(t.split("-")[0]) >= MIN_SEASON_YEAR:
                result.append(t)
        except (ValueError, IndexError):
            continue
    return sorted(result)


def _add_derived_stats(df, prefix):
    """Añade columnas derivadas de forma vectorizada."""
    pts = f"{prefix}_PTS"
    fgm, fga = f"{prefix}_FGM", f"{prefix}_FGA"
    fg3m = f"{prefix}_FG3M"
    fta = f"{prefix}_FTA"
    oreb, dreb = f"{prefix}_OREB", f"{prefix}_DREB"
    tov = f"{prefix}_TOV"

    for col in [pts, fgm, fga, tov, fta, oreb, dreb, fg3m]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    fgm_v = df[fgm].values if fgm in df.columns else np.zeros(len(df))
    fga_v = df[fga].values if fga in df.columns else np.zeros(len(df))
    fg3m_v = df[fg3m].values if fg3m in df.columns else np.zeros(len(df))
    fta_v = df[fta].values if fta in df.columns else np.zeros(len(df))
    oreb_v = df[oreb].values if oreb in df.columns else np.zeros(len(df))
    dreb_v = df[dreb].values if dreb in df.columns else np.zeros(len(df))
    tov_v = df[tov].values if tov in df.columns else np.zeros(len(df))
    pts_v = df[pts].values if pts in df.columns else np.zeros(len(df))

    df[f"{prefix}_PETC"] = np.where(
        fga_v > 0, 100 * (fgm_v + 0.5 * fg3m_v) / fga_v, 0.0
    )

    denom_tp = fga_v + 0.44 * fta_v + tov_v
    df[f"{prefix}_TP"] = np.where(denom_tp > 0, tov_v / denom_tp, 0.0)

    total_reb = oreb_v + dreb_v
    df[f"{prefix}_PRO"] = np.where(total_reb > 0, oreb_v / total_reb, 0.0)

    df[f"{prefix}_TTL"] = np.where(fga_v > 0, fta_v / fga_v, 0.0)

    oreb_pct = np.where((oreb_v + dreb_v) > 0, oreb_v / (oreb_v + dreb_v), 0.25)
    poss = fga_v + 0.4 * fta_v - 1.07 * oreb_pct * (fga_v - fgm_v) + tov_v
    poss = np.maximum(poss, 1)
    df[f"{prefix}_OFF_RATING"] = (pts_v / poss) * 100

    df[f"{prefix}_TS"] = np.where(
        (fga_v + 0.44 * fta_v) > 0, 100 * pts_v / (2 * (fga_v + 0.44 * fta_v)), 0.0
    )


def _build_team_games(df_games):
    """
    Transforma partidos (home vs visitor) en un DataFrame largo por equipo.
    Cada fila = un juego de un equipo con todas sus stats.
    """
    home_cols = {
        "GAME_ID": "GAME_ID",
        "GAME_DATE": "GAME_DATE",
        "HOME_TEAM": "TEAM",
        "VISITOR_TEAM": "OPPONENT",
        "HOME_SCORE": "PTS",
        "HOME_FGM": "FGM",
        "HOME_FGA": "FGA",
        "HOME_FG3M": "FG3M",
        "HOME_FG3A": "FG3A",
        "HOME_FTM": "FTM",
        "HOME_FTA": "FTA",
        "HOME_OREB": "OREB",
        "HOME_DREB": "DREB",
        "HOME_REB": "REB",
        "HOME_AST": "AST",
        "HOME_TOV": "TOV",
        "HOME_STL": "STL",
        "HOME_BLK": "BLK",
        "HOME_PF": "PF",
    }
    visitor_cols = {
        "GAME_ID": "GAME_ID",
        "GAME_DATE": "GAME_DATE",
        "VISITOR_TEAM": "TEAM",
        "HOME_TEAM": "OPPONENT",
        "VISITOR_SCORE": "PTS",
        "VISITOR_FGM": "FGM",
        "VISITOR_FGA": "FGA",
        "VISITOR_FG3M": "FG3M",
        "VISITOR_FG3A": "FG3A",
        "VISITOR_FTM": "FTM",
        "VISITOR_FTA": "FTA",
        "VISITOR_OREB": "OREB",
        "VISITOR_DREB": "DREB",
        "VISITOR_REB": "REB",
        "VISITOR_AST": "AST",
        "VISITOR_TOV": "TOV",
        "VISITOR_STL": "STL",
        "VISITOR_BLK": "BLK",
        "VISITOR_PF": "PF",
    }

    home_df = df_games[list(home_cols.keys())].rename(columns=home_cols).copy()
    home_df["HOME"] = True
    home_df["TEAM_SCORE"] = df_games["HOME_SCORE"].values
    home_df["OPP_SCORE"] = df_games["VISITOR_SCORE"].values

    visitor_df = df_games[list(visitor_cols.keys())].rename(columns=visitor_cols).copy()
    visitor_df["HOME"] = False
    visitor_df["TEAM_SCORE"] = df_games["VISITOR_SCORE"].values
    visitor_df["OPP_SCORE"] = df_games["HOME_SCORE"].values

    combined = pd.concat([home_df, visitor_df], ignore_index=True)
    combined["GAME_DATE"] = pd.to_datetime(combined["GAME_DATE"], errors="coerce")
    combined = combined.sort_values(["TEAM", "GAME_DATE"]).reset_index(drop=True)

    # Result y margin
    combined["RESULT"] = np.where(
        combined["TEAM_SCORE"] > combined["OPP_SCORE"], "W", "L"
    )
    combined["MARGIN"] = combined["TEAM_SCORE"] - combined["OPP_SCORE"]

    # Derived stats
    for col in [
        "PTS",
        "FGM",
        "FGA",
        "FG3M",
        "FG3A",
        "FTM",
        "FTA",
        "OREB",
        "DREB",
        "AST",
        "TOV",
        "STL",
        "BLK",
        "PF",
    ]:
        if col in combined.columns:
            combined[col] = pd.to_numeric(combined[col], errors="coerce").fillna(0)

    fgm_v = combined["FGM"].values
    fga_v = combined["FGA"].values
    fg3m_v = combined["FG3M"].values
    fta_v = combined["FTA"].values
    oreb_v = combined["OREB"].values
    dreb_v = combined["DREB"].values
    tov_v = combined["TOV"].values
    pts_v = combined["PTS"].values

    combined["PETC"] = np.where(fga_v > 0, 100 * (fgm_v + 0.5 * fg3m_v) / fga_v, 0.0)
    denom = fga_v + 0.44 * fta_v + tov_v
    combined["TP"] = np.where(denom > 0, tov_v / denom, 0.0)
    total_reb = oreb_v + dreb_v
    combined["PRO"] = np.where(total_reb > 0, oreb_v / total_reb, 0.0)
    combined["TTL"] = np.where(fga_v > 0, fta_v / fga_v, 0.0)

    oreb_pct = np.where((oreb_v + dreb_v) > 0, oreb_v / (oreb_v + dreb_v), 0.25)
    poss = fga_v + 0.4 * fta_v - 1.07 * oreb_pct * (fga_v - fgm_v) + tov_v
    poss = np.maximum(poss, 1)
    combined["OFF_RATING"] = (pts_v / poss) * 100
    combined["TS"] = np.where(
        (fga_v + 0.44 * fta_v) > 0, 100 * pts_v / (2 * (fga_v + 0.44 * fta_v)), 0.0
    )

    return combined


def _add_rolling_features(team_games):
    """Añade features rolling de forma vectorizada usando groupby + rolling."""
    stat_cols = [
        "PTS",
        "FGM",
        "FGA",
        "FG3M",
        "FG3A",
        "FTM",
        "FTA",
        "OREB",
        "DREB",
        "AST",
        "TOV",
        "STL",
        "BLK",
        "PF",
        "PETC",
        "TP",
        "PRO",
        "TTL",
        "OFF_RATING",
        "TS",
        "MARGIN",
    ]

    for col in stat_cols:
        if col in team_games.columns:
            team_games[col] = pd.to_numeric(team_games[col], errors="coerce")

    # Rest days
    team_games = team_games.sort_values(["TEAM", "GAME_DATE"])
    team_games["prev_game_date"] = team_games.groupby("TEAM")["GAME_DATE"].shift(1)
    team_games["rest_days"] = (
        team_games["GAME_DATE"] - team_games["prev_game_date"]
    ).dt.days
    team_games["rest_days"] = team_games["rest_days"].fillna(3).clip(lower=0)

    # Rolling features por ventana
    for w in WINDOWS:
        for col in stat_cols:
            if col not in team_games.columns:
                continue
            team_games[f"{col}_m{w}"] = team_games.groupby("TEAM")[col].transform(
                lambda x: x.shift(1).rolling(window=w, min_periods=1).mean()
            )

    # All-time mean
    for col in stat_cols:
        if col not in team_games.columns:
            continue
        team_games[f"{col}_all"] = team_games.groupby("TEAM")[col].transform(
            lambda x: x.shift(1).expanding().mean()
        )

    # Streak - uses ONLY previous games (shift first, then compute)
    def calc_streak_shifted(group):
        results = group["RESULT"].values
        streaks = np.zeros(len(results), dtype=int)
        for i in range(1, len(results)):
            current = results[i - 1]
            streak = 1
            for j in range(i - 2, -1, -1):
                if results[j] == current:
                    streak += 1
                else:
                    break
            streaks[i] = streak if current == "W" else -streak
        return pd.Series(streaks, index=group.index)

    team_games["streak"] = team_games.groupby("TEAM", group_keys=False).apply(
        calc_streak_shifted, include_groups=False
    )

    # Games in last N days
    for n in [4, 5]:
        team_games[f"games_{n}d"] = (
            team_games.groupby("TEAM")
            .apply(
                lambda g: g["GAME_DATE"].apply(
                    lambda d: (
                        (g["GAME_DATE"] >= d - pd.Timedelta(days=n))
                        & (g["GAME_DATE"] < d)
                    ).sum()
                ),
                include_groups=False,
            )
            .reset_index(level=0, drop=True)
        )

    # Timezone crossings
    team_games["tz"] = team_games["TEAM"].map(_timezone_offset).fillna(0)
    team_games["prev_tz"] = team_games.groupby("TEAM")["tz"].shift(1)
    team_games["tz_cross"] = (team_games["tz"] - team_games["prev_tz"]).abs().fillna(0)

    # Consecutive road games
    def calc_consec_road(group):
        is_home = group["HOME"].values
        consec = np.zeros(len(is_home), dtype=int)
        count = 0
        for i in range(len(is_home)):
            if is_home[i]:
                count = 0
            else:
                count += 1
            consec[i] = count
        return pd.Series(consec, index=group.index)

    team_games["consec_road"] = team_games.groupby("TEAM", group_keys=False).apply(
        calc_consec_road, include_groups=False
    )

    return team_games


def construir_dataset(temporadas=None, db_manager=None):
    """Construye dataset avanzado con enfoque vectorizado."""
    if db_manager is None:
        db_manager = get_db_manager()
    if temporadas is None:
        temporadas = _obtener_todas_temporadas(db_manager)
    if not temporadas:
        return pd.DataFrame()

    print(f"Construyendo dataset avanzado: {temporadas}")

    all_team_games = []
    all_game_info = []

    for temporada in temporadas:
        print(f"  Procesando {temporada}...")
        df = db_manager.cargar_partidos(temporada)
        if df.empty:
            continue

        df["GAME_DATE"] = pd.to_datetime(df["GAME_DATE"], errors="coerce")
        for col in ["HOME_SCORE", "VISITOR_SCORE"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        _add_derived_stats(df, "HOME")
        _add_derived_stats(df, "VISITOR")

        # Game info
        game_info = df[
            [
                "GAME_ID",
                "GAME_DATE",
                "HOME_TEAM",
                "VISITOR_TEAM",
                "HOME_SCORE",
                "VISITOR_SCORE",
            ]
        ].copy()
        game_info["season"] = temporada
        game_info["win_local"] = (
            game_info["HOME_SCORE"] > game_info["VISITOR_SCORE"]
        ).astype(int)
        all_game_info.append(game_info)

        # Team-level games
        tg = _build_team_games(df)
        tg["season"] = temporada
        all_team_games.append(tg)

    if not all_team_games:
        return pd.DataFrame()

    team_games = pd.concat(all_team_games, ignore_index=True)
    games_info = pd.concat(all_game_info, ignore_index=True)

    print("  Calculando features rolling...")
    team_games = _add_rolling_features(team_games)

    # Elo calculation (vectorized-ish)
    print("  Calculando Elo...")
    elo_ratings = {}
    elo_history = []
    games_info = games_info.sort_values("GAME_DATE").reset_index(drop=True)

    for _, g in games_info.iterrows():
        home = g["HOME_TEAM"]
        visitor = g["VISITOR_TEAM"]
        hs = g["HOME_SCORE"]
        vs = g["VISITOR_SCORE"]

        eh = elo_ratings.get(home, ELO_BASE)
        ev = elo_ratings.get(visitor, ELO_BASE)

        elo_history.append(
            {
                "GAME_ID": g["GAME_ID"],
                "elo_home_pre": eh,
                "elo_visitor_pre": ev,
            }
        )

        diff = ev - eh - 100
        prob_h = 1 / (1 + 10 ** (diff / 400))
        margen = abs(hs - vs)
        k = 32
        if margen < 5:
            k *= 0.8
        elif margen > 15:
            k *= 1.0 + min(margen / 100, 0.5)

        if hs > vs:
            c = k * (1.0 - prob_h)
        elif vs > hs:
            c = k * (0.0 - prob_h)
        else:
            c = 0

        elo_ratings[home] = eh + c
        elo_ratings[visitor] = ev - c

    elo_df = pd.DataFrame(elo_history)
    games_info = games_info.merge(elo_df, on="GAME_ID", how="left")
    games_info["elo_diff"] = games_info["elo_home_pre"] - games_info["elo_visitor_pre"]

    # Merge team features into game-level dataset
    print("  Uniendo features...")
    stat_cols = [
        "PTS",
        "FGM",
        "FGA",
        "FG3M",
        "FG3A",
        "FTM",
        "FTA",
        "OREB",
        "DREB",
        "AST",
        "TOV",
        "STL",
        "BLK",
        "PF",
        "PETC",
        "TP",
        "PRO",
        "TTL",
        "OFF_RATING",
        "TS",
        "MARGIN",
    ]

    feature_cols = ["rest_days", "streak", "tz_cross", "consec_road"]
    for w in WINDOWS:
        for col in stat_cols:
            feature_cols.append(f"{col}_m{w}")
    for col in stat_cols:
        feature_cols.append(f"{col}_all")
    for n in [4, 5]:
        feature_cols.append(f"games_{n}d")

    # Get home team features
    home_features = team_games[team_games["HOME"] == True].copy()
    home_features = home_features.rename(
        columns={
            c: f"h_{c}"
            for c in ["rest_days", "streak", "tz_cross", "consec_road"] + feature_cols
            if c in team_games.columns
        }
    )
    home_features = home_features.rename(
        columns={"TEAM": "HOME_TEAM", "GAME_ID": "GAME_ID"}
    )

    # Keep only needed cols
    h_keep = ["GAME_ID", "HOME_TEAM"]
    for c in ["rest_days", "streak", "tz_cross", "consec_road"]:
        if f"h_{c}" in home_features.columns:
            h_keep.append(f"h_{c}")
    for w in WINDOWS:
        for col in stat_cols:
            fc = f"{col}_m{w}"
            if f"h_{fc}" in home_features.columns:
                h_keep.append(f"h_{fc}")
    for col in stat_cols:
        fc = f"{col}_all"
        if f"h_{fc}" in home_features.columns:
            h_keep.append(f"h_{fc}")
    for n in [4, 5]:
        fc = f"games_{n}d"
        if f"h_{fc}" in home_features.columns:
            h_keep.append(f"h_{fc}")

    home_features = home_features[h_keep]

    # Get visitor team features
    visitor_features = team_games[team_games["HOME"] == False].copy()
    visitor_features = visitor_features.rename(
        columns={
            c: f"v_{c}"
            for c in ["rest_days", "streak", "tz_cross", "consec_road"] + feature_cols
            if c in team_games.columns
        }
    )
    visitor_features = visitor_features.rename(
        columns={"TEAM": "VISITOR_TEAM", "GAME_ID": "GAME_ID"}
    )

    v_keep = ["GAME_ID", "VISITOR_TEAM"]
    for c in ["rest_days", "streak", "tz_cross", "consec_road"]:
        if f"v_{c}" in visitor_features.columns:
            v_keep.append(f"v_{c}")
    for w in WINDOWS:
        for col in stat_cols:
            fc = f"{col}_m{w}"
            if f"v_{fc}" in visitor_features.columns:
                v_keep.append(f"v_{fc}")
    for col in stat_cols:
        fc = f"{col}_all"
        if f"v_{fc}" in visitor_features.columns:
            v_keep.append(f"v_{fc}")
    for n in [4, 5]:
        fc = f"games_{n}d"
        if f"v_{fc}" in visitor_features.columns:
            v_keep.append(f"v_{fc}")

    visitor_features = visitor_features[v_keep]

    # Merge
    dataset = games_info.merge(home_features, on=["GAME_ID", "HOME_TEAM"], how="left")
    dataset = dataset.merge(
        visitor_features, on=["GAME_ID", "VISITOR_TEAM"], how="left"
    )

    # Create diff features
    for w in WINDOWS:
        for col in stat_cols:
            h_col = f"h_{col}_m{w}"
            v_col = f"v_{col}_m{w}"
            if h_col in dataset.columns and v_col in dataset.columns:
                dataset[f"diff_{col}_m{w}"] = dataset[h_col] - dataset[v_col]

    for col in stat_cols:
        h_col = f"h_{col}_all"
        v_col = f"v_{col}_all"
        if h_col in dataset.columns and v_col in dataset.columns:
            dataset[f"diff_{col}_all"] = dataset[h_col] - dataset[v_col]

    # Rest diff
    if "h_rest_days" in dataset.columns and "v_rest_days" in dataset.columns:
        dataset["rest_diff"] = dataset["h_rest_days"] - dataset["v_rest_days"]
        dataset["b2b_home"] = (dataset["h_rest_days"] <= 1).astype(int)
        dataset["b2b_visitor"] = (dataset["v_rest_days"] <= 1).astype(int)
        dataset["b2b_either"] = (
            (dataset["h_rest_days"] <= 1) | (dataset["v_rest_days"] <= 1)
        ).astype(int)
        dataset["b2b_both"] = (
            (dataset["h_rest_days"] <= 1) & (dataset["v_rest_days"] <= 1)
        ).astype(int)

    # Schedule spots
    if "h_games_4d" in dataset.columns and "v_games_4d" in dataset.columns:
        dataset["games_4d_diff"] = dataset["h_games_4d"] - dataset["v_games_4d"]
        dataset["sit_3in4_home"] = (dataset["h_games_4d"] >= 3).astype(int)
        dataset["sit_3in4_visitor"] = (dataset["v_games_4d"] >= 3).astype(int)
        dataset["sit_4in5_home"] = (
            (dataset["h_games_5d"] >= 4).astype(int)
            if "h_games_5d" in dataset.columns
            else 0
        )
        dataset["sit_4in5_visitor"] = (
            (dataset["v_games_5d"] >= 4).astype(int)
            if "v_games_5d" in dataset.columns
            else 0
        )
        dataset["sit_fatigue_diff"] = (
            (dataset["h_games_4d"] >= 3) | (dataset["h_games_5d"] >= 4)
        ).astype(int) - (
            (dataset["v_games_4d"] >= 3) | (dataset["v_games_5d"] >= 4)
        ).astype(int)

    # Streak diff
    if "h_streak" in dataset.columns and "v_streak" in dataset.columns:
        dataset["streak_diff"] = dataset["h_streak"] - dataset["v_streak"]

    # Travel
    if "h_tz_cross" in dataset.columns and "v_tz_cross" in dataset.columns:
        dataset["tz_cross_diff"] = dataset["h_tz_cross"] - dataset["v_tz_cross"]
    if "h_consec_road" in dataset.columns and "v_consec_road" in dataset.columns:
        dataset["consec_road_diff"] = (
            dataset["h_consec_road"] - dataset["v_consec_road"]
        )

    # Margin diff
    for w in [5, 10]:
        h_col = f"h_MARGIN_m{w}"
        v_col = f"v_MARGIN_m{w}"
        if h_col in dataset.columns and v_col in dataset.columns:
            dataset[f"margin_diff_m{w}"] = dataset[h_col] - dataset[v_col]

    # Momentum: actual wins vs expected (50% baseline) over last 5
    # Simplified but effective: win_rate_last5 - 0.5
    print("  Calculando momentum...")
    if "h_PTS_m5" in dataset.columns:
        dataset["momentum_home"] = dataset.get("h_MARGIN_m5", pd.Series(0)) / 15.0
        dataset["momentum_visitor"] = dataset.get("v_MARGIN_m5", pd.Series(0)) / 15.0
        dataset["momentum_diff"] = (
            dataset["momentum_home"] - dataset["momentum_visitor"]
        )
    else:
        dataset["momentum_home"] = 0
        dataset["momentum_visitor"] = 0
        dataset["momentum_diff"] = 0

    # Clean up
    dataset = dataset.fillna(0)
    print(f"Dataset avanzado: {len(dataset)} filas, {len(dataset.columns)} columnas")
    return dataset


def guardar_dataset(dataset, ruta="data/dataset_partidos.parquet"):
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        "fecha_generacion": datetime.now().isoformat(),
        "num_filas": len(dataset),
        "num_columnas": len(dataset.columns),
        "temporadas": dataset["season"].unique().tolist()
        if "season" in dataset.columns
        else [],
        "windows": WINDOWS,
    }
    dataset.to_parquet(ruta, index=False)
    meta_path = ruta.replace(".parquet", "_metadata.json")
    with open(meta_path, "w") as f:
        json.dump(metadata, f, indent=2)
    print(f"Dataset guardado en {ruta}")
    return ruta


def cargar_dataset(ruta="data/dataset_partidos.parquet"):
    if not Path(ruta).exists():
        return pd.DataFrame()
    return pd.read_parquet(ruta)


if __name__ == "__main__":
    print("Construyendo dataset avanzado NBA...")
    dataset = construir_dataset()
    if not dataset.empty:
        guardar_dataset(dataset)
        print(f"\nFilas: {len(dataset)}, Columnas: {len(dataset.columns)}")
        print(f"Temporadas: {dataset['season'].nunique()}")
        print(f"Win rate local: {dataset['win_local'].mean():.2%}")
    else:
        print("No se pudo construir.")
