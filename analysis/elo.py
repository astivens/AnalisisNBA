"""
Sistema de Rating Elo para equipos de la NBA

El sistema Elo es un método para calcular la fuerza relativa de los equipos
basado en sus resultados históricos. Cuando un equipo gana, su rating aumenta
y el del oponente disminuye, con la cantidad de cambio dependiendo de la
diferencia esperada vs el resultado real.

PARÁMETROS DETERMINADOS:
- ELO_BASE = 1500: Estándar universal del sistema Elo (nivel promedio)
- ELO_K = 32: Factor estándar para deportes profesionales (usado por FiveThirtyEight)
- ELO_HOME_ADVANTAGE = 100: Basado en análisis estadísticos de NBA (equipo local gana ~60%)

PROCESO DE CÁLCULO:
1. Todos los equipos comienzan con 1500 puntos
2. Para cada partido (en orden cronológico):
   a) Se calcula la probabilidad esperada usando la fórmula Elo
   b) Se determina el resultado real (victoria/derrota)
   c) Se actualiza el rating: nuevo_rating = rating_actual + K × (resultado - esperado)
3. Los ratings evolucionan a lo largo de la temporada

FÓRMULAS:
- Probabilidad esperada: P(A) = 1 / (1 + 10^((rating_B - rating_A - home_advantage) / 400))
- Actualización: cambio = K × (resultado_real - resultado_esperado)

Ver ELO_EXPLICACION.md para más detalles.
"""

import pandas as pd
import numpy as np
import json
import os
from datetime import datetime, timedelta


# Constantes del sistema Elo
# Estos valores están basados en estándares de la industria y análisis estadísticos
ELO_BASE = 1500  # Rating inicial estándar (usado universalmente en sistemas Elo)
ELO_K = 32  # Factor K estándar para deportes profesionales (FiveThirtyEight usa K=20-32)
ELO_HOME_ADVANTAGE = 100  # Basado en análisis: equipo local gana ~60% en NBA (equivalente a ~3.5 pts)
ELO_CARRY_FACTOR = 0.75  # Regresión a la media entre temporadas (FiveThirtyEight usa ~0.75)
ELO_HISTORICAL_SEASONS = 5  # Temporadas históricas para calcular Elo base


def calcular_probabilidad_elo(rating_a, rating_b, home_advantage=0):
    """
    Calcula la probabilidad esperada de que el equipo A gane.
    
    Fórmula: P(A) = 1 / (1 + 10^((rating_b - rating_a - home_advantage) / 400))
    
    Args:
        rating_a (float): Rating Elo del equipo A
        rating_b (float): Rating Elo del equipo B
        home_advantage (float): Ventaja del equipo A por jugar en casa (default: 0)
        
    Returns:
        float: Probabilidad de victoria del equipo A (0-1)
    """
    diferencia = rating_b - rating_a - home_advantage
    probabilidad = 1 / (1 + 10 ** (diferencia / 400))
    return probabilidad


def calcular_k_ajustado(margen_victoria, k_base=ELO_K):
    """
    Calcula el factor K ajustado según el margen de victoria.
    Partidos más reñidos tienen menor K, partidos con mayor diferencia tienen mayor K.
    
    Args:
        margen_victoria (float): Diferencia de puntos en el partido
        k_base (float): Factor K base (default: 32)
        
    Returns:
        float: Factor K ajustado
    """
    # Ajustar K según margen de victoria
    # Partidos reñidos (<5 pts): K reducido
    # Partidos normales (5-15 pts): K estándar
    # Partidos con gran diferencia (>15 pts): K aumentado
    if abs(margen_victoria) < 5:
        return k_base * 0.8  # Partidos muy reñidos
    elif abs(margen_victoria) <= 15:
        return k_base  # Partidos normales
    else:
        # Aumentar K para partidos con gran diferencia (hasta 1.5x)
        multiplicador = 1.0 + min(abs(margen_victoria) / 100, 0.5)
        return k_base * multiplicador


