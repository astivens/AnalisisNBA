"""
Live Prediction Module - Predicción en vivo durante el partido.

Usa modelos entrenados con datos reales de box scores (761 partidos).
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Optional
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from analysis.elo import ELO_BASE

_LIVE_MODELS = {}
_LIVE_META = None


def _load_live_models():
    """Carga los modelos en vivo entrenados con datos reales."""
    global _LIVE_MODELS, _LIVE_META

    models_dir = Path("data")
    meta_path = models_dir / "live_models_metadata.json"

    if meta_path.exists():
        with open(meta_path, "r") as f:
            _LIVE_META = json.load(f)

    try:
        import joblib
    except ImportError:
        return None

    for q in [1, 2, 3]:
        model_path = models_dir / f"live_model_q{q}.joblib"
        if model_path.exists():
            model = joblib.load(model_path)
            feature_cols = [
                "margin",
                "home_fg_pct",
                "visitor_fg_pct",
                "home_3p_pct",
                "visitor_3p_pct",
                "home_lead",
                "blowout",
                "close_game",
            ]
            _LIVE_MODELS[q] = {
                "model": model,
                "features": feature_cols,
            }

    return _LIVE_MODELS


def get_live_model(quarter):
    """Obtiene el modelo para un quarter específico."""
    if not _LIVE_MODELS:
        _load_live_models()
    return _LIVE_MODELS.get(quarter)


def predecir_en_vivo(
    quarter: int,
    home_score: int,
    visitor_score: int,
    home_fg_pct: float = 0.47,
    visitor_fg_pct: float = 0.47,
    home_3p_pct: float = 0.36,
    visitor_3p_pct: float = 0.36,
    elo_diff: float = 0,
    rest_diff: float = 0,
) -> Optional[Dict]:
    """
    Predice el ganador en vivo durante el partido.
    """
    if quarter < 1 or quarter > 3:
        quarter = 3

    model_info = get_live_model(quarter)
    if model_info is None:
        return None

    margin = home_score - visitor_score

    features = {
        "margin": margin,
        "home_fg_pct": home_fg_pct,
        "visitor_fg_pct": visitor_fg_pct,
        "home_3p_pct": home_3p_pct,
        "visitor_3p_pct": visitor_3p_pct,
        "home_lead": 1 if margin > 0 else 0,
        "blowout": 1 if abs(margin) > 15 else 0,
        "close_game": 1 if abs(margin) <= 5 else 0,
    }

    X = pd.DataFrame([features])
    X = X.reindex(columns=model_info["features"], fill_value=0)

    try:
        prob_home = model_info["model"].predict_proba(X)[0, 1]
        return {
            "prob_local": float(prob_home),
            "prob_visitante": float(1 - prob_home),
            "predicho_ganador": "local" if prob_home > 0.5 else "visitante",
            "confianza": max(prob_home, 1 - prob_home),
            "quarter": quarter,
            "margen_actual": margin,
            "modelo_accuracy": _LIVE_META.get("modelos", {})
            .get(f"Q{quarter}", {})
            .get("test_accuracy", 0)
            if _LIVE_META
            else 0,
            "modelo_logloss": _LIVE_META.get("modelos", {})
            .get(f"Q{quarter}", {})
            .get("test_logloss", 0)
            if _LIVE_META
            else 0,
        }
    except Exception as e:
        print(f"Error en predicción en vivo: {e}")
        return None


def get_model_stats() -> Dict:
    """Retorna estadísticas de los modelos en vivo."""
    if not _LIVE_MODELS:
        _load_live_models()

    stats = {}
    if _LIVE_META and "modelos" in _LIVE_META:
        for q_key, info in _LIVE_META["modelos"].items():
            stats[q_key] = {
                "accuracy": info.get("test_accuracy", 0),
                "logloss": info.get("test_logloss", 0),
            }
    return stats


if __name__ == "__main__":
    print("Cargando modelos en vivo reales...")
    models = _load_live_models()

    if models:
        stats = get_model_stats()
        print("\n=== Modelos en Vivo (Datos Reales) ===")
        for q, info in stats.items():
            print(
                f"  {q}: Accuracy={info['accuracy']:.1%}, LogLoss={info['logloss']:.4f}"
            )

        print("\n=== Ejemplos ===")
        r = predecir_en_vivo(1, 28, 26, 0.50, 0.48, 0.40, 0.35)
        if r:
            print(f"  Q1 28-26: Local {r['prob_local']:.1%}")

        r = predecir_en_vivo(2, 62, 48, 0.52, 0.42, 0.44, 0.30)
        if r:
            print(f"  HT 62-48: Local {r['prob_local']:.1%}")

        r = predecir_en_vivo(3, 88, 65, 0.55, 0.38, 0.48, 0.25)
        if r:
            print(f"  Q3 88-65: Local {r['prob_local']:.1%}")

        r = predecir_en_vivo(3, 78, 76, 0.46, 0.47, 0.33, 0.38)
        if r:
            print(f"  Q3 78-76: Local {r['prob_local']:.1%}")
    else:
        print("No se encontraron modelos en vivo.")
