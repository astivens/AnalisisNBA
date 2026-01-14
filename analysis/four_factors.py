"""
Módulo para calcular los 4 Factores (Four Factors) del baloncesto según Oliver (2004)
Basado en: https://dsbasketball.es/index.php/glosario/5-4-factores-four-factor

Los 4 Factores son:
1. PETC (Porcentaje Efectivo de Tiro de Campo) - 40% de importancia
2. TP (Tasa de Pérdidas) - 25% de importancia
3. PRO (Porcentaje de Rebote Ofensivo) - 20% de importancia
4. TTL (Tasa de Tiros Libres) - 15% de importancia

Este módulo también integra el sistema Elo para mejorar las predicciones.
"""

import pandas as pd
import numpy as np


def calcular_petc(fgm, fg3m, fga):
    """
    Calcula el Porcentaje Efectivo de Tiro de Campo (PETC).
    
    Fórmula: PETC = 100 × (TCC + 0.5 × TCC3) / TCI
    Donde:
    - TCC = Tiros de Campo Convertidos
    - TCC3 = Tiros de Campo Convertidos de 3 puntos
    - TCI = Tiros de Campo Intentados
    
    Args:
        fgm (float): Tiros de campo convertidos (FGM)
        fg3m (float): Tiros de 3 puntos convertidos (FG3M)
        fga (float): Tiros de campo intentados (FGA)
        
    Returns:
        float: Porcentaje Efectivo de Tiro de Campo
    """
    if fga == 0:
        return 0.0
    
    # Fórmula: PETC = 100 × (TCC + 0.5 × TCC3) / TCI
    petc = 100 * (fgm + 0.5 * fg3m) / fga
    return petc


def calcular_tp(tov, fga, fta):
    """
    Calcula la Tasa de Pérdidas (TP).
    
    Fórmula: TP = PER / (TCI + 0.44 × TLI + PER)
    Donde:
    - PER = Pérdidas
    - TCI = Tiros de Campo Intentados
    - TLI = Tiros Libres Intentados
    
    Args:
        tov (float): Pérdidas (TOV)
        fga (float): Tiros de campo intentados (FGA)
        fta (float): Tiros libres intentados (FTA)
        
    Returns:
        float: Tasa de Pérdidas (0-1)
    """
    denominador = fga + 0.44 * fta + tov
    if denominador == 0:
        return 0.0
    
    tp = tov / denominador
    return tp


def calcular_pro(oreb, oreb_opp):
    """
    Calcula el Porcentaje de Rebote Ofensivo (PRO).
    
    Fórmula: PRO = RO_E / (RO_E + RO_O)
    Donde:
    - RO_E = Rebotes Ofensivos del Equipo
    - RO_O = Rebotes Ofensivos del Oponente (que son los rebotes defensivos del equipo)
    
    Args:
        oreb (float): Rebotes ofensivos del equipo (OREB)
        oreb_opp (float): Rebotes ofensivos del oponente (DREB del equipo)
        
    Returns:
        float: Porcentaje de Rebote Ofensivo (0-1)
    """
    total = oreb + oreb_opp
    if total == 0:
        return 0.0
    
    pro = oreb / total
    return pro


def calcular_ttl(fta, fga):
    """
    Calcula la Tasa de Tiros Libres (TTL).
    
    Fórmula: TTL = TLI / TCI
    Donde:
    - TLI = Tiros Libres Intentados
    - TCI = Tiros de Campo Intentados
    
    Args:
        fta (float): Tiros libres intentados (FTA)
        fga (float): Tiros de campo intentados (FGA)
        
    Returns:
        float: Tasa de Tiros Libres
    """
    if fga == 0:
        return 0.0
    
    ttl = fta / fga
    return ttl


def calcular_cuatro_factores_equipo(datos_equipo, datos_liga=None):
    """
    Calcula los 4 Factores para un equipo.
    
    Args:
        datos_equipo (pd.Series): Datos del equipo con las estadísticas necesarias
        datos_liga (pd.DataFrame, optional): DataFrame con todos los equipos para calcular
                                            rebotes ofensivos del oponente. Si no se proporciona,
                                            se usa el valor de DREB del equipo.
        
    Returns:
        dict: Diccionario con los 4 factores calculados
    """
    # Función auxiliar para obtener valores de Series o dict
    def obtener_valor(datos, *nombres):
        """Intenta obtener un valor usando diferentes nombres posibles"""
        for nombre in nombres:
            try:
                if isinstance(datos, pd.Series):
                    if nombre in datos.index:
                        return datos[nombre]
                elif hasattr(datos, 'get'):
                    if nombre in datos:
                        return datos[nombre]
            except (KeyError, AttributeError):
                continue
        return 0.0
    
    # Obtener valores necesarios - intentar diferentes nombres de columnas
    fgm = obtener_valor(datos_equipo, 'Tiros Convertidos', 'FGM')
    fg3m = obtener_valor(datos_equipo, 'Triples Convertidos', 'FG3M')
    fga = obtener_valor(datos_equipo, 'Tiros Intentados', 'FGA')
    tov = obtener_valor(datos_equipo, 'Pérdidas', 'TOV')
    fta = obtener_valor(datos_equipo, 'Tiros Libres Intentados', 'FTA')
    oreb = obtener_valor(datos_equipo, 'Rebotes Ofensivos', 'OREB')
    dreb = obtener_valor(datos_equipo, 'Rebotes Defensivos', 'DREB')
    
    # Obtener rebotes ofensivos del oponente
    oreb_opp = obtener_valor(datos_equipo, 'Rebotes Ofensivos Oponente', 'OPP_OREB')
    if oreb_opp == 0:
        oreb_opp = dreb  # Usar DREB como aproximación
    
    # Calcular los 4 factores
    petc = calcular_petc(fgm, fg3m, fga)
    tp = calcular_tp(tov, fga, fta)
    pro = calcular_pro(oreb, oreb_opp)
    ttl = calcular_ttl(fta, fga)
    
    return {
        'PETC': petc,
        'TP': tp,
        'PRO': pro,
        'TTL': ttl
    }