def calcular_ventaja_casa_equipo(equipo, resultados_df, ventaja_base=ELO_HOME_ADVANTAGE):
    """
    Calcula la ventaja de casa específica para un equipo basándose en su historial.
    
    Args:
        equipo (str): Nombre del equipo
        resultados_df (pd.DataFrame): DataFrame con resultados históricos
        ventaja_base (float): Ventaja base (default: 100)
        
    Returns:
        float: Ventaja de casa ajustada para el equipo
    """
    if resultados_df.empty:
        return ventaja_base
    
    # Filtrar partidos del equipo como local
    partidos_home = resultados_df[resultados_df['HOME_TEAM'] == equipo]
    
    if partidos_home.empty:
        return ventaja_base
    
    # Calcular win rate en casa
    victorias_home = (partidos_home['HOME_SCORE'] > partidos_home['VISITOR_SCORE']).sum()
    total_home = len(partidos_home)
    win_rate_home = victorias_home / total_home if total_home > 0 else 0.5
    
    # Ajustar ventaja según win rate
    # Win rate 0.5 = ventaja base, win rate 0.7 = ventaja aumentada
    factor_ajuste = 1.0 + (win_rate_home - 0.5) * 0.5  # Ajuste de ±25%
    ventaja_ajustada = ventaja_base * factor_ajuste
    
    # Limitar entre 50 y 150 puntos
    return max(50, min(150, ventaja_ajustada))


def actualizar_elo(rating_ganador, rating_perdedor, resultado_real=1.0, k_factor=ELO_K, 
                   home_advantage=0, margen_victoria=0):
    """
    Actualiza los ratings Elo después de un partido.
    
    Fórmula: nuevo_rating = rating_actual + K_ajustado * (resultado - esperado)
    
    Args:
        rating_ganador (float): Rating Elo del equipo ganador antes del partido
        rating_perdedor (float): Rating Elo del equipo perdedor antes del partido
        resultado_real (float): Resultado real (1.0 = victoria, 0.0 = derrota)
        k_factor (float): Factor K base del sistema Elo (default: 32)
        home_advantage (float): Ventaja por jugar en casa (default: 0)
        margen_victoria (float): Diferencia de puntos en el partido (default: 0)
        
    Returns:
        tuple: (nuevo_rating_ganador, nuevo_rating_perdedor)
    """
    # Ajustar K según margen de victoria
    k_ajustado = calcular_k_ajustado(margen_victoria, k_factor)
    
    # Calcular probabilidad esperada
    prob_esperada = calcular_probabilidad_elo(rating_ganador, rating_perdedor, home_advantage)
    
    # Calcular cambio de rating
    cambio = k_ajustado * (resultado_real - prob_esperada)
    
    # Actualizar ratings
    nuevo_rating_ganador = rating_ganador + cambio
    nuevo_rating_perdedor = rating_perdedor - cambio
    
    return nuevo_rating_ganador, nuevo_rating_perdedor


