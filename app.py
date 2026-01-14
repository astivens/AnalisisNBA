"""
Aplicación principal de Streamlit para Análisis de Datos NBA
"""

import pandas as pd
import streamlit as st

from nba_api.stats.endpoints import scoreboardv2
from datetime import datetime
from nba_api.stats.endpoints import boxscoretraditionalv2

from config import (
    APP_TITLE,
    APP_PAGE_TITLE,
    DEFAULT_TEAM_A,
    DEFAULT_TEAM_B,
    NUM_TEMPORADAS_RECIENTES
)
from utils import (
    obtener_temporada_actual,
    validar_temporada_disponible,
    generar_lista_temporadas,
    obtener_datos_nba
)
from utils.data_processing import procesar_datos_nba, preparar_comparacion
from analysis.predictions import calcular_net_rating
from analysis.visualizations import (
    crear_grafico_ratings,
    crear_grafico_pace,
    crear_grafico_ast_to,
    crear_grafico_3p,
    crear_grafico_cuatro_factores,
    crear_grafico_radar_cuatro_factores,
    crear_grafico_elo,
    crear_comparacion_elo
)
from analysis.elo import predecir_probabilidad_elo, obtener_diferencia_elo
from utils.data_processing import agregar_ratings_elo
from analysis.four_factors import (
    calcular_cuatro_factores_comparacion,
    calcular_cuatro_factores_equipo,
    predecir_probabilidad_cuatro_factores_elo,
    calcular_score_mejorado_cuatro_factores_elo
)
from ui import render_comparison_table, render_simple_header, render_bento_grid, apply_custom_styles

# Configuración de la página
st.set_page_config(
    layout="wide",
    page_title=APP_PAGE_TITLE,
    page_icon="🏀",
    initial_sidebar_state="expanded"
)

# Aplicar estilos personalizados
apply_custom_styles()

def mostrar_stats_partido():
    """Muestra el boxscore del partido seleccionado."""
    if 'partido_seleccionado' not in st.session_state:
        return # Si no hay partido seleccionado, no hace nada

    game_id = st.session_state.partido_seleccionado
    titulo = st.session_state.nombres_partido

    st.markdown(f"##  Estadísticas: {titulo}")
    
    with st.spinner("Cargando estadísticas en vivo..."):
        try:
            # Obtenemos el BoxScore (estadísticas detalladas)
            box = boxscoretraditionalv2.BoxScoreTraditionalV2(game_id=game_id)
            stats = box.get_data_frames()[0] # [0] son los jugadores

            # Limpiamos un poco los datos para que se vean bien
            columnas_ver = ['PLAYER_NAME', 'TEAM_ABBREVIATION', 'MIN', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'FG_PCT']
            stats_filtradas = stats[columnas_ver].dropna(subset=['MIN'])

            # Mostramos en pestañas por equipo
            equipo_vis = stats_filtradas['TEAM_ABBREVIATION'].unique()[0]
            equipo_loc = stats_filtradas['TEAM_ABBREVIATION'].unique()[1]

            t1, t2 = st.tabs([f" {equipo_vis}", f" {equipo_loc}"])
            
            with t1:
                st.dataframe(stats_filtradas[stats_filtradas['TEAM_ABBREVIATION'] == equipo_vis], use_container_width=True)
            with t2:
                st.dataframe(stats_filtradas[stats_filtradas['TEAM_ABBREVIATION'] == equipo_loc], use_container_width=True)

            if st.button("Cerrar estadísticas"):
                del st.session_state.partido_seleccionado
                st.rerun()

        except Exception as e:
            st.error("Estadísticas no disponibles aún para este partido.")