def calcular_cuatro_factores_comparacion(datos_a, datos_b, equipo_a, equipo_b, datos_liga=None):
    """
    Calcula los 4 Factores para dos equipos y prepara una comparación.
    
    Args:
        datos_a (pd.Series): Datos del equipo A
        datos_b (pd.Series): Datos del equipo B
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B
        datos_liga (pd.DataFrame, optional): DataFrame con todos los equipos
        
    Returns:
        pd.DataFrame: DataFrame con la comparación de los 4 factores
    """
    factores_a = calcular_cuatro_factores_equipo(datos_a, datos_liga)
    factores_b = calcular_cuatro_factores_equipo(datos_b, datos_liga)
    
    # Crear DataFrame de comparación
    comparacion = pd.DataFrame({
        equipo_a: [
            factores_a['PETC'],
            factores_a['TP'],
            factores_a['PRO'],
            factores_a['TTL']
        ],
        equipo_b: [
            factores_b['PETC'],
            factores_b['TP'],
            factores_b['PRO'],
            factores_b['TTL']
        ]
    }, index=['PETC', 'TP', 'PRO', 'TTL'])
    
    return comparacion


def obtener_importancia_factores():
    """
    Retorna la importancia ponderada de cada factor según Oliver (2004).
    
    Returns:
        dict: Diccionario con la importancia de cada factor
    """
    return {
        'PETC': 0.40,  # 40% - El más importante
        'TP': 0.25,    # 25%
        'PRO': 0.20,   # 20%
        'TTL': 0.15    # 15%
    }


def calcular_score_cuatro_factores(factores, importancia=None):
    """
    Calcula un score ponderado de los 4 factores.
    
    Args:
        factores (dict): Diccionario con los 4 factores
        importancia (dict, optional): Importancia de cada factor. Si no se proporciona,
                                      se usa la importancia estándar de Oliver (2004).
        
    Returns:
        float: Score ponderado (mayor es mejor)
    """
    if importancia is None:
        importancia = obtener_importancia_factores()
    
    # Para TP, menor es mejor, así que invertimos el valor
    # Normalizamos todos los factores a una escala donde mayor es mejor
    petc_score = factores['PETC'] * importancia['PETC']
    tp_score = (1 - factores['TP']) * importancia['TP']  # Invertimos porque menor TP es mejor
    pro_score = factores['PRO'] * importancia['PRO']
    ttl_score = factores['TTL'] * importancia['TTL']
    
    score_total = petc_score + tp_score + pro_score + ttl_score
    return score_total


def predecir_probabilidad_cuatro_factores_elo(factores_a, factores_b, rating_elo_a, rating_elo_b, 
                                               peso_factores=0.6, peso_elo=0.4):
    """
    Predice la probabilidad de victoria combinando los 4 Factores con el sistema Elo.
    
    Esta función mejora la predicción usando:
    - Los 4 Factores (60%): Análisis de eficiencia y estilo de juego
    - Sistema Elo (40%): Fuerza histórica basada en resultados
    
    Args:
        factores_a (dict): Diccionario con los 4 factores del equipo A
        factores_b (dict): Diccionario con los 4 factores del equipo B
        rating_elo_a (float): Rating Elo del equipo A
        rating_elo_b (float): Rating Elo del equipo B
        peso_factores (float): Peso de los 4 Factores en la predicción (default: 0.6)
        peso_elo (float): Peso del Elo en la predicción (default: 0.4)
        
    Returns:
        float: Probabilidad de victoria del equipo A (0-1)
    """
    from analysis.elo import predecir_probabilidad_elo
    
    # Calcular scores de los 4 Factores
    score_a = calcular_score_cuatro_factores(factores_a)
    score_b = calcular_score_cuatro_factores(factores_b)
    
    # Normalizar scores a probabilidad (usando función logística)
    diferencia_factores = score_a - score_b
    prob_factores = 1 / (1 + np.exp(-diferencia_factores / 5))  # Escala ajustada
    
    # Obtener probabilidad de Elo
    prob_elo = predecir_probabilidad_elo(rating_elo_a, rating_elo_b)
    
    # Combinar ambas probabilidades con pesos
    prob_combinada = (peso_factores * prob_factores) + (peso_elo * prob_elo)
    
    return prob_combinada


def calcular_score_mejorado_cuatro_factores_elo(factores, rating_elo, rating_elo_promedio=1500):
    """
    Calcula un score mejorado de los 4 Factores ajustado por el rating Elo.
    
    El Elo se usa como factor de ajuste que refleja la fuerza histórica del equipo,
    mejorando la evaluación de los 4 Factores.
    
    Args:
        factores (dict): Diccionario con los 4 factores
        rating_elo (float): Rating Elo del equipo
        rating_elo_promedio (float): Rating Elo promedio de la liga (default: 1500)
        
    Returns:
        float: Score mejorado ponderado
    """
    # Calcular score base de los 4 Factores
    score_base = calcular_score_cuatro_factores(factores)
    
    # Ajustar por Elo (normalizar Elo a escala 0-1 y aplicar factor de ajuste)
    factor_elo = (rating_elo - rating_elo_promedio) / 400  # Normalizar diferencia
    factor_elo_ajustado = 1 + (factor_elo * 0.2)  # Ajuste máximo de ±20%
    
    score_mejorado = score_base * factor_elo_ajustado
    
    return score_mejorado