def calcular_elo_temporada(resultados_df, rating_inicial=ELO_BASE, k_factor=ELO_K, 
                          home_advantage=ELO_HOME_ADVANTAGE, usar_ventaja_especifica=True,
                          usar_k_ajustado=True, ratings_iniciales=None):
    """
    Calcula los ratings Elo para todos los equipos basándose en los resultados de la temporada.
    Incluye mejoras: K ajustado por margen y ventaja de casa específica por equipo.
    
    Args:
        resultados_df (pd.DataFrame): DataFrame con resultados de partidos.
                                      Debe tener columnas: 'HOME_TEAM', 'VISITOR_TEAM', 
                                      'HOME_SCORE', 'VISITOR_SCORE', 'GAME_DATE'
        rating_inicial (float): Rating inicial para equipos nuevos (default: 1500)
        k_factor (float): Factor K base del sistema Elo (default: 32)
        home_advantage (float): Ventaja base por jugar en casa (default: 100)
        usar_ventaja_especifica (bool): Si True, calcula ventaja específica por equipo
        usar_k_ajustado (bool): Si True, ajusta K según margen de victoria
        ratings_iniciales (dict): Ratings carry-over de la temporada anterior (opcional)
        
    Returns:
        dict: Diccionario con los ratings Elo finales de cada equipo
    """
    ratings = dict(ratings_iniciales) if ratings_iniciales else {}
    
    # Calcular ventajas de casa específicas por equipo (si está habilitado)
    ventajas_equipo = {}
    if usar_ventaja_especifica and not resultados_df.empty:
        equipos_unicos = set(resultados_df['HOME_TEAM'].unique()) | set(resultados_df['VISITOR_TEAM'].unique())
        for equipo in equipos_unicos:
            ventajas_equipo[equipo] = calcular_ventaja_casa_equipo(equipo, resultados_df, home_advantage)
    else:
        # Usar ventaja base para todos
        equipos_unicos = set(resultados_df['HOME_TEAM'].unique()) | set(resultados_df['VISITOR_TEAM'].unique()) if not resultados_df.empty else set()
        for equipo in equipos_unicos:
            ventajas_equipo[equipo] = home_advantage
    
    # Ordenar por fecha para procesar partidos cronológicamente
    if 'GAME_DATE' in resultados_df.columns:
        resultados_df = resultados_df.sort_values('GAME_DATE').copy()
    
    # Procesar cada partido
    for idx, partido in resultados_df.iterrows():
        home_team = partido.get('HOME_TEAM', partido.get('HOME_TEAM_NAME', ''))
        visitor_team = partido.get('VISITOR_TEAM', partido.get('VISITOR_TEAM_NAME', ''))
        home_score = partido.get('HOME_SCORE', partido.get('PTS_HOME', 0))
        visitor_score = partido.get('VISITOR_SCORE', partido.get('PTS_AWAY', 0))
        
        # Validar datos
        if not home_team or not visitor_team:
            continue
        if pd.isna(home_score) or pd.isna(visitor_score):
            continue
        
        # Inicializar ratings si no existen
        if home_team not in ratings:
            ratings[home_team] = rating_inicial
        if visitor_team not in ratings:
            ratings[visitor_team] = rating_inicial
        
        # Calcular margen de victoria
        margen = abs(home_score - visitor_score)
        
        # Obtener ventaja de casa (específica o base)
        ventaja_home = ventajas_equipo.get(home_team, home_advantage)
        
        # Determinar ganador y perdedor
        if home_score > visitor_score:
            # Equipo local gana
            nuevo_rating_home, nuevo_rating_visitor = actualizar_elo(
                ratings[home_team],
                ratings[visitor_team],
                resultado_real=1.0,
                k_factor=k_factor,
                home_advantage=ventaja_home,
                margen_victoria=margen if usar_k_ajustado else 0
            )
            ratings[home_team] = nuevo_rating_home
            ratings[visitor_team] = nuevo_rating_visitor
        elif visitor_score > home_score:
            # Equipo visitante gana
            nuevo_rating_visitor, nuevo_rating_home = actualizar_elo(
                ratings[visitor_team],
                ratings[home_team],
                resultado_real=1.0,
                k_factor=k_factor,
                home_advantage=-ventaja_home,  # El visitante no tiene ventaja de casa
                margen_victoria=margen if usar_k_ajustado else 0
            )
            ratings[visitor_team] = nuevo_rating_visitor
            ratings[home_team] = nuevo_rating_home
        # Si hay empate (raro en NBA), no cambiamos ratings
    
    return ratings


def guardar_ratings_elo(ratings_dict, temporada, archivo_base='data/elo_ratings'):
    """
    Guarda los ratings Elo en un archivo JSON para persistencia.
    
    Args:
        ratings_dict (dict): Diccionario con ratings Elo por equipo
        temporada (str): Temporada actual
        archivo_base (str): Ruta base del archivo (sin extensión)
        
    Returns:
        str: Ruta del archivo guardado
    """
    try:
        # Crear directorio si no existe
        directorio = os.path.dirname(archivo_base) if os.path.dirname(archivo_base) else '.'
        if directorio and not os.path.exists(directorio):
            os.makedirs(directorio, exist_ok=True)
        
        # Crear estructura de datos
        datos = {
            'temporada': temporada,
            'fecha_actualizacion': datetime.now().isoformat(),
            'ratings': ratings_dict
        }
        
        # Guardar en archivo
        archivo = f"{archivo_base}_{temporada.replace('-', '_')}.json"
        with open(archivo, 'w', encoding='utf-8') as f:
            json.dump(datos, f, indent=2, ensure_ascii=False)
        
        return archivo
    except Exception as e:
        # Si hay error, continuar sin guardar
        return None


def cargar_ratings_elo(temporada, archivo_base='data/elo_ratings'):
    """
    Carga los ratings Elo desde un archivo JSON si existe.
    
    Args:
        temporada (str): Temporada a cargar
        archivo_base (str): Ruta base del archivo (sin extensión)
        
    Returns:
        dict: Diccionario con ratings Elo o None si no existe
    """
    try:
        archivo = f"{archivo_base}_{temporada.replace('-', '_')}.json"
        if os.path.exists(archivo):
            with open(archivo, 'r', encoding='utf-8') as f:
                datos = json.load(f)
                # Verificar que sea de la temporada correcta
                if datos.get('temporada') == temporada:
                    return datos.get('ratings', {})
    except Exception:
        pass
    
    return None


