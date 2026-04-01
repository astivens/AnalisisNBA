"""
Live Prediction Module - Predicción en vivo durante el partido.

Predice el ganador basándose en el marcador actual y el contexto del juego.
A mayor avance del partido, mayor precisión porque se elimina incertidumbre.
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


def _train_live_model():
    """Entrena modelos de predicción en vivo usando datos históricos simulados."""
    try:
        from ml.dataset_builder import cargar_dataset
    except ImportError:
        return None

    dataset = cargar_dataset()
    if dataset.empty:
        return None

    np.random.seed(42)
    rows = []

    for _, game in dataset.iterrows():
        hs = int(game["HOME_SCORE"])
        vs = int(game["VISITOR_SCORE"])
        elo_diff = game.get("elo_diff", 0)
        rest_diff = game.get("rest_diff", 0)
        final_margin = hs - vs

        for quarter in [1, 2, 3]:
            if quarter == 1:
                noise_std, corr = 12, 0.4
            elif quarter == 2:
                noise_std, corr = 9, 0.65
            else:
                noise_std, corr = 5, 0.82

            margin_q = corr * final_margin + np.random.normal(0, noise_std)
            expected_total = (hs + vs) * (quarter / 4.0)
            home_est = max(0, (expected_total + margin_q) / 2)
            visitor_est = max(0, (expected_total - margin_q) / 2)

            rows.append(
                {
                    "quarter": quarter,
                    "margin": margin_q,
                    "home_fg_pct": np.clip(
                        0.47 + np.random.normal(0, 0.06), 0.25, 0.65
                    ),
                    "visitor_fg_pct": np.clip(
                        0.47 + np.random.normal(0, 0.06), 0.25, 0.65
                    ),
                    "home_3p_pct": np.clip(
                        0.36 + np.random.normal(0, 0.08), 0.15, 0.55
                    ),
                    "visitor_3p_pct": np.clip(
                        0.36 + np.random.normal(0, 0.08), 0.15, 0.55
                    ),
                    "elo_diff": elo_diff,
                    "rest_diff": rest_diff,
                    "home_lead": 1 if margin_q > 0 else 0,
                    "blowout": 1 if abs(margin_q) > 15 else 0,
                    "close_game": 1 if abs(margin_q) <= 5 else 0,
                    "win_local": game["win_local"],
                }
            )

    live_df = pd.DataFrame(rows)

    feature_cols = [
        "margin",
        "home_fg_pct",
        "visitor_fg_pct",
        "home_3p_pct",
        "visitor_3p_pct",
        "elo_diff",
        "rest_diff",
        "home_lead",
        "blowout",
        "close_game",
    ]

    models = {}
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score, log_loss

    for q in [1, 2, 3]:
        q_data = live_df[live_df["quarter"] == q]
        X = q_data[feature_cols].fillna(0)
        y = q_data["win_local"]

        split = int(len(X) * 0.8)
        X_train, X_test = X.iloc[:split], X.iloc[split:]
        y_train, y_test = y.iloc[:split], y.iloc[split:]

        model = LogisticRegression(max_iter=1000, C=1.0, random_state=42)
        model.fit(X_train, y_train)

        models[q] = {
            "model": model,
            "features": feature_cols,
            "train_accuracy": accuracy_score(y_train, model.predict(X_train)),
            "test_accuracy": accuracy_score(y_test, model.predict(X_test)),
            "test_logloss": log_loss(y_test, model.predict_proba(X_test)[:, 1]),
        }

    return models


def get_live_model(quarter):
    """Obtiene o crea el modelo para un quarter específico."""
    if quarter not in _LIVE_MODELS:
        all_models = _train_live_model()
        if all_models is None:
            return None
        _LIVE_MODELS.update(all_models)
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
        "elo_diff": elo_diff,
        "rest_diff": rest_diff,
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
            "modelo_accuracy": model_info["test_accuracy"],
            "modelo_logloss": model_info["test_logloss"],
        }
    except Exception as e:
        print(f"Error en predicción en vivo: {e}")
        return None


def get_model_stats() -> Dict:
    """Retorna estadísticas de los modelos en vivo."""
    if not _LIVE_MODELS:
        _train_live_model()
    return {
        f"Q{q}": {"accuracy": info["test_accuracy"], "logloss": info["test_logloss"]}
        for q, info in _LIVE_MODELS.items()
    }


if __name__ == "__main__":
    print("Entrenando modelos de predicción en vivo...")
    models = _train_live_model()

    if models:
        print("\n=== Modelos en vivo ===")
        for q, info in models.items():
            print(
                f"  Q{q}: Accuracy={info['test_accuracy']:.1%}, LogLoss={info['test_logloss']:.4f}"
            )

        print("\n=== Ejemplos ===")
        r = predecir_en_vivo(1, 28, 26, 0.50, 0.48, 0.40, 0.35, 50, 0)
        if r:
            print(f"  Q1 28-26: Local {r['prob_local']:.1%}")

        r = predecir_en_vivo(2, 62, 48, 0.52, 0.42, 0.44, 0.30, 50, 0)
        if r:
            print(f"  HT 62-48: Local {r['prob_local']:.1%}")

        r = predecir_en_vivo(3, 88, 65, 0.55, 0.38, 0.48, 0.25, 50, 0)
        if r:
            print(f"  Q3 88-65: Local {r['prob_local']:.1%}")

        r = predecir_en_vivo(3, 78, 76, 0.46, 0.47, 0.33, 0.38, 50, 0)
        if r:
            print(f"  Q3 78-76: Local {r['prob_local']:.1%}")

        print("\n=== Stats del modelo ===")
        print(get_model_stats())
