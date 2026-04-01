"""
Model Evaluation - Evaluación y reporting de modelos ML.

Compara el rendimiento de diferentes modelos usando métricas
específicas para predicción de probabilidades.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ml.dataset_builder import cargar_dataset
from ml.model_training import (
    entrenar_logistica,
    entrenar_boosting,
    calibrar_modelo,
    _filtrar_features,
    _split_temporal,
)


def calcular_metricas(y_true, y_prob, y_pred):
    """Calcula métricas de evaluación para clasificación."""
    try:
        from sklearn.metrics import (
            accuracy_score,
            log_loss,
            brier_score_loss,
            roc_auc_score,
        )
    except ImportError:
        return {}

    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "log_loss": log_loss(y_true, y_prob),
        "brier_score": brier_score_loss(y_true, y_prob),
        "roc_auc": roc_auc_score(y_true, y_prob) if len(np.unique(y_true)) > 1 else 0.5,
    }


def evaluar_modelo_actual_6040(dataset, val_season=None, test_season=None):
    """
    Evalúa el modelo baseline actual (60% 4 Factores + 40% Elo).
    """
    from analysis.four_factors import predecir_probabilidad_cuatro_factores_elo

    train_mask, val_mask, test_mask = _split_temporal(dataset, val_season, test_season)

    resultados = {}

    for split_name, mask in [("val", val_mask), ("test", test_mask)]:
        subset = dataset[mask]
        if subset.empty:
            continue

        predicciones = []
        reales = []

        for _, row in subset.iterrows():
            elo_h = row.get("elo_home_pre", 1500)
            elo_v = row.get("elo_visitor_pre", 1500)

            factores_h = {
                "PETC": row.get("avg_petc", 50),
                "TP": row.get("avg_tp", 0.12),
                "PRO": row.get("avg_pro", 0.25),
                "TTL": row.get("avg_ttl", 0.2),
            }
            factores_v = {
                "PETC": row.get("avg_petc_visitor", 50),
                "TP": row.get("avg_tp_visitor", 0.12),
                "PRO": row.get("avg_pro_visitor", 0.25),
                "TTL": row.get("avg_ttl_visitor", 0.2),
            }

            prob_local = predecir_probabilidad_cuatro_factores_elo(
                factores_h, factores_v, elo_h, elo_v
            )

            predicciones.append(prob_local)
            reales.append(row["win_local"])

        if not predicciones:
            continue

        y_true = np.array(reales)
        y_prob = np.array(predicciones)
        y_pred = (y_prob > 0.5).astype(int)

        resultados[split_name] = calcular_metricas(y_true, y_prob, y_pred)

    return resultados


def comparar_modelos(dataset, val_season=None, test_season=None):
    """
    Compara todos los modelos: baseline 60/40, logística, boosting calibrado.
    """
    features = _filtrar_features(dataset)

    resultados = {}

    print("Evaluando modelo baseline 60/40...")
    resultados["baseline_6040"] = evaluar_modelo_actual_6040(
        dataset, val_season, test_season
    )

    print("Entrenando y evaluando regresión logística...")
    log_info = entrenar_logistica(dataset, features, val_season, test_season)
    if log_info:
        resultados["logistica"] = log_info["metricas"]

    print("Entrenando y evaluando HistGradientBoosting...")
    hgb_info = entrenar_boosting(dataset, features, val_season, test_season, "histgrad")
    if hgb_info:
        hgb_cal = calibrar_modelo(hgb_info, dataset, val_season)
        resultados["histgrad_calibrado"] = hgb_cal["metricas"]

    return resultados


def generar_reporte(resultados: Dict) -> str:
    """Genera un reporte textual comparativo de los modelos."""
    lineas = ["=" * 60, "REPORTE DE EVALUACIÓN DE MODELOS NBA", "=" * 60, ""]

    for modelo_nombre, metricas in resultados.items():
        lineas.append(f"Modelo: {modelo_nombre}")
        lineas.append("-" * 40)

        for split in ["train", "val", "test"]:
            split_metrics = {k: v for k, v in metricas.items() if k.startswith(split)}
            if split_metrics:
                lineas.append(f"  {split.upper()}:")
                for metrica, valor in split_metrics.items():
                    nombre_corto = metrica.replace(f"{split}_", "")
                    if isinstance(valor, float):
                        lineas.append(f"    {nombre_corto}: {valor:.4f}")
                    else:
                        lineas.append(f"    {nombre_corto}: {valor}")

        lineas.append("")

    lineas.append("=" * 60)

    mejor_logloss = None
    mejor_modelo = None
    for nombre, metricas in resultados.items():
        ll = metricas.get("val_logloss_calibrado", metricas.get("val_logloss"))
        if ll is not None:
            if mejor_logloss is None or ll < mejor_logloss:
                mejor_logloss = ll
                mejor_modelo = nombre

    if mejor_modelo:
        lineas.append(f"\nMEJOR MODELO (por val log-loss): {mejor_modelo}")
        lineas.append(f"  Val LogLoss: {mejor_logloss:.4f}")

    return "\n".join(lineas)


if __name__ == "__main__":
    print("Cargando dataset...")
    dataset = cargar_dataset()

    if dataset.empty:
        print("No hay dataset. Ejecuta primero dataset_builder.py")
    else:
        print("Comparando modelos...")
        resultados = comparar_modelos(dataset)

        reporte = generar_reporte(resultados)
        print(reporte)