def obtener_ratings_elo_actualizados(resultados_df, equipos_disponibles=None, rating_inicial=ELO_BASE,
                                    temporada=None, usar_persistencia=True, db_manager=None):
    """
    Obtiene los ratings Elo actualizados para todos los equipos.
    Si un equipo no tiene partidos, se le asigna el rating inicial.
    Incluye persistencia y mejoras (K ajustado, ventaja específica).
    
    Args:
        resultados_df (pd.DataFrame): DataFrame con resultados de partidos
        equipos_disponibles (list, optional): Lista de equipos disponibles
        rating_inicial (float): Rating inicial (default: 1500)
        temporada (str, optional): Temporada actual para persistencia
        usar_persistencia (bool): Si True, guarda y carga ratings desde archivo
        
    Returns:
        pd.Series: Series con ratings Elo de cada equipo
    """
    # Intentar cargar ratings guardados (prioridad: BD > JSON)
    ratings_dict = None
    if usar_persistencia and temporada:
        # Intentar desde base de datos primero
        if db_manager:
            try:
                ratings_dict = db_manager.cargar_ratings_elo(temporada)
            except Exception:
                pass
        
        # Fallback a JSON si BD no tiene datos
        if not ratings_dict:
            ratings_dict = cargar_ratings_elo(temporada)
    
    # Determinar si necesitamos recalcular
    necesita_recalcular = False
    
    if ratings_dict is None:
        # No hay ratings guardados, necesitamos calcular
        necesita_recalcular = True
    elif not resultados_df.empty:
        # Hay resultados nuevos, verificar si hay partidos nuevos
        from utils.persistence import obtener_ultima_fecha_partido, cargar_resultados_partidos
        
        # Obtener última fecha de resultados guardados
        resultados_guardados = cargar_resultados_partidos(temporada)
        ultima_fecha_guardada = obtener_ultima_fecha_partido(resultados_guardados)
        ultima_fecha_nueva = obtener_ultima_fecha_partido(resultados_df)
        
        # Si hay una fecha nueva más reciente, recalcular
        if ultima_fecha_nueva and ultima_fecha_guardada:
            if ultima_fecha_nueva > ultima_fecha_guardada:
                necesita_recalcular = True
        elif ultima_fecha_nueva:
            # Hay resultados nuevos pero no guardados, recalcular
            necesita_recalcular = True
    
    # Recalcular si es necesario
    if necesita_recalcular:
        if resultados_df.empty:
            # Si no hay resultados, usar ratings guardados o iniciales
            if ratings_dict is None:
                if equipos_disponibles:
                    ratings_dict = {equipo: rating_inicial for equipo in equipos_disponibles}
                else:
                    ratings_dict = {}
        else:
            # Calcular ratings Elo con mejoras
            ratings_dict = calcular_elo_temporada(
                resultados_df, 
                rating_inicial=rating_inicial,
                usar_ventaja_especifica=True,
                usar_k_ajustado=True
            )
            
            # Guardar ratings calculados (prioridad: BD > JSON)
            if usar_persistencia and temporada:
                # Guardar en base de datos primero
                if db_manager:
                    try:
                        db_manager.guardar_ratings_elo(ratings_dict, temporada)
                    except Exception:
                        # Fallback a JSON si falla BD
                        guardar_ratings_elo(ratings_dict, temporada)
                else:
                    # Solo JSON si no hay BD
                    guardar_ratings_elo(ratings_dict, temporada)
    
    # Crear Series
    ratings_series = pd.Series(ratings_dict) if ratings_dict else pd.Series()
    
    # Agregar equipos que no tienen partidos con rating inicial
    if equipos_disponibles:
        for equipo in equipos_disponibles:
            if equipo not in ratings_series.index:
                ratings_series[equipo] = rating_inicial
    
    return ratings_series


def _generar_temporadas_historicas(temporada_actual, num_temporadas):
    """Genera la lista de temporadas desde N temporadas atrás hasta la actual."""
    year_start = int(temporada_actual.split("-")[0])
    temporadas = []
    for i in range(num_temporadas, 0, -1):
        y = year_start - i
        temporadas.append(f"{y}-{str(y + 1)[-2:]}")
    temporadas.append(temporada_actual)
    return temporadas


def _aplicar_regresion(ratings, carry_factor=ELO_CARRY_FACTOR, base=ELO_BASE):
    """Aplica regresión a la media entre temporadas: new = base + (old - base) * carry."""
    return {team: base + (elo - base) * carry_factor for team, elo in ratings.items()}


