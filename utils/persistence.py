"""
Módulo para persistencia de datos en archivos JSON
Permite guardar y cargar datos para evitar recálculos innecesarios
"""

import json
import os
import pandas as pd
from datetime import datetime
from pathlib import Path


# Directorio base — ruta absoluta relativa a este archivo para que funcione
# independientemente del directorio de trabajo (Railway, local, etc.)
DATA_DIR = Path(__file__).resolve().parent.parent / 'data'
DATA_DIR.mkdir(exist_ok=True)


def guardar_dataframe(df, nombre_archivo, subdirectorio=''):
    """
    Guarda un DataFrame en formato JSON.
    
    Args:
        df (pd.DataFrame): DataFrame a guardar
        nombre_archivo (str): Nombre del archivo (sin extensión)
        subdirectorio (str): Subdirectorio dentro de data/ (opcional)
        
    Returns:
        str: Ruta del archivo guardado o None si hay error
    """
    try:
        directorio = DATA_DIR / subdirectorio if subdirectorio else DATA_DIR
        directorio.mkdir(parents=True, exist_ok=True)
        
        archivo = directorio / f"{nombre_archivo}.json"
        
        # Convertir DataFrame a formato JSON
        datos = {
            'fecha_guardado': datetime.now().isoformat(),
            'data': df.to_dict(orient='records'),
            'columnas': df.columns.tolist(),
            'indices': df.index.tolist() if hasattr(df.index, 'tolist') else None
        }
        
        with open(archivo, 'w', encoding='utf-8') as f:
            json.dump(datos, f, indent=2, ensure_ascii=False, default=str)
        
        return str(archivo)
    except Exception as e:
        return None


def cargar_dataframe(nombre_archivo, subdirectorio=''):
    """
    Carga un DataFrame desde un archivo JSON.
    
    Args:
        nombre_archivo (str): Nombre del archivo (sin extensión)
        subdirectorio (str): Subdirectorio dentro de data/ (opcional)
        
    Returns:
        pd.DataFrame: DataFrame cargado o DataFrame vacío si no existe
    """
    try:
        directorio = DATA_DIR / subdirectorio if subdirectorio else DATA_DIR
        archivo = directorio / f"{nombre_archivo}.json"
        
        if not archivo.exists():
            return pd.DataFrame()
        
        with open(archivo, 'r', encoding='utf-8') as f:
            datos = json.load(f)
        
        # Reconstruir DataFrame
        df = pd.DataFrame(datos['data'])
        if datos.get('columnas'):
            df = df[datos['columnas']]
        if datos.get('indices') and len(datos['indices']) == len(df):
            df.index = datos['indices']
        
        return df
    except Exception:
        return pd.DataFrame()


def guardar_resultados_partidos(resultados_df, temporada):
    """
    Guarda los resultados de partidos en un archivo JSON.
    
    Args:
        resultados_df (pd.DataFrame): DataFrame con resultados de partidos
        temporada (str): Temporada actual
        
    Returns:
        str: Ruta del archivo guardado o None
    """
    if resultados_df.empty:
        return None
    
    nombre_archivo = f"resultados_{temporada.replace('-', '_')}"
    return guardar_dataframe(resultados_df, nombre_archivo, 'partidos')


def cargar_resultados_partidos(temporada):
    """
    Carga los resultados de partidos desde un archivo JSON.
    
    Args:
        temporada (str): Temporada a cargar
        
    Returns:
        pd.DataFrame: DataFrame con resultados o DataFrame vacío
    """
    nombre_archivo = f"resultados_{temporada.replace('-', '_')}"
    return cargar_dataframe(nombre_archivo, 'partidos')


def obtener_ultima_fecha_partido(resultados_df):
    """
    Obtiene la fecha del último partido en el DataFrame.
    
    Args:
        resultados_df (pd.DataFrame): DataFrame con resultados
        
    Returns:
        str: Fecha del último partido en formato YYYY-MM-DD o None
    """
    if resultados_df.empty or 'GAME_DATE' not in resultados_df.columns:
        return None
    
    try:
        # Convertir a datetime y obtener la fecha más reciente
        fechas = pd.to_datetime(resultados_df['GAME_DATE'], errors='coerce')
        ultima_fecha = fechas.max()
        if pd.isna(ultima_fecha):
            return None
        return ultima_fecha.strftime('%Y-%m-%d')
    except Exception:
        return None


def actualizar_resultados_partidos(resultados_nuevos, temporada):
    """
    Actualiza los resultados de partidos, combinando datos guardados con nuevos.
    
    Args:
        resultados_nuevos (pd.DataFrame): Nuevos resultados a agregar
        temporada (str): Temporada actual
        
    Returns:
        pd.DataFrame: DataFrame combinado con todos los resultados
    """
    # Cargar resultados existentes
    resultados_existentes = cargar_resultados_partidos(temporada)
    
    if resultados_existentes.empty:
        # Si no hay datos guardados, guardar los nuevos
        if not resultados_nuevos.empty:
            guardar_resultados_partidos(resultados_nuevos, temporada)
        return resultados_nuevos
    
    if resultados_nuevos.empty:
        # Si no hay nuevos, devolver los existentes
        return resultados_existentes
    
    # Combinar y eliminar duplicados
    resultados_combinados = pd.concat([resultados_existentes, resultados_nuevos], ignore_index=True)
    
    # Eliminar duplicados por GAME_ID
    if 'GAME_ID' in resultados_combinados.columns:
        resultados_combinados = resultados_combinados.drop_duplicates(subset=['GAME_ID'], keep='last')
    
    # Ordenar por fecha
    if 'GAME_DATE' in resultados_combinados.columns:
        resultados_combinados = resultados_combinados.sort_values('GAME_DATE')
    
    # Guardar resultados actualizados
    guardar_resultados_partidos(resultados_combinados, temporada)
    
    return resultados_combinados


def guardar_estadisticas_equipos(df_equipos, temporada):
    """
    Guarda las estadísticas de equipos en un archivo JSON.
    
    Args:
        df_equipos (pd.DataFrame): DataFrame con estadísticas de equipos
        temporada (str): Temporada actual
        
    Returns:
        str: Ruta del archivo guardado o None
    """
    if df_equipos.empty:
        return None
    
    nombre_archivo = f"estadisticas_{temporada.replace('-', '_')}"
    return guardar_dataframe(df_equipos, nombre_archivo, 'estadisticas')


def cargar_estadisticas_equipos(temporada):
    """
    Carga las estadísticas de equipos desde un archivo JSON.
    
    Args:
        temporada (str): Temporada a cargar
        
    Returns:
        pd.DataFrame: DataFrame con estadísticas o DataFrame vacío
    """
    nombre_archivo = f"estadisticas_{temporada.replace('-', '_')}"
    return cargar_dataframe(nombre_archivo, 'estadisticas')


def limpiar_datos_antiguos(dias_antiguedad=30):
    """
    Elimina archivos de datos más antiguos que el número de días especificado.
    
    Args:
        dias_antiguedad (int): Días de antigüedad para considerar archivos antiguos
        
    Returns:
        int: Número de archivos eliminados
    """
    try:
        fecha_limite = datetime.now().timestamp() - (dias_antiguedad * 24 * 60 * 60)
        archivos_eliminados = 0
        
        # Recorrer directorio data
        for root, dirs, files in os.walk(DATA_DIR):
            for file in files:
                if file.endswith('.json'):
                    archivo_path = Path(root) / file
                    if archivo_path.stat().st_mtime < fecha_limite:
                        archivo_path.unlink()
                        archivos_eliminados += 1
        
        return archivos_eliminados
    except Exception:
        return 0

