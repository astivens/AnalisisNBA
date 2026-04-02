"""
Model Inference - Inferencia en tiempo real para la app.

Carga el modelo de producción y genera predicciones para partidos.
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Optional
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from analysis.elo import ELO_BASE

_MODELO_CACHE = None
_METADATA_CACHE = None


def cargar_modelo(ruta="data/model_produccion.joblib"):
    global _MODELO_CACHE, _METADATA_CACHE
    if _MODELO_CACHE is not None:
        return _MODELO_CACHE, _METADATA_CACHE
    try:
        import joblib
    except ImportError:
        return None, None
    # Resolver ruta absoluta relativa al directorio raíz del proyecto
    ruta_path = Path(ruta)
    if not ruta_path.is_absolute():
        ruta_path = Path(__file__).resolve().parent.parent / ruta
    if not ruta_path.exists():
        return None, None
    ruta = str(ruta_path)
    modelo = joblib.load(ruta)
    _MODELO_CACHE = modelo
    meta_path = ruta.replace(".joblib", "_metadata.json")
    metadata = None
    if Path(meta_path).exists():
        import json

        with open(meta_path, "r") as f:
            metadata = json.load(f)
    _METADATA_CACHE = metadata
    return modelo, metadata


def _construir_features_partido(
    home_team,
    visitor_team,
    elo_home,
    elo_visitor,
    historial_home,
    historial_visitor,
    rest_home=3,
    rest_visitor=3,
    window=5,
):
    features = {
        "elo_diff": elo_home - elo_visitor,
        "rest_home": rest_home,
        "rest_visitor": rest_visitor,
        "rest_diff": rest_home - rest_visitor,
        "b2b_home": 1 if rest_home <= 1 else 0,
        "b2b_visitor": 1 if rest_visitor <= 1 else 0,
        "b2b_either": 1 if (rest_home <= 1 or rest_visitor <= 1) else 0,
        "b2b_both": 1 if (rest_home <= 1 and rest_visitor <= 1) else 0,
    }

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
    ]

    def _rolling_mean(hist, prefix, col, w):
        full = f"{prefix}_{col}"
        if hist.empty or full not in hist.columns:
            return 0
        vals = pd.to_numeric(hist[full], errors="coerce").dropna()
        return vals.tail(w).mean() if len(vals) > 0 else 0

    for col in stat_cols:
        for w in [3, 5, 10]:
            h_mean = _rolling_mean(historial_home, "HOME", col, w)
            v_mean = _rolling_mean(historial_visitor, "VISITOR", col, w)
            features[f"diff_{col}_m{w}"] = h_mean - v_mean

        h_all = _rolling_mean(historial_home, "HOME", col, 999)
        v_all = _rolling_mean(historial_visitor, "VISITOR", col, 999)
        features[f"diff_{col}_all"] = h_all - v_all

    # Schedule spots
    def _games_in_last_n(hist, n_days):
        if hist.empty or "GAME_DATE" not in hist.columns:
            return 0
        fechas = pd.to_datetime(hist["GAME_DATE"], errors="coerce").dropna()
        if fechas.empty:
            return 0
        # Approximate: count rows as proxy
        return min(len(hist), n_days)

    g4h = _games_in_last_n(historial_home, 4)
    g4v = _games_in_last_n(historial_visitor, 4)
    features["games_4d_diff"] = g4h - g4v
    features["sit_3in4_home"] = 1 if g4h >= 3 else 0
    features["sit_3in4_visitor"] = 1 if g4v >= 3 else 0
    features["sit_4in5_home"] = 0
    features["sit_4in5_visitor"] = 0
    features["sit_fatigue_diff"] = (
        features["sit_3in4_home"] - features["sit_3in4_visitor"]
    )

    # Travel
    features["tz_cross_home"] = 0
    features["tz_cross_visitor"] = 0
    features["tz_cross_diff"] = 0
    features["consec_road_home"] = 0
    features["consec_road_visitor"] = 0
    features["consec_road_diff"] = 0

    # Streak
    def _calc_streak(hist):
        if "RESULT" not in hist.columns or hist.empty:
            return 0
        results = hist["RESULT"].values
        current = results[-1]
        streak = 0
        for r in reversed(results):
            if r == current:
                streak += 1
            else:
                break
        return streak if current == "W" else -streak

    features["streak_home"] = _calc_streak(historial_home)
    features["streak_visitor"] = _calc_streak(historial_visitor)
    features["streak_diff"] = features["streak_home"] - features["streak_visitor"]

    # Momentum
    if not historial_home.empty and "HOME_MARGIN" in historial_home.columns:
        features["momentum_home"] = (
            pd.to_numeric(historial_home["HOME_MARGIN"], errors="coerce").tail(5).mean()
            / 15.0
        )
    else:
        features["momentum_home"] = 0
    if not historial_visitor.empty and "VISITOR_MARGIN" in historial_visitor.columns:
        features["momentum_visitor"] = (
            pd.to_numeric(historial_visitor["VISITOR_MARGIN"], errors="coerce")
            .tail(5)
            .mean()
            / 15.0
        )
    else:
        features["momentum_visitor"] = 0
    features["momentum_diff"] = features["momentum_home"] - features["momentum_visitor"]

    # Margin diff
    for w in [5, 10]:
        features[f"margin_diff_m{w}"] = 0

    return features


def predecir_partido(
    home_team,
    visitor_team,
    elo_home,
    elo_visitor,
    historial_home=None,
    historial_visitor=None,
    rest_home=3,
    rest_visitor=3,
    ruta_modelo="data/model_produccion.joblib",
) -> Optional[Dict]:
    modelo, metadata = cargar_modelo(ruta_modelo)
    if modelo is None:
        return None

    if historial_home is None:
        historial_home = pd.DataFrame()
    if historial_visitor is None:
        historial_visitor = pd.DataFrame()

    features = _construir_features_partido(
        home_team,
        visitor_team,
        elo_home,
        elo_visitor,
        historial_home,
        historial_visitor,
        rest_home,
        rest_visitor,
    )

    if metadata and "features" in metadata:
        feature_cols = metadata["features"]
    else:
        feature_cols = list(features.keys())

    X = pd.DataFrame([features])
    X = X.reindex(columns=feature_cols, fill_value=0)

    try:
        prob_local = modelo.predict_proba(X)[0, 1]
        return {
            "prob_local": float(prob_local),
            "prob_visitante": float(1 - prob_local),
            "predicho_ganador": home_team if prob_local > 0.5 else visitor_team,
            "confianza": max(prob_local, 1 - prob_local),
            "modelo_tipo": metadata.get("tipo_modelo", "desconocido")
            if metadata
            else "desconocido",
        }
    except Exception as e:
        print(f"Error en predicción: {e}")
        return None


def reset_cache():
    global _MODELO_CACHE, _METADATA_CACHE
    _MODELO_CACHE = None
    _METADATA_CACHE = None
