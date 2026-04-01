"""
Model Training - Entrenamiento y calibración de modelos ML.

Entrena modelos de clasificación para predecir el ganador de partidos NBA.
Incluye regresión logística, boosting y calibración de probabilidades.
"""

import pandas as pd
import numpy as np
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Tuple, Optional
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ml.dataset_builder import cargar_dataset

FEATURE_GROUPS = {
    "elo": ["elo_diff"],
    "rest": [
        "rest_home",
        "rest_visitor",
        "rest_diff",
        "b2b_home",
        "b2b_visitor",
        "b2b_either",
        "b2b_both",
    ],
    "schedule": [
        "games_4d_diff",
        "sit_3in4_home",
        "sit_3in4_visitor",
        "sit_4in5_home",
        "sit_4in5_visitor",
        "sit_fatigue_diff",
    ],
    "travel": [
        "tz_cross_home",
        "tz_cross_visitor",
        "tz_cross_diff",
        "consec_road_home",
        "consec_road_visitor",
        "consec_road_diff",
    ],
    "momentum": [
        "streak_home",
        "streak_visitor",
        "streak_diff",
        "momentum_home",
        "momentum_visitor",
        "momentum_diff",
    ],
    "margin": ["margin_diff_m5", "margin_diff_m10"],
}

DIFF_STATS = [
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

for stat in DIFF_STATS:
    for w in [3, 5, 10]:
        FEATURE_GROUPS.setdefault(f"diff_m{w}", []).append(f"diff_{stat}_m{w}")
    FEATURE_GROUPS.setdefault("diff_all", []).append(f"diff_{stat}_all")

ALL_FEATURES = []
for group in FEATURE_GROUPS.values():
    ALL_FEATURES.extend(group)

TARGET_COLUMN = "win_local"


def _filtrar_features(dataset, feature_list=None):
    """Filtra las columnas que existen en el dataset."""
    if feature_list is None:
        feature_list = ALL_FEATURES
    disponibles = [col for col in feature_list if col in dataset.columns]
    return disponibles


def _split_temporal(dataset, val_season=None, test_season=None):
    """
    Divide el dataset por temporadas para validación temporal.
    Si solo hay una temporada, divide por fecha (70/15/15).
    """
    seasons = sorted(dataset["season"].unique())

    if len(seasons) >= 3:
        if val_season is None:
            val_season = seasons[-2]
        if test_season is None:
            test_season = seasons[-1]
        train_mask = dataset["season"] < val_season
        val_mask = dataset["season"] == val_season
        test_mask = dataset["season"] == test_season
        return train_mask, val_mask, test_mask

    if len(seasons) == 2:
        if val_season is None:
            val_season = seasons[0]
        if test_season is None:
            test_season = seasons[1]
        train_mask = dataset["season"] < val_season
        val_mask = dataset["season"] == val_season
        test_mask = dataset["season"] == test_season
        return train_mask, val_mask, test_mask

    dataset_sorted = dataset.sort_values("game_date").reset_index(drop=True)
    n = len(dataset_sorted)
    train_end = int(n * 0.7)
    val_end = int(n * 0.85)

    original_idx = dataset.index
    train_idx = set(original_idx[:train_end])
    val_idx = set(original_idx[train_end:val_end])
    test_idx = set(original_idx[val_end:])

    train_mask = dataset.index.isin(train_idx)
    val_mask = dataset.index.isin(val_idx)
    test_mask = dataset.index.isin(test_idx)

    return train_mask, val_mask, test_mask


def entrenar_logistica(dataset, features=None, val_season=None, test_season=None):
    """Entrena un modelo de regresión logística con validación temporal."""
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import accuracy_score, log_loss, brier_score_loss
    except ImportError:
        print("scikit-learn no está instalado. Ejecuta: pip install scikit-learn")
        return None

    if features is None:
        features = _filtrar_features(dataset)

    X = dataset[features].fillna(0)
    y = dataset[TARGET_COLUMN]

    train_mask, val_mask, test_mask = _split_temporal(dataset, val_season, test_season)

    X_train, y_train = X[train_mask], y[train_mask]
    X_val, y_val = X[val_mask], y[val_mask]
    X_test, y_test = X[test_mask], y[test_mask]

    if len(y_train) == 0:
        print("No hay datos de entrenamiento suficientes.")
        return None

    modelo = LogisticRegression(
        max_iter=1000,
        C=1.0,
        solver="lbfgs",
        random_state=42,
    )
    modelo.fit(X_train, y_train)

    resultados = {}

    for split_name, X_split, y_split in [
        ("train", X_train, y_train),
        ("val", X_val, y_val),
        ("test", X_test, y_test),
    ]:
        if len(y_split) == 0:
            continue

        y_pred = modelo.predict(X_split)
        y_prob = modelo.predict_proba(X_split)[:, 1]

        resultados[f"{split_name}_accuracy"] = accuracy_score(y_split, y_pred)
        resultados[f"{split_name}_logloss"] = log_loss(y_split, y_prob)
        resultados[f"{split_name}_brier"] = brier_score_loss(y_split, y_prob)

    return {
        "modelo": modelo,
        "features": features,
        "metricas": resultados,
        "tipo": "logistica",
    }


def entrenar_boosting(
    dataset, features=None, val_season=None, test_season=None, modelo_tipo="histgrad"
):
    """Entrena un modelo de boosting (HistGradientBoosting, XGBoost o LightGBM)."""
    try:
        from sklearn.metrics import accuracy_score, log_loss, brier_score_loss
    except ImportError:
        print("scikit-learn no está instalado.")
        return None

    if features is None:
        features = _filtrar_features(dataset)

    X = dataset[features].fillna(0)
    y = dataset[TARGET_COLUMN]

    train_mask, val_mask, test_mask = _split_temporal(dataset, val_season, test_season)

    X_train, y_train = X[train_mask], y[train_mask]
    X_val, y_val = X[val_mask], y[val_mask]
    X_test, y_test = X[test_mask], y[test_mask]

    if len(y_train) == 0:
        print("No hay datos de entrenamiento suficientes.")
        return None

    modelo = None

    if modelo_tipo == "histgrad":
        try:
            from sklearn.ensemble import HistGradientBoostingClassifier

            modelo = HistGradientBoostingClassifier(
                max_iter=200,
                max_depth=4,
                learning_rate=0.1,
                random_state=42,
            )
        except ImportError:
            print("HistGradientBoosting no disponible (sklearn >= 1.0 requerido).")
            return None
    elif modelo_tipo == "xgboost":
        try:
            import xgboost as xgb

            modelo = xgb.XGBClassifier(
                n_estimators=200,
                max_depth=4,
                learning_rate=0.1,
                random_state=42,
                use_label_encoder=False,
                eval_metric="logloss",
            )
        except ImportError:
            print("xgboost no instalado. Ejecuta: pip install xgboost")
            return None
    elif modelo_tipo == "lightgbm":
        try:
            import lightgbm as lgb

            modelo = lgb.LGBMClassifier(
                n_estimators=200,
                max_depth=4,
                learning_rate=0.1,
                random_state=42,
                verbose=-1,
            )
        except ImportError:
            print("lightgbm no instalado. Ejecuta: pip install lightgbm")
            return None

    if modelo is None:
        return None

    modelo.fit(X_train, y_train)

    resultados = {}
    for split_name, X_split, y_split in [
        ("train", X_train, y_train),
        ("val", X_val, y_val),
        ("test", X_test, y_test),
    ]:
        if len(y_split) == 0:
            continue

        y_pred = modelo.predict(X_split)
        y_prob = modelo.predict_proba(X_split)[:, 1]

        resultados[f"{split_name}_accuracy"] = accuracy_score(y_split, y_pred)
        resultados[f"{split_name}_logloss"] = log_loss(y_split, y_prob)
        resultados[f"{split_name}_brier"] = brier_score_loss(y_split, y_prob)

    return {
        "modelo": modelo,
        "features": features,
        "metricas": resultados,
        "tipo": modelo_tipo,
    }


def calibrar_modelo(modelo_info, dataset, val_season=None):
    """Aplica calibración de probabilidades usando CalibratedClassifierCV."""
    try:
        from sklearn.calibration import CalibratedClassifierCV
        from sklearn.metrics import accuracy_score, log_loss, brier_score_loss
    except ImportError:
        print("scikit-learn no está instalado.")
        return modelo_info

    modelo = modelo_info["modelo"]
    features = modelo_info["features"]

    X = dataset[features].fillna(0)
    y = dataset[TARGET_COLUMN]

    if val_season is None:
        seasons = sorted(dataset["season"].unique())
        val_season = seasons[-2] if len(seasons) >= 2 else seasons[0]

    val_mask = dataset["season"] == val_season
    X_val, y_val = X[val_mask], y[val_mask]

    if len(y_val) < 20:
        n = len(dataset)
        split = int(n * 0.7)
        X_val, y_val = X.iloc[split:], y.iloc[split:]
        if len(y_val) < 20:
            print("Datos de validación insuficientes para calibración.")
            return modelo_info

    try:
        calibrador = CalibratedClassifierCV(estimator=modelo, cv=3)
        train_mask = ~val_mask
        X_train_cal, y_train_cal = X[train_mask], y[train_mask]
        calibrador.fit(X_train_cal, y_train_cal)
    except Exception:
        print("Calibración fallida, usando modelo sin calibrar.")
        return modelo_info

    y_prob_cal = calibrador.predict_proba(X_val)[:, 1]
    y_pred_cal = calibrador.predict(X_val)

    modelo_info["modelo_calibrado"] = calibrador
    modelo_info["metricas"]["val_accuracy_calibrado"] = accuracy_score(
        y_val, y_pred_cal
    )
    modelo_info["metricas"]["val_logloss_calibrado"] = log_loss(y_val, y_prob_cal)
    modelo_info["metricas"]["val_brier_calibrado"] = brier_score_loss(y_val, y_prob_cal)

    return modelo_info


def guardar_modelo(modelo_info, ruta="data/model_produccion.joblib"):
    """Guarda el modelo entrenado y sus metadatos."""
    try:
        import joblib
    except ImportError:
        print("joblib no está instalado. Ejecuta: pip install joblib")
        return None

    Path(ruta).parent.mkdir(parents=True, exist_ok=True)

    modelo_a_guardar = modelo_info.get("modelo_calibrado", modelo_info["modelo"])

    joblib.dump(modelo_a_guardar, ruta)

    metadatos = {
        "fecha_entrenamiento": datetime.now().isoformat(),
        "tipo_modelo": modelo_info["tipo"],
        "features": modelo_info["features"],
        "metricas": modelo_info["metricas"],
        "tiene_calibracion": "modelo_calibrado" in modelo_info,
    }

    meta_path = ruta.replace(".joblib", "_metadata.json")
    with open(meta_path, "w") as f:
        json.dump(metadatos, f, indent=2, default=str)

    print(f"Modelo guardado en {ruta}")
    print(f"Metadatos guardados en {meta_path}")
    return ruta


def entrenar_pipeline_completo(
    dataset=None,
    ruta_dataset="data/dataset_partidos.parquet",
    val_season=None,
    test_season=None,
):
    """Pipeline completo: carga dataset, entrena múltiples modelos, calibra y guarda el mejor."""
    if dataset is None or dataset.empty:
        dataset = cargar_dataset(ruta_dataset)

    if dataset.empty:
        print("No hay dataset disponible. Ejecuta primero dataset_builder.py")
        return None

    print(f"Dataset: {len(dataset)} filas, {len(dataset.columns)} columnas")
    print(f"Temporadas: {sorted(dataset['season'].unique())}")

    features = _filtrar_features(dataset)
    print(f"Features a usar: {len(features)}")

    resultados = {}

    print("\n--- Entrenando Regresión Logística ---")
    log_result = entrenar_logistica(dataset, features, val_season, test_season)
    if log_result:
        log_result = calibrar_modelo(log_result, dataset, val_season)
        resultados["logistica"] = log_result
        print(f"  Val Accuracy: {log_result['metricas'].get('val_accuracy', 'N/A')}")
        print(f"  Val LogLoss: {log_result['metricas'].get('val_logloss', 'N/A')}")

    print("\n--- Entrenando HistGradientBoosting ---")
    hgb_result = entrenar_boosting(
        dataset, features, val_season, test_season, "histgrad"
    )
    if hgb_result:
        hgb_result = calibrar_modelo(hgb_result, dataset, val_season)
        resultados["histgrad"] = hgb_result
        print(f"  Val Accuracy: {hgb_result['metricas'].get('val_accuracy', 'N/A')}")
        print(f"  Val LogLoss: {hgb_result['metricas'].get('val_logloss', 'N/A')}")

    if not resultados:
        print("No se pudo entrenar ningún modelo.")
        return None

    mejor_modelo = min(
        resultados.items(),
        key=lambda x: x[1]["metricas"].get(
            "val_logloss_calibrado", x[1]["metricas"].get("val_logloss", 999)
        ),
    )

    print(f"\n--- Mejor modelo: {mejor_modelo[0]} ---")
    print(f"  Métricas: {mejor_modelo[1]['metricas']}")

    guardar_modelo(mejor_modelo[1])

    return resultados


if __name__ == "__main__":
    print("Entrenando modelos ML para predicción NBA...")
    resultados = entrenar_pipeline_completo()

    if resultados:
        print("\nResumen de modelos entrenados:")
        for nombre, info in resultados.items():
            print(f"\n  {nombre}:")
            for k, v in info["metricas"].items():
                print(f"    {k}: {v:.4f}")