def calcular_elo_historico(temporada_actual, num_temporadas=ELO_HISTORICAL_SEASONS,
                           db_manager=None):
    """
    Calcula ratings Elo con carry-over histórico de múltiples temporadas.
    Las temporadas pasadas se cachean permanentemente; solo la actual se recalcula.

    Args:
        temporada_actual: Temporada en formato "YYYY-YY"
        num_temporadas: Cuántas temporadas históricas usar
        db_manager: DB manager para cache

    Returns:
        pd.Series con ratings Elo por equipo
    """
    from utils.game_results import (
        obtener_resultados_temporada_completa,
        obtener_partidos_hoy_finalizados,
    )

    def _merge_partidos_hoy(resultados_df):
        """Incorpora partidos de hoy finalizados para Elo en tiempo real."""
        hoy = obtener_partidos_hoy_finalizados()
        if hoy.empty:
            return resultados_df
        cols = ["GAME_ID", "GAME_DATE", "HOME_TEAM", "VISITOR_TEAM", "HOME_ABBR", "VISITOR_ABBR", "HOME_SCORE", "VISITOR_SCORE"]
        hoy = hoy[[c for c in cols if c in hoy.columns]]
        if resultados_df.empty:
            return hoy.sort_values("GAME_DATE").reset_index(drop=True)
        merged = pd.concat([resultados_df, hoy], ignore_index=True)
        if "GAME_ID" in merged.columns:
            merged = merged.drop_duplicates(subset=["GAME_ID"], keep="last")
        return merged.sort_values("GAME_DATE").reset_index(drop=True)

    cache_key = f"elo_historico_base_{temporada_actual}"

    if db_manager:
        try:
            cached = db_manager.cargar_ratings_elo(cache_key)
            if cached:
                ratings_carry = cached
                resultados_actual = obtener_resultados_temporada_completa(
                    temporada_actual, db_manager=db_manager
                )
                resultados_actual = _merge_partidos_hoy(resultados_actual)
                if not resultados_actual.empty:
                    ratings_final = calcular_elo_temporada(
                        resultados_actual,
                        usar_ventaja_especifica=True,
                        usar_k_ajustado=True,
                        ratings_iniciales=ratings_carry,
                    )
                    return pd.Series(ratings_final)
                return pd.Series(ratings_carry)
        except Exception:
            pass

    temporadas = _generar_temporadas_historicas(temporada_actual, num_temporadas)

    ratings_carry = {}

    for i, temp in enumerate(temporadas):
        is_current = (temp == temporada_actual)

        resultados = obtener_resultados_temporada_completa(temp, db_manager=db_manager)
        if is_current and not resultados.empty:
            resultados = _merge_partidos_hoy(resultados)

        if resultados.empty:
            if is_current:
                break
            continue

        ratings_temp = calcular_elo_temporada(
            resultados,
            usar_ventaja_especifica=True,
            usar_k_ajustado=True,
            ratings_iniciales=ratings_carry if ratings_carry else None,
        )

        if is_current:
            if db_manager and ratings_carry:
                try:
                    db_manager.guardar_ratings_elo(ratings_carry, cache_key)
                except Exception:
                    pass
            return pd.Series(ratings_temp)

        ratings_carry = _aplicar_regresion(ratings_temp)

    if db_manager and ratings_carry:
        try:
            db_manager.guardar_ratings_elo(ratings_carry, cache_key)
        except Exception:
            pass

    if ratings_carry:
        return pd.Series(ratings_carry)

    return pd.Series()


def predecir_probabilidad_elo(rating_a, rating_b, home_advantage=0):
    """
    Predice la probabilidad de victoria usando ratings Elo.
    
    Args:
        rating_a (float): Rating Elo del equipo A
        rating_b (float): Rating Elo del equipo B
        home_advantage (float): Ventaja del equipo A por jugar en casa (default: 0)
        
    Returns:
        float: Probabilidad de victoria del equipo A (0-1)
    """
    return calcular_probabilidad_elo(rating_a, rating_b, home_advantage)


def obtener_diferencia_elo(rating_a, rating_b):
    """
    Calcula la diferencia de Elo entre dos equipos.
    
    Args:
        rating_a (float): Rating Elo del equipo A
        rating_b (float): Rating Elo del equipo B
        
    Returns:
        float: Diferencia de rating (positiva si A es mejor)
    """
    return rating_a - rating_b