def render_partidos_hoy_sidebar():
    st.sidebar.markdown("---")
    st.sidebar.markdown("### 📅 PARTIDOS DE HOY")
    
    try:
        hoy = datetime.now().strftime('%Y-%m-%d')
        sb = scoreboardv2.ScoreboardV2(game_date=hoy)
        juegos = sb.get_dict()['resultSets'][0]['rowSet']
        
        if not juegos:
            st.sidebar.info("No hay partidos hoy.")
            return

        for juego in juegos:
            game_id = juego[2]
            game_code = juego[5]
            teams = game_code.split('/')[-1]
            vis, loc = teams[:3], teams[3:]
            estado = juego[4]

            # Al hacer clic, guardamos el ID y cambiamos el modo de vista
            if st.sidebar.button(f"{vis} @ {loc}", key=f"btn_{game_id}", use_container_width=True, help=estado):
                st.session_state.partido_seleccionado = game_id
                st.session_state.nombres_partido = f"{vis} vs {loc}"
                st.rerun() # Forzamos recarga para cambiar la vista inmediatamente
                
    except Exception as e:
        st.sidebar.error("Error al cargar partidos.")




def render_comparison_tabs(comparacion_df, equipo_a, equipo_b, datos_a, datos_b, df_nba):
    """
    Renderiza las pestañas de comparación con diseño mejorado.
    
    Args:
        comparacion_df (pd.DataFrame): DataFrame con datos de comparación
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B
        datos_a (pd.Series): Datos del equipo A
        datos_b (pd.Series): Datos del equipo B
        df_nba (pd.DataFrame): DataFrame completo con todos los equipos
    """
    tab1, tab2, tab3, tab4 = st.tabs([
        "COMPARATIVA",
        "EFICIENCIA",
        " CREACIÓN",
        "4 FACTORES + ELO"
    ])
    
    # Pestaña 1: Tabla Completa
    with tab1:
        st.markdown(f"### Comparación Detallada")
        render_comparison_table(comparacion_df, equipo_a, equipo_b)
    
    # Pestaña 2: Patrones de Juego
    with tab2:
        st.markdown("### Eficiencia y Ritmo")
        
        col1, col2 = st.columns(2)
        
        with col1:
            fig_ratings = crear_grafico_ratings(comparacion_df, equipo_a, equipo_b)
            st.plotly_chart(fig_ratings, use_container_width=True)
        
        with col2:
            fig_pace = crear_grafico_pace(comparacion_df, equipo_a, equipo_b)
            st.plotly_chart(fig_pace, use_container_width=True)
        
        with st.expander("ℹ️ Explicación de Métricas"):
            st.markdown("""
            - **Rating Ofensivo**: Puntos anotados por 100 posesiones (mayor es mejor)
            - **Rating Defensivo**: Puntos permitidos por 100 posesiones (menor es mejor)
            - **Pace**: Ritmo de juego medido en posesiones por 48 minutos
            """)
    
    # Pestaña 3: Creación de Juego
    with tab3:
        st.markdown("### Creación de Juego")
        
        col1, col2 = st.columns(2)
        
        with col1:
            fig_ast_to = crear_grafico_ast_to(comparacion_df, equipo_a, equipo_b)
            st.plotly_chart(fig_ast_to, use_container_width=True)
        
        with col2:
            fig_p3 = crear_grafico_3p(comparacion_df, equipo_a, equipo_b)
            st.plotly_chart(fig_p3, use_container_width=True)
        
        with st.expander("ℹExplicación de Métricas"):
            st.markdown("""
            - **AST/TO**: Relación entre asistencias y pérdidas. Valores más altos indican mejor manejo del balón
            - **3P%**: Porcentaje de efectividad en tiros de 3 puntos. Crítico en el baloncesto moderno
            """)
    
    # Pestaña 4: Los 4 Factores (Mejorados con Elo)
    with tab4:
        st.markdown("### Los 4 Factores (Four Factors) + Elo")
        st.markdown("""
        Los **4 Factores** son las métricas que más se correlacionan con ganar partidos según Oliver (2004).
        Este análisis combina los 4 Factores con el **sistema Elo** para mejorar las predicciones:
        - **PETC** (40%): Porcentaje Efectivo de Tiro de Campo - Efectividad en tiros
        - **TP** (25%): Tasa de Pérdidas - Control del balón (menor es mejor)
        - **PRO** (20%): Porcentaje de Rebote Ofensivo - Segundas oportunidades
        - **TTL** (15%): Tasa de Tiros Libres - Frecuencia de tiros libres
        - **Elo**: Fuerza histórica basada en resultados de partidos
        """)
        
        # Calcular los 4 factores
        factores_df = calcular_cuatro_factores_comparacion(datos_a, datos_b, equipo_a, equipo_b, df_nba)
        factores_a = calcular_cuatro_factores_equipo(datos_a, df_nba)
        factores_b = calcular_cuatro_factores_equipo(datos_b, df_nba)
        
        # Obtener ratings Elo
        rating_elo_a = datos_a.get('Rating Elo', 1500) if 'Rating Elo' in datos_a.index else 1500
        rating_elo_b = datos_b.get('Rating Elo', 1500) if 'Rating Elo' in datos_b.index else 1500
        
        # Calcular predicción mejorada con Elo
        prob_mejorada_a = predecir_probabilidad_cuatro_factores_elo(
            factores_a, factores_b, rating_elo_a, rating_elo_b
        )
        prob_mejorada_b = 1 - prob_mejorada_a
        
        # Calcular scores mejorados
        score_mejorado_a = calcular_score_mejorado_cuatro_factores_elo(factores_a, rating_elo_a)
        score_mejorado_b = calcular_score_mejorado_cuatro_factores_elo(factores_b, rating_elo_b)
        
        col1, col2 = st.columns(2)
        
        with col1:
            fig_factores = crear_grafico_cuatro_factores(factores_df, equipo_a, equipo_b)
            st.plotly_chart(fig_factores, use_container_width=True)
        
        with col2:
            fig_radar = crear_grafico_radar_cuatro_factores(factores_df, equipo_a, equipo_b)
            st.plotly_chart(fig_radar, use_container_width=True)
        
        # Comparación visual de Elo
        if 'Rating Elo' in df_nba.columns:
            st.markdown("### ⚔️ Comparación de Ratings Elo")
            fig_elo_comp = crear_comparacion_elo(rating_elo_a, rating_elo_b, equipo_a, equipo_b)
            st.plotly_chart(fig_elo_comp, use_container_width=True)
            
            # Mostrar información de scores mejorados
            st.markdown("### 📊 Scores Mejorados (4 Factores + Elo)")
            col_score1, col_score2 = st.columns(2)
            with col_score1:
                st.metric(
                    label=f"{equipo_a} - Score Mejorado",
                    value=f"{score_mejorado_a:.2f}",
                    delta=f"Elo: {rating_elo_a:.0f}"
                )
            with col_score2:
                st.metric(
                    label=f"{equipo_b} - Score Mejorado",
                    value=f"{score_mejorado_b:.2f}",
                    delta=f"Elo: {rating_elo_b:.0f}"
                )
        
        # Tabla de valores
        st.markdown("### Valores Detallados")
        st.dataframe(
            factores_df.style.format({
                equipo_a: '{:.3f}',
                equipo_b: '{:.3f}'
            }),
            use_container_width=True
        )
        
        with st.expander("ℹ️ Más sobre los 4 Factores + Elo"):
            st.markdown("""
            **Referencia**: [DSBasketball - 4 Factores](https://dsbasketball.es/index.php/glosario/5-4-factores-four-factor)
            
            **Los 4 Factores** identifican las fortalezas y debilidades estratégicas de un equipo:
            
            1. **PETC (Porcentaje Efectivo de Tiro de Campo)**: 
               - Fórmula: `100 × (TCC + 0.5 × TCC3) / TCI`
               - Mide la efectividad en tiros, dando más peso a los triples
            
            2. **TP (Tasa de Pérdidas)**:
               - Fórmula: `PER / (TCI + 0.44 × TLI + PER)`
               - Mide el control del balón (menor es mejor)
            
            3. **PRO (Porcentaje de Rebote Ofensivo)**:
               - Fórmula: `RO_E / (RO_E + RO_O)`
               - Mide la capacidad de obtener segundas oportunidades
            
            4. **TTL (Tasa de Tiros Libres)**:
               - Fórmula: `TLI / TCI`
               - Mide la frecuencia de tiros libres respecto a tiros de campo
            
            **Importancia**: PETC (40%) > TP (25%) > PRO (20%) > TTL (15%)
            
            **Mejora con Elo:**
            - El sistema Elo aporta información sobre la fuerza histórica del equipo
            - La predicción combina: **60% 4 Factores** + **40% Elo**
            - Esto mejora la precisión al considerar tanto el estilo de juego actual como el rendimiento histórico
            
            **¿Cómo se calcula el Elo?**
            
            1. **Inicialización**: Todos los equipos comienzan con **1500 puntos** (estándar universal)
            
            2. **Procesamiento de partidos**: Se procesan todos los partidos en orden cronológico
            
            3. **Para cada partido**:
               - Se calcula la probabilidad esperada usando: `P = 1 / (1 + 10^((rating_oponente - rating_equipo - ventaja_casa) / 400))`
               - Si el equipo gana: `nuevo_rating = rating_actual + 32 × (1.0 - probabilidad_esperada)`
               - Si el equipo pierde: `nuevo_rating = rating_actual + 32 × (0.0 - probabilidad_esperada)`
            
            4. **Parámetros**:
               - **Rating Base**: 1500 (estándar universal)
               - **Factor K**: 32 (usado por FiveThirtyEight para NBA)
               - **Ventaja de Casa**: 100 puntos (equipo local gana ~60% en NBA)
            
            **Limitación actual**: Solo se usan los últimos 30 días de partidos. Para mayor precisión, se recomienda usar toda la temporada.
            """)


