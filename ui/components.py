"""
Componentes UI reutilizables para la aplicación - Material Design
"""

import streamlit as st
import pandas as pd

from .styles import mi


def render_loading_skeleton(message="Cargando..."):
    """
    Muestra una animación de carga con spinner y skeleton.
    Usar dentro de un placeholder que se reemplazará con el contenido real.
    """
    st.markdown(
        f"""
        <div class="loading-overlay">
            <div class="loading-spinner"></div>
            <span style="color: var(--md-on-surface-variant); font-size: 0.95rem;">{message}</span>
            <div style="display: flex; gap: 8px; margin-top: 0.5rem;">
                <div class="loading-skeleton" style="width: 120px; height: 24px;"></div>
                <div class="loading-skeleton" style="width: 80px; height: 24px;"></div>
                <div class="loading-skeleton" style="width: 100px; height: 24px;"></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_loading_basketball(message="Cargando...", show_progress=True):
    """
    Muestra una animación de basketball girando con barra de progreso.
    Usar dentro de un placeholder que se reemplazará con el contenido real.

    Args:
        message: Mensaje a mostrar
        show_progress: Si True, muestra barra de progreso animada
    """
    progress_html = ""
    if show_progress:
        progress_html = """
        <div class="loading-bar-container">
            <div class="loading-bar"></div>
        </div>
        """

    st.markdown(
        f"""
        <div class="loading-overlay">
            <div class="basketball-loader">
                <div class="basketball">
                    <div class="basketball-lines"></div>
                </div>
            </div>
            <span class="loading-message">{message}</span>
            {progress_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_loading_mini(message=""):
    """Mini indicador de carga para elementos pequeños."""
    if message:
        st.markdown(
            f"""
            <div class="loading-mini">
                <div class="loading-mini-spinner"></div>
                <span>{message}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <div class="loading-mini">
                <div class="loading-mini-spinner"></div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_comparison_table(comparacion_df, equipo_a, equipo_b):
    """
    Renderiza una tabla de comparación estilo Material Design.

    Args:
        comparacion_df (pd.DataFrame): DataFrame con datos de comparación
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B

    Returns:
        None
    """
    categorias = {
        f"{mi('gps_fixed')} Probabilidades Clave": ["Porc. Victoria"],
        f"{mi('bolt')} Eficiencia Ofensiva": ["Rating Ofensivo", "Asistencias"],
        f"{mi('shield')} Eficiencia Defensiva": ["Rating Defensivo", "Pérdidas"],
        f"{mi('speed')} Ritmo de Juego": ["Ritmo de Juego"],
        f"{mi('analytics')} Stats de Creación": ["AST/TO", "3P%"],
    }

    for categoria, metricas in categorias.items():
        metricas_disponibles = [m for m in metricas if m in comparacion_df.index]

        if not metricas_disponibles:
            continue

        st.markdown(f"### {categoria}", unsafe_allow_html=True)

        df_categoria = comparacion_df.loc[metricas_disponibles]

        filas = []
        datos_auxiliares = []

        for idx in metricas_disponibles:
            valor_a = df_categoria.loc[idx, equipo_a]
            valor_b = df_categoria.loc[idx, equipo_b]

            if "Defensivo" in idx or "Pérdidas" in idx:
                es_mejor_a = valor_a < valor_b
            else:
                es_mejor_a = valor_a > valor_b

            if "%" in idx or "Porc" in idx:
                valor_a_str = f"{valor_a:.1%}"
                valor_b_str = f"{valor_b:.1%}"
            elif "Rating" in idx:
                valor_a_str = f"{valor_a:.2f}"
                valor_b_str = f"{valor_b:.2f}"
            else:
                valor_a_str = f"{valor_a:.2f}"
                valor_b_str = f"{valor_b:.2f}"

            def obtener_nombre_corto(nombre_completo):
                """Obtiene un nombre corto del equipo"""
                palabras = nombre_completo.split()
                if len(palabras) > 1:
                    return palabras[0]
                else:
                    return nombre_completo[:8]

            nombre_a_corto = obtener_nombre_corto(equipo_a)
            nombre_b_corto = obtener_nombre_corto(equipo_b)

            if es_mejor_a:
                mejor_str = f"◄ {nombre_a_corto}"
            else:
                mejor_str = f"{nombre_b_corto} ►"

            filas.append(
                {
                    "Métrica": idx,
                    equipo_a: valor_a_str,
                    equipo_b: valor_b_str,
                    "Mejor": mejor_str,
                }
            )

            datos_auxiliares.append(
                {
                    "es_mejor_a": es_mejor_a,
                    "valor_a": valor_a,
                    "valor_b": valor_b,
                }
            )

        df_display = pd.DataFrame(filas)

        def aplicar_estilos(row):
            """Aplica estilos: verde para mejor, rojo para peor"""
            fila_idx = row.name
            aux_data = datos_auxiliares[fila_idx]
            es_mejor_a = aux_data["es_mejor_a"]

            estilos = [""] * len(row)
            columnas = list(row.index)

            idx_equipo_a = columnas.index(equipo_a)
            idx_equipo_b = columnas.index(equipo_b)
            idx_mejor = columnas.index("Mejor")

            estilos[idx_mejor] = (
                "color: #D0BCFF; font-weight: 700; text-align: center;"
                " font-family: monospace; font-size: 1rem;"
            )

            if es_mejor_a:
                estilos[idx_equipo_a] = (
                    "background-color: rgba(30,58,18,0.40); color: #7EDB5A;"
                    " font-weight: 700; font-family: monospace;"
                    " border-left: 3px solid #7EDB5A; padding-left: 0.5rem;"
                )
                estilos[idx_equipo_b] = (
                    "background-color: rgba(147,0,10,0.25); color: #FFB4AB;"
                    " font-weight: 600; font-family: monospace;"
                )
            else:
                estilos[idx_equipo_b] = (
                    "background-color: rgba(30,58,18,0.40); color: #7EDB5A;"
                    " font-weight: 700; font-family: monospace;"
                    " border-left: 3px solid #7EDB5A; padding-left: 0.5rem;"
                )
                estilos[idx_equipo_a] = (
                    "background-color: rgba(147,0,10,0.25); color: #FFB4AB;"
                    " font-weight: 600; font-family: monospace;"
                )

            return estilos

        try:
            df_styled = df_display.style.apply(aplicar_estilos, axis=1)
        except Exception as e:
            st.error(f"Error en estilos: {e}")
            df_styled = df_display

        st.dataframe(df_styled, width="stretch", hide_index=True)


def render_simple_header(equipo_a, equipo_b, temporada):
    """
    Renderiza un header estilo Material Design.
    """
    st.markdown(
        f"""
        <div style='text-align: center; padding: 1.5rem 0;
                     border-bottom: 2px solid var(--md-primary, #6200EE);
                     margin-bottom: 1.5rem;'>
            <h1 style='color: var(--md-primary, #6200EE); margin: 0; font-size: 2rem;
                        font-weight: 700; letter-spacing: 1px;'>
                {equipo_a}
                <span style='color: var(--md-text-secondary, #757575);
                             font-weight: 300;'>VS</span>
                {equipo_b}
            </h1>
            <p style='color: var(--md-text-secondary, #757575); margin: 0.5rem 0 0 0;
                       font-size: 0.85rem; letter-spacing: 1px;
                       text-transform: uppercase;'>
                Temporada {temporada}
            </p>
        </div>
    """,
        unsafe_allow_html=True,
    )


def render_bento_grid(
    datos_a,
    datos_b,
    equipo_a,
    equipo_b,
    net_rating_a,
    net_rating_b,
    prob_a,
    prob_b,
):
    """
    Renderiza un layout Bento Grid con información clave - Material Design.
    Prob bar a ancho completo + 5 stat cards con comparación dinámica.
    """
    st.markdown(
        f"### {mi('gps_fixed')} Probabilidad de Victoria", unsafe_allow_html=True
    )
    prob_a_pct = round(prob_a * 100, 1)
    prob_b_pct = round(prob_b * 100, 1)

    st.markdown(
        f"""
    <div class="md-prob-bar">
        <div class="bar-labels">
            <span><strong>{equipo_a}</strong></span>
            <span><strong>{equipo_b}</strong></span>
        </div>
        <div class="bar-track">
            <div class="bar-fill-a" style='width: {prob_a_pct}%;'>{prob_a_pct}%</div>
            <div class="bar-fill-b" style='width: {prob_b_pct}%;'>{prob_b_pct}%</div>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    st.markdown("---")
    st.markdown(f"### {mi('trending_up')} Estadísticas Clave", unsafe_allow_html=True)

    a_tag = equipo_a.split()[-1] if len(equipo_a.split()) > 1 else equipo_a[:6]
    b_tag = equipo_b.split()[-1] if len(equipo_b.split()) > 1 else equipo_b[:6]

    def _pick_classes(val_a, val_b, lower_is_better=False, neutral_both=False):
        if neutral_both:
            return "neutral", "neutral"
        if lower_is_better:
            better_a = val_a < val_b
        else:
            better_a = val_a > val_b
        if val_a == val_b:
            return "neutral", "neutral"
        return ("positive", "negative") if better_a else ("negative", "positive")

    metrics = [
        (
            "Net Rating",
            net_rating_a,
            net_rating_b,
            False,
            False,
            f"{net_rating_a:+.1f}",
            f"{net_rating_b:+.1f}",
        ),
        (
            "% Victoria",
            datos_a["Porc. Victoria"],
            datos_b["Porc. Victoria"],
            False,
            False,
            f"{datos_a['Porc. Victoria']:.1%}",
            f"{datos_b['Porc. Victoria']:.1%}",
        ),
        (
            "Rating OFF",
            datos_a["Rating Ofensivo"],
            datos_b["Rating Ofensivo"],
            False,
            False,
            f"{datos_a['Rating Ofensivo']:.1f}",
            f"{datos_b['Rating Ofensivo']:.1f}",
        ),
        (
            "Rating DEF",
            datos_a["Rating Defensivo"],
            datos_b["Rating Defensivo"],
            True,
            False,
            f"{datos_a['Rating Defensivo']:.1f}",
            f"{datos_b['Rating Defensivo']:.1f}",
        ),
        (
            "PACE",
            datos_a["Ritmo de Juego"],
            datos_b["Ritmo de Juego"],
            False,
            True,
            f"{datos_a['Ritmo de Juego']:.1f}",
            f"{datos_b['Ritmo de Juego']:.1f}",
        ),
    ]

    cols = st.columns(5)
    for i, (label, va, vb, lower_better, neutral, sa, sb) in enumerate(metrics):
        cls_a, cls_b = _pick_classes(va, vb, lower_better, neutral)
        with cols[i]:
            st.markdown(
                f"""
            <div class="md-stat-card">
                <div class="stat-label">{label}</div>
                <div class="team-row">
                    <span class="team-tag">{a_tag}</span>
                    <span class="stat-value {cls_a}">{sa}</span>
                </div>
                <div class="team-row">
                    <span class="team-tag">{b_tag}</span>
                    <span class="stat-value {cls_b}">{sb}</span>
                </div>
            </div>
            """,
                unsafe_allow_html=True,
            )


def render_metric_card(label, value, delta=None, delta_color="normal"):
    """
    Renderiza una tarjeta de métrica estilo Material Design.

    Args:
        label (str): Etiqueta de la métrica
        value (str): Valor principal
        delta (str): Valor delta (opcional)
        delta_color (str): Color del delta ("normal", "inverse")
    """
    st.metric(label=label, value=value, delta=delta)
