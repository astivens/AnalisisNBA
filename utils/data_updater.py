"""
Sistema de actualización inteligente de datos
Detecta cambios y actualiza solo lo necesario
"""

import pandas as pd
from datetime import datetime, timedelta
from typing import Optional, Dict, Tuple
from pathlib import Path
import json

from utils.database import get_db_manager, DB_TYPE, DATABASE_URL

# SQLite usa ?; PostgreSQL usa %s
_PLACEHOLDER = "%s" if (DATABASE_URL and DB_TYPE == "postgresql") else "?"


class DataUpdater:
    """
    Gestiona la actualización inteligente de datos.
    Detecta cambios y actualiza solo lo necesario.
    """
    
    def __init__(self):
        self.db = get_db_manager()
        self.CACHE_DURATION = {
            'equipos': timedelta(hours=1),      # Estadísticas cambian poco
            'partidos': timedelta(hours=6),    # Partidos se juegan varias veces al día
            'ratings_elo': timedelta(hours=12), # Solo cambia con nuevos partidos
            'factores_cuatro': timedelta(hours=1)  # Depende de estadísticas
        }
    
    def necesita_actualizar_equipos(self, temporada: str) -> Tuple[bool, Optional[str]]:
        """
        Verifica si las estadísticas de equipos necesitan actualización.
        
        Args:
            temporada: Temporada a verificar
            
        Returns:
            Tuple[bool, Optional[str]]: (necesita_actualizar, razon)
        """
        conn = self.db._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT MAX(fecha_actualizacion) as ultima_actualizacion
            FROM equipos
            WHERE temporada = ''' + _PLACEHOLDER, (temporada,))
        
        result = cursor.fetchone()
        conn.close()
        
        if not result or not result[0]:
            return True, "No hay datos guardados"
        
        ultima_actualizacion = datetime.fromisoformat(result[0])
        tiempo_transcurrido = datetime.now() - ultima_actualizacion
        
        if tiempo_transcurrido > self.CACHE_DURATION['equipos']:
            return True, f"Última actualización hace {tiempo_transcurrido}"
        
        return False, f"Actualizado hace {tiempo_transcurrido}"
    
    def necesita_actualizar_partidos(self, temporada: str) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Verifica si los resultados de partidos necesitan actualización.
        
        Args:
            temporada: Temporada a verificar
            
        Returns:
            Tuple[bool, Optional[str], Optional[str]]: (necesita_actualizar, razon, ultima_fecha_partido)
        """
        conn = self.db._get_connection()
        cursor = conn.cursor()
        
        # Obtener última fecha de partido guardado
        cursor.execute('''
            SELECT MAX(fecha) as ultima_fecha, MAX(fecha_actualizacion) as ultima_actualizacion
            FROM partidos
            WHERE temporada = ''' + _PLACEHOLDER, (temporada,))
        
        result = cursor.fetchone()
        conn.close()
        
        if not result or not result[0]:
            return True, "No hay partidos guardados", None
        
        ultima_fecha_partido = result[0]
        ultima_actualizacion = datetime.fromisoformat(result[1]) if result[1] else None
        tiempo_transcurrido = datetime.now() - ultima_actualizacion if ultima_actualizacion else timedelta(days=1)
        
        # Verificar si han pasado más de X horas desde última actualización
        if tiempo_transcurrido > self.CACHE_DURATION['partidos']:
            return True, f"Última actualización hace {tiempo_transcurrido}", ultima_fecha_partido
        
        return False, f"Actualizado hace {tiempo_transcurrido}", ultima_fecha_partido
    
    def necesita_actualizar_ratings_elo(self, temporada: str, ultima_fecha_partido: Optional[str] = None) -> Tuple[bool, Optional[str]]:
        """
        Verifica si los ratings Elo necesitan actualización.
        
        Args:
            temporada: Temporada a verificar
            ultima_fecha_partido: Última fecha de partido disponible
            
        Returns:
            Tuple[bool, Optional[str]]: (necesita_actualizar, razon)
        """
        conn = self.db._get_connection()
        cursor = conn.cursor()
        
        # Obtener última actualización de ratings
        cursor.execute('''
            SELECT MAX(fecha_actualizacion) as ultima_actualizacion
            FROM ratings_elo
            WHERE temporada = ''' + _PLACEHOLDER, (temporada,))
        
        result = cursor.fetchone()
        conn.close()
        
        if not result or not result[0]:
            return True, "No hay ratings guardados"
        
        ultima_actualizacion = datetime.fromisoformat(result[0])
        
        # Si hay una fecha de partido más reciente, necesitamos actualizar
        if ultima_fecha_partido:
            fecha_partido = datetime.strptime(ultima_fecha_partido, '%Y-%m-%d')
            if fecha_partido > ultima_actualizacion:
                return True, f"Hay partidos nuevos desde {ultima_fecha_partido}"
        
        tiempo_transcurrido = datetime.now() - ultima_actualizacion
        if tiempo_transcurrido > self.CACHE_DURATION['ratings_elo']:
            return True, f"Última actualización hace {tiempo_transcurrido}"
        
        return False, f"Actualizado hace {tiempo_transcurrido}"
    
    def necesita_actualizar_factores_cuatro(self, temporada: str) -> Tuple[bool, Optional[str]]:
        """
        Verifica si los 4 Factores necesitan actualización.
        
        Args:
            temporada: Temporada a verificar
            
        Returns:
            Tuple[bool, Optional[str]]: (necesita_actualizar, razon)
        """
        # Los 4 Factores dependen de las estadísticas de equipos
        # Si las estadísticas se actualizaron, los factores también deben actualizarse
        necesita_equipos, razon_equipos = self.necesita_actualizar_equipos(temporada)
        
        if necesita_equipos:
            return True, f"Estadísticas de equipos necesitan actualización: {razon_equipos}"
        
        # Verificar si los factores existen
        conn = self.db._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT COUNT(*) as count
            FROM factores_cuatro
            WHERE temporada = ''' + _PLACEHOLDER, (temporada,))
        
        result = cursor.fetchone()
        conn.close()
        
        if not result or result[0] == 0:
            return True, "No hay factores calculados"
        
        # Verificar última actualización de factores
        conn = self.db._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT MAX(fecha_calculo) as ultima_calculo
            FROM factores_cuatro
            WHERE temporada = ''' + _PLACEHOLDER, (temporada,))
        
        result = cursor.fetchone()
        conn.close()
        
        if result and result[0]:
            ultima_calculo = datetime.fromisoformat(result[0])
            tiempo_transcurrido = datetime.now() - ultima_calculo
            
            if tiempo_transcurrido > self.CACHE_DURATION['factores_cuatro']:
                return True, f"Último cálculo hace {tiempo_transcurrido}"
        
        return False, "Factores actualizados"
    
    def obtener_estado_actualizacion(self, temporada: str) -> Dict:
        """
        Obtiene el estado completo de actualización para una temporada.
        
        Args:
            temporada: Temporada a verificar
            
        Returns:
            Dict con el estado de cada tipo de dato
        """
        estado = {
            'temporada': temporada,
            'timestamp': datetime.now().isoformat(),
            'equipos': {},
            'partidos': {},
            'ratings_elo': {},
            'factores_cuatro': {}
        }
        
        # Verificar equipos
        necesita, razon = self.necesita_actualizar_equipos(temporada)
        estado['equipos'] = {
            'necesita_actualizar': necesita,
            'razon': razon
        }
        
        # Verificar partidos
        necesita, razon, ultima_fecha = self.necesita_actualizar_partidos(temporada)
        estado['partidos'] = {
            'necesita_actualizar': necesita,
            'razon': razon,
            'ultima_fecha_partido': ultima_fecha
        }
        
        # Verificar ratings Elo
        necesita, razon = self.necesita_actualizar_ratings_elo(temporada, ultima_fecha)
        estado['ratings_elo'] = {
            'necesita_actualizar': necesita,
            'razon': razon
        }
        
        # Verificar factores cuatro
        necesita, razon = self.necesita_actualizar_factores_cuatro(temporada)
        estado['factores_cuatro'] = {
            'necesita_actualizar': necesita,
            'razon': razon
        }
        
        return estado
    
    def actualizar_solo_necesario(self, temporada: str, forzar: bool = False) -> Dict:
        """
        Actualiza solo los datos que necesitan actualización.
        
        Args:
            temporada: Temporada a actualizar
            forzar: Si True, fuerza actualización de todo
            
        Returns:
            Dict con el resultado de la actualización
        """
        resultado = {
            'temporada': temporada,
            'timestamp': datetime.now().isoformat(),
            'actualizado': [],
            'no_actualizado': [],
            'errores': []
        }
        
        estado = self.obtener_estado_actualizacion(temporada)
        
        # Actualizar equipos si es necesario
        if forzar or estado['equipos']['necesita_actualizar']:
            try:
                from utils.nba_api import obtener_datos_nba
                df_equipos = obtener_datos_nba(temporada, usar_persistencia=False)
                if not df_equipos.empty:
                    self.db.guardar_equipos(df_equipos, temporada)
                    resultado['actualizado'].append('equipos')
            except Exception as e:
                resultado['errores'].append(f"Error actualizando equipos: {str(e)}")
        else:
            resultado['no_actualizado'].append('equipos')
        
        # Actualizar partidos si es necesario
        if forzar or estado['partidos']['necesita_actualizar']:
            try:
                from utils.game_results import obtener_resultados_temporada, obtener_resultados_simplificado
                resultados = obtener_resultados_temporada(temporada, usar_persistencia=False)
                if resultados.empty:
                    resultados = obtener_resultados_simplificado(temporada, usar_persistencia=False)
                if not resultados.empty:
                    # Combinar con existentes
                    existentes = self.db.cargar_partidos(temporada)
                    if not existentes.empty:
                        resultados = pd.concat([existentes, resultados], ignore_index=True)
                        if 'GAME_ID' in resultados.columns:
                            resultados = resultados.drop_duplicates(subset=['GAME_ID'], keep='last')
                    self.db.guardar_partidos(resultados, temporada)
                    resultado['actualizado'].append('partidos')
            except Exception as e:
                resultado['errores'].append(f"Error actualizando partidos: {str(e)}")
        else:
            resultado['no_actualizado'].append('partidos')
        
        # Actualizar ratings Elo si es necesario
        if forzar or estado['ratings_elo']['necesita_actualizar']:
            try:
                from analysis.elo import obtener_ratings_elo_actualizados
                resultados_df = self.db.cargar_partidos(temporada)
                if not resultados_df.empty:
                    equipos = self.db.cargar_equipos(temporada)
                    equipos_disponibles = equipos['Equipo'].unique().tolist() if not equipos.empty else None
                    ratings = obtener_ratings_elo_actualizados(
                        resultados_df,
                        equipos_disponibles=equipos_disponibles,
                        temporada=temporada,
                        usar_persistencia=True,
                        db_manager=self.db
                    )
                    if not ratings.empty:
                        ratings_dict = ratings.to_dict()
                        self.db.guardar_ratings_elo(ratings_dict, temporada)
                        resultado['actualizado'].append('ratings_elo')
            except Exception as e:
                resultado['errores'].append(f"Error actualizando ratings Elo: {str(e)}")
        else:
            resultado['no_actualizado'].append('ratings_elo')
        
        # Actualizar factores cuatro si es necesario
        if forzar or estado['factores_cuatro']['necesita_actualizar']:
            try:
                from analysis.four_factors import calcular_cuatro_factores_equipo
                equipos = self.db.cargar_equipos(temporada)
                if not equipos.empty:
                    factores_guardados = []
                    for _, equipo_data in equipos.iterrows():
                        try:
                            factores = calcular_cuatro_factores_equipo(equipo_data, equipos)
                            factores_guardados.append({
                                'equipo': equipo_data.get('Equipo', equipo_data.get('TEAM_NAME', '')),
                                'temporada': temporada,
                                'petc': factores.get('PETC', 0),
                                'tp': factores.get('TP', 0),
                                'pro': factores.get('PRO', 0),
                                'ttl': factores.get('TTL', 0),
                                'score_ponderado': factores.get('score_ponderado', 0)
                            })
                        except Exception:
                            continue  # Continuar con siguiente equipo si falla
                    
                    if factores_guardados:
                        self.db.guardar_factores_cuatro(factores_guardados, temporada)
                        resultado['actualizado'].append('factores_cuatro')
            except Exception as e:
                resultado['errores'].append(f"Error actualizando factores cuatro: {str(e)}")
        else:
            resultado['no_actualizado'].append('factores_cuatro')
        
        return resultado

