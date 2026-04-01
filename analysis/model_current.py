"""
Modelo baseline actual (60% 4 Factores + 40% Elo).

Este módulo encapsula la lógica de predicción actual de la app
para poder compararla con los modelos ML entrenados.
"""

import numpy as np
from analysis.four_factors import (
    calcular_score_cuatro_factores,
    predecir_probabilidad_cuatro_factores_elo,
)
from analysis.elo import predecir_probabilidad_elo


def predecir_baseline_6040(
    factores_local, factores_visitante, elo_local, elo_visitante
):
    """
    Predicción con pesos fijos 60% 4 Factores + 40% Elo.

    Args:
        factores_local: dict con PETC, TP, PRO, TTL del local
        factores_visitante: dict con PETC, TP, PRO, TTL del visitante
        elo_local: Rating Elo del local
        elo_visitante: Rating Elo del visitante

    Returns:
        float: probabilidad de victoria del local (0-1)
    """
    return predecir_probabilidad_cuatro_factores_elo(
        factores_local,
        factores_visitante,
        elo_local,
        elo_visitante,
        peso_factores=0.6,
        peso_elo=0.4,
    )


def predecir_solo_elo(elo_local, elo_visitante, home_advantage=100):
    """Predicción solo con Elo."""
    return predecir_probabilidad_elo(elo_local, elo_visitante, home_advantage)


def predecir_solo_four_factors(factores_local, factores_visitante):
    """Predicción solo con 4 Factores."""
    score_local = calcular_score_cuatro_factores(factores_local)
    score_visitante = calcular_score_cuatro_factores(factores_visitante)
    diff = score_local - score_visitante
    return 1 / (1 + np.exp(-diff / 5))