def render_prediction_section(datos_a, datos_b, equipo_a, equipo_b, df_nba):
    """
    Renderiza la sección de predicción de victoria usando el modelo 4 Factores + Elo.
    
    Args:
        datos_a (pd.Series): Datos del equipo A
        datos_b (pd.Series): Datos del equipo B
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B
        df_nba (pd.DataFrame): DataFrame completo con todos los equipos
    """
    st.markdown("---")
    st.markdown("## 🎯 Predicción de Resultado (4 Factores + Elo)")
    
    # Calcular los 4 factores
    factores_a = calcular_cuatro_factores_equipo(datos_a, df_nba)
    factores_b = calcular_cuatro_factores_equipo(datos_b, df_nba)
    
    # Obtener ratings Elo
    rating_elo_a = datos_a.get('Rating Elo', 1500) if 'Rating Elo' in datos_a.index else 1500
    rating_elo_b = datos_b.get('Rating Elo', 1500) if 'Rating Elo' in datos_b.index else 1500
    
    # Calcular predicción mejorada con Elo
    prob_a_decimal = predecir_probabilidad_cuatro_factores_elo(
        factores_a, factores_b, rating_elo_a, rating_elo_b
    )
    prob_b_decimal = 1 - prob_a_decimal
    
    # Calcular scores mejorados
    score_mejorado_a = calcular_score_mejorado_cuatro_factores_elo(factores_a, rating_elo_a)
    score_mejorado_b = calcular_score_mejorado_cuatro_factores_elo(factores_b, rating_elo_b)
    
    prob_a_porc = round(prob_a_decimal * 100, 1)
    prob_b_porc = round(prob_b_decimal * 100, 1)
    
    # Determinar favorito
    favorito = equipo_a if prob_a_porc > prob_b_porc else equipo_b
    favorito_prob = max(prob_a_porc, prob_b_porc)
    
    # Visualizar resultados con diseño mejorado
    col_prob_a, col_spacer, col_prob_b = st.columns([2, 1, 2])
    
    with col_prob_a:
        st.markdown(f"### {equipo_a}")
        st.markdown(f"<div style='text-align: center; padding: 2rem; background: {'#0f1422' if prob_a_porc > prob_b_porc else '#1a2332'}; border-radius: 10px; border: 3px solid {'#00ff88' if prob_a_porc > prob_b_porc else '#1a2332'};'>", unsafe_allow_html=True)
        st.metric(
            label="Probabilidad de Victoria",
            value=f"{prob_a_porc}%",
            delta=f"Score: {score_mejorado_a:.2f}"
        )
        st.markdown(f"<div style='color: #b4b4ff; font-size: 0.75rem; margin-top: 0.5rem;'>Elo: {rating_elo_a:.0f}</div>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
    
    with col_spacer:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown("### VS", unsafe_allow_html=True)
    
    with col_prob_b:
        st.markdown(f"### {equipo_b}")
        st.markdown(f"<div style='text-align: center; padding: 2rem; background: {'#0f1422' if prob_b_porc > prob_a_porc else '#1a2332'}; border-radius: 10px; border: 3px solid {'#00ff88' if prob_b_porc > prob_a_porc else '#1a2332'};'>", unsafe_allow_html=True)
        st.metric(
            label="Probabilidad de Victoria",
            value=f"{prob_b_porc}%",
            delta=f"Score: {score_mejorado_b:.2f}"
        )
        st.markdown(f"<div style='color: #b4b4ff; font-size: 0.75rem; margin-top: 0.5rem;'>Elo: {rating_elo_b:.0f}</div>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
    
    # Barra de probabilidad visual
    st.markdown("###  Visualización de Probabilidades")
    prob_diff = abs(prob_a_porc - prob_b_porc)
    
    if prob_diff < 5:
        st.warning("⚠️ **Encuentro muy parejo!** La diferencia es menor al 5%. Cualquier equipo puede ganar.")
    else:
        st.success(f"✅ **{favorito}** es el favorito con un {favorito_prob}% de probabilidad de victoria.")
    
    # Barra de progreso visual
    st.markdown(f"""
    <div style='background: #0f1422; border: 1px solid #1a2332; border-radius: 10px; padding: 1rem; margin: 1rem 0;'>
        <div style='display: flex; justify-content: space-between; margin-bottom: 0.5rem; color: #b4b4ff;'>
            <span><strong>{equipo_a}</strong></span>
            <span><strong>{equipo_b}</strong></span>
        </div>
        <div style='display: flex; height: 40px; border-radius: 5px; overflow: hidden; background: #1a2332;'>
            <div style='background: linear-gradient(90deg, #00ff88 0%, #00d9ff 100%); width: {prob_a_porc}%; display: flex; align-items: center; justify-content: center; color: #0a0e27; font-weight: bold; font-family: monospace;'>
                {prob_a_porc}%
            </div>
            <div style='background: linear-gradient(90deg, #ff4444 0%, #ff8c00 100%); width: {prob_b_porc}%; display: flex; align-items: center; justify-content: center; color: white; font-weight: bold; font-family: monospace;'>
                {prob_b_porc}%
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # Información adicional
    with st.expander("ℹ️ Sobre el Modelo de Predicción (4 Factores + Elo)"):
        st.markdown(f"""
        **Metodología:**
        - Este modelo combina los **4 Factores** (60%) con el **sistema Elo** (40%) para predecir resultados
        - Los 4 Factores evalúan el estilo de juego actual: PETC (40%), TP (25%), PRO (20%), TTL (15%)
        - El sistema Elo aporta información sobre la fuerza histórica del equipo basada en resultados
        
        **Detalles del Equipo A ({equipo_a}):**
        - Score Mejorado: **{score_mejorado_a:.2f}**
        - Rating Elo: **{rating_elo_a:.0f}**
        - Probabilidad: **{prob_a_porc}%**
        
        **Detalles del Equipo B ({equipo_b}):**
        - Score Mejorado: **{score_mejorado_b:.2f}**
        - Rating Elo: **{rating_elo_b:.0f}**
        - Probabilidad: **{prob_b_porc}%**
        
        **Limitaciones:**
        - Este modelo no considera factores como lesiones, descanso, jugar en casa/visitante
        - Los resultados reales pueden variar significativamente
        - Úsalo como referencia, no como predicción garantizada
        """)


def main():
    """Función principal de la aplicación."""
    
    # 1. Configuración inicial de temporada
    temporada_actual = obtener_temporada_actual()
    temporada_inicial = temporada_actual
    if not validar_temporada_disponible(temporada_actual):
        año_inicio = int(temporada_actual.split('-')[0])
        año_anterior = año_inicio - 1
        temporada_inicial = f"{año_anterior}-{str(año_inicio)[-2:]}"
    
    temporadas_disponibles = generar_lista_temporadas(temporada_inicial, NUM_TEMPORADAS_RECIENTES)
    try:
        indice_default = temporadas_disponibles.index(temporada_inicial)
    except ValueError:
        indice_default = 0

    # ==========================================
    # SIDEBAR: LOGO Y CONFIGURACIÓN
    # ==========================================
    
    # 2. Logo local
    try:
        st.sidebar.image("assets/LOGOSIDE.PNG", use_container_width=True)
    except:
        st.sidebar.error("⚠️ No se encontró LOGOSIDE.PNG en assets")
        
    st.sidebar.markdown("---")

    # 3. Configuración de la Sidebar
    st.sidebar.markdown("### ⚙️ CONFIG")
    
    st.sidebar.markdown(f"""
    <div style='text-align: center; padding: 0.75rem; background: #0f1422; border: 1px solid #00ff88; 
    border-radius: 8px; color: #00ff88; margin-bottom: 1rem;'>
        <div style='font-size: 0.7rem; color: #b4b4ff; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 0.25rem;'>Temporada</div>
        <div style='font-size: 1.25rem; font-weight: 700; font-family: monospace;'>{temporada_inicial}</div>
    </div>
    """, unsafe_allow_html=True)
    
    temporada_seleccionada = st.sidebar.selectbox(
        "TEMPORADA",
        temporadas_disponibles,
        index=indice_default
    )
    
    # 4. Partidos de Hoy (Botones interactivos)
    render_partidos_hoy_sidebar()
    
    st.sidebar.markdown("---")
    
    # Sistema de actualización inteligente
    from utils.data_updater import DataUpdater
    updater = DataUpdater()
    
    # Mostrar estado de actualización
    with st.sidebar.expander("🔄 Estado de Actualización"):
        estado = updater.obtener_estado_actualizacion(temporada_seleccionada)
        
        col1, col2 = st.columns(2)
        with col1:
            if estado['equipos']['necesita_actualizar']:
                st.warning("📊 Equipos")
            else:
                st.success("📊 Equipos")
        
        with col2:
            if estado['partidos']['necesita_actualizar']:
                st.warning("🏀 Partidos")
            else:
                st.success("🏀 Partidos")
        
        col3, col4 = st.columns(2)
        with col3:
            if estado['ratings_elo']['necesita_actualizar']:
                st.warning("⚔️ Elo")
            else:
                st.success("⚔️ Elo")
        
        with col4:
            if estado['factores_cuatro']['necesita_actualizar']:
                st.warning("📈 4 Factores")
            else:
                st.success("📈 4 Factores")
    
    # Botones de actualización
    col_act1, col_act2 = st.sidebar.columns(2)
    with col_act1:
        if st.button("🔄 Actualizar", use_container_width=True):
            with st.spinner("Actualizando datos..."):
                resultado = updater.actualizar_solo_necesario(temporada_seleccionada, forzar=False)
                if resultado['actualizado']:
                    st.success(f"✅ Actualizado: {', '.join(resultado['actualizado'])}")
                if resultado['no_actualizado']:
                    st.info(f"ℹ️ Ya actualizado: {', '.join(resultado['no_actualizado'])}")
                if resultado['errores']:
                    st.error(f"❌ Errores: {len(resultado['errores'])}")
                obtener_datos_nba.clear()
                validar_temporada_disponible.clear()
                st.rerun()
    
    with col_act2:
        if st.button("🔄 Forzar Todo", use_container_width=True):
            with st.spinner("Forzando actualización completa..."):
                resultado = updater.actualizar_solo_necesario(temporada_seleccionada, forzar=True)
                st.success(f"✅ Actualizado: {', '.join(resultado['actualizado'])}")
                if resultado['errores']:
                    st.error(f"❌ Errores: {len(resultado['errores'])}")
                obtener_datos_nba.clear()
                validar_temporada_disponible.clear()
                st.rerun()

    # ==========================================
    # LÓGICA DE VISUALIZACIÓN (EL CAMBIO ESTÁ AQUÍ)
    # ==========================================

    # --- CASO A: VISTA DE ESTADÍSTICAS DE UN PARTIDO ---
    if 'partido_seleccionado' in st.session_state:
        # Botón para salir de la vista de partido y volver a la comparativa
        if st.button("⬅️ VOLVER A COMPARAR EQUIPOS", use_container_width=True):
            del st.session_state.partido_seleccionado
            st.rerun()
            
        mostrar_stats_partido()
        
    # --- CASO B: VISTA DE COMPARATIVA DE EQUIPOS (NORMAL) ---
    else:
        # Obtener y procesar datos (con persistencia)
        df_nba_raw = obtener_datos_nba(temporada=temporada_seleccionada, usar_persistencia=True)
        if df_nba_raw.empty:
            st.error("❌ No se pudieron obtener los datos.")
            st.stop()
        
        df_nba = procesar_datos_nba(df_nba_raw)
        
        # Agregar ratings de Elo (con persistencia mejorada)
        df_nba = agregar_ratings_elo(df_nba, temporada=temporada_seleccionada)
        
        # Selección de equipos en la Sidebar (Solo aparece si no estamos viendo un partido)
        st.sidebar.markdown("### 🏀 COMPARAR EQUIPOS")
        equipos_disponibles = sorted(df_nba['Equipo'].unique().tolist())
        
        equipo_a = st.sidebar.selectbox("EQUIPO A", equipos_disponibles, 
                                       index=equipos_disponibles.index(DEFAULT_TEAM_A) if DEFAULT_TEAM_A in equipos_disponibles else 0)
        
        st.sidebar.markdown("<div style='text-align: center; font-size: 1rem; color: #00d9ff; font-weight: 700;'>VS</div>", unsafe_allow_html=True)
        
        equipo_b = st.sidebar.selectbox("EQUIPO B", equipos_disponibles, 
                                       index=equipos_disponibles.index(DEFAULT_TEAM_B) if DEFAULT_TEAM_B in equipos_disponibles else 1)

        # Renderizado de contenido de comparación
        render_simple_header(equipo_a, equipo_b, temporada_seleccionada)
        
        datos_a = df_nba[df_nba['Equipo'] == equipo_a].iloc[0]
        datos_b = df_nba[df_nba['Equipo'] == equipo_b].iloc[0]
        
        # Calcular predicción usando 4 Factores + Elo
        factores_a = calcular_cuatro_factores_equipo(datos_a, df_nba)
        factores_b = calcular_cuatro_factores_equipo(datos_b, df_nba)
        
        rating_elo_a = datos_a.get('Rating Elo', 1500) if 'Rating Elo' in datos_a.index else 1500
        rating_elo_b = datos_b.get('Rating Elo', 1500) if 'Rating Elo' in datos_b.index else 1500
        
        prob_a = predecir_probabilidad_cuatro_factores_elo(
            factores_a, factores_b, rating_elo_a, rating_elo_b
        )
        prob_b = 1 - prob_a
        
        # Calcular net ratings para el bento grid (información adicional)
        net_rating_a = calcular_net_rating(datos_a['Rating Ofensivo'], datos_a['Rating Defensivo'])
        net_rating_b = calcular_net_rating(datos_b['Rating Ofensivo'], datos_b['Rating Defensivo'])
        
        render_bento_grid(datos_a, datos_b, equipo_a, equipo_b, net_rating_a, net_rating_b, prob_a, prob_b)
        
        comparacion_df = preparar_comparacion(datos_a, datos_b, equipo_a, equipo_b)
        render_comparison_tabs(comparacion_df, equipo_a, equipo_b, datos_a, datos_b, df_nba)
        
        # Mostrar sección de predicción principal
        render_prediction_section(datos_a, datos_b, equipo_a, equipo_b, df_nba)

if __name__ == "__main__":
    main()

