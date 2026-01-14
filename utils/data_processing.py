"""
Procesamiento y transformación de datos de NBA
"""

import pandas as pd
from config import COLUMNAS_SELECCIONADAS


def procesar_datos_nba(df_nba):
    """
    Procesa y formatea los datos obtenidos de la API de NBA.
    
    Args:
        df_nba (pd.DataFrame): DataFrame crudo con datos de la API
        
    Returns:
        pd.DataFrame: DataFrame procesado con columnas renombradas y métricas calculadas
    """
    if df_nba.empty:
        return df_nba
    
    # Seleccionar y renombrar columnas
    columnas_a_usar = [col for col in COLUMNAS_SELECCIONADAS.keys() if col in df_nba.columns]
    df_nba = df_nba[columnas_a_usar].rename(columns=COLUMNAS_SELECCIONADAS)
    
    # Calcular AST/TO si las columnas existen
    if 'Asistencias' in df_nba.columns and 'Pérdidas' in df_nba.columns:
        df_nba['AST/TO'] = df_nba['Asistencias'] / df_nba['Pérdidas'].replace(0, 1)  # Evitar división por cero
    
    # Calcular rebotes ofensivos del oponente
    # Los rebotes defensivos de un equipo son los rebotes ofensivos que permitió al oponente
    if 'Rebotes Defensivos' in df_nba.columns:
        # Calcular el promedio de rebotes defensivos de la liga para usar como aproximación
        # cuando comparamos equipos individuales
        promedio_dreb = df_nba['Rebotes Defensivos'].mean()
        df_nba['Rebotes Ofensivos Oponente'] = df_nba['Rebotes Defensivos'].fillna(promedio_dreb)
    elif 'DREB' in df_nba.columns:
        promedio_dreb = df_nba['DREB'].mean()
        df_nba['Rebotes Ofensivos Oponente'] = df_nba['DREB'].fillna(promedio_dreb)
    
    return df_nba


def agregar_ratings_elo(df_nba, temporada='2023-24'):
    """
    Agrega ratings de Elo a los datos de los equipos.
    Usa sistema de actualización inteligente.
    
    Args:
        df_nba (pd.DataFrame): DataFrame con datos de equipos
        temporada (str): Temporada actual
        
    Returns:
        pd.DataFrame: DataFrame con columna 'Rating Elo' agregada
    """
    if df_nba.empty:
        return df_nba
    
    try:
        # Importar aquí para evitar importación circular
        from analysis.elo import obtener_ratings_elo_actualizados
        from utils.database import get_db_manager
        from utils.data_updater import DataUpdater
        
        # Sistema de actualización inteligente
        updater = DataUpdater()
        db = get_db_manager()
        
        # Verificar si necesita actualizar partidos y Elo
        necesita_partidos, _, ultima_fecha = updater.necesita_actualizar_partidos(temporada)
        necesita_elo, _ = updater.necesita_actualizar_ratings_elo(temporada, ultima_fecha)
        
        # Cargar resultados (actualizar si es necesario)
        if necesita_partidos:
            # Actualizar partidos en segundo plano (no bloquea)
            try:
                from utils.game_results import obtener_resultados_simplificado
                resultados_nuevos = obtener_resultados_simplificado(temporada, usar_persistencia=False)
                if not resultados_nuevos.empty:
                    existentes = db.cargar_partidos(temporada)
                    if not existentes.empty:
                        resultados_nuevos = pd.concat([existentes, resultados_nuevos], ignore_index=True)
                        if 'GAME_ID' in resultados_nuevos.columns:
                            resultados_nuevos = resultados_nuevos.drop_duplicates(subset=['GAME_ID'], keep='last')
                    db.guardar_partidos(resultados_nuevos, temporada)
            except Exception:
                pass  # Continuar con datos existentes si falla
        
        resultados_df = db.cargar_partidos(temporada)
        
        # Calcular/actualizar ratings Elo si es necesario
        if necesita_elo and not resultados_df.empty:
            equipos_disponibles = df_nba['Equipo'].unique().tolist()
            ratings_elo = obtener_ratings_elo_actualizados(
                resultados_df,
                equipos_disponibles=equipos_disponibles,
                temporada=temporada,
                usar_persistencia=True,
                db_manager=db
            )
        else:
            # Cargar ratings guardados
            ratings_dict = db.cargar_ratings_elo(temporada)
            ratings_elo = pd.Series(ratings_dict) if ratings_dict else pd.Series()
        
        # Agregar ratings Elo al DataFrame
        df_nba['Rating Elo'] = df_nba['Equipo'].map(ratings_elo).fillna(1500)
        
    except Exception as e:
        # Si hay error, asignar rating base a todos
        df_nba['Rating Elo'] = 1500
    
    return df_nba


def preparar_comparacion(datos_a, datos_b, equipo_a, equipo_b):
    """
    Prepara un DataFrame para la comparación entre dos equipos.
    
    Args:
        datos_a (pd.Series): Datos del equipo A
        datos_b (pd.Series): Datos del equipo B
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B
        
    Returns:
        pd.DataFrame: DataFrame con la comparación entre equipos
    """
    comparacion_df = pd.DataFrame({
        equipo_a: datos_a,
        equipo_b: datos_b
    })
    
    # Excluir columnas no relevantes para la comparación
    from config import COLUMNAS_EXCLUIDAS_COMPARACION
    columnas_a_excluir = [col for col in COLUMNAS_EXCLUIDAS_COMPARACION if col in comparacion_df.index]
    comparacion_df = comparacion_df.drop(columnas_a_excluir)
    
    return comparacion_df

