"""
Funciones para crear visualizaciones de datos de NBA - Material Design
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

MD_PRIMARY = '#D0BCFF'
MD_PRIMARY_VARIANT = '#9A82DB'
MD_SECONDARY = '#CCC2DC'
MD_TERTIARY = '#EFB8C8'
MD_GREEN = '#7EDB5A'
MD_RED = '#FFB4AB'
MD_ORANGE = '#FFDEA6'
MD_TEXT_PRIMARY = '#E6E0E9'
MD_TEXT_SECONDARY = '#CAC4D0'
MD_DIVIDER = '#49454F'
MD_SURFACE = 'rgba(0,0,0,0)'
MD_BACKGROUND = 'rgba(0,0,0,0)'
MD_FONT = 'Montserrat, sans-serif'


def _md_layout_defaults(height=450):
    """Retorna configuración base de layout Material Design dark para Plotly."""
    return dict(
        plot_bgcolor=MD_SURFACE,
        paper_bgcolor=MD_BACKGROUND,
        font=dict(color=MD_TEXT_PRIMARY, family=MD_FONT),
        height=height,
        margin=dict(l=20, r=20, t=80, b=50),
    )


def _md_axis(title_text='', tickangle=0):
    """Retorna configuración base de eje Material Design dark."""
    axis = dict(
        tickfont=dict(size=12, color=MD_TEXT_SECONDARY, family=MD_FONT),
        gridcolor=MD_DIVIDER,
        zeroline=False,
    )
    if title_text:
        axis['title'] = dict(
            text=title_text,
            font=dict(size=12, color=MD_TEXT_SECONDARY, family=MD_FONT),
        )
    if tickangle:
        axis['tickangle'] = tickangle
    return axis


def _md_title(text, size=18):
    """Retorna configuración de título Material Design dark."""
    return dict(
        text=f'<b>{text}</b>',
        font=dict(size=size, color=MD_PRIMARY, family=MD_FONT),
        x=0.5,
        xanchor='center',
    )


def _md_legend():
    """Retorna configuración de leyenda Material Design dark."""
    return dict(
        orientation="h",
        yanchor="bottom",
        y=1.02,
        xanchor="center",
        x=0.5,
        font=dict(size=12, color=MD_TEXT_SECONDARY, family=MD_FONT),
        bgcolor='rgba(0,0,0,0)',
        bordercolor=MD_DIVIDER,
    )


def crear_grafico_ratings(comparacion_df, equipo_a, equipo_b):
    """
    Crea un gráfico de barras comparando ratings ofensivos y defensivos.

    Args:
        comparacion_df (pd.DataFrame): DataFrame con datos de comparación
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B

    Returns:
        plotly.graph_objects.Figure: Gráfico de Plotly
    """
    ratings_data = comparacion_df.loc[['Rating Ofensivo', 'Rating Defensivo']].T
    ratings_data.index = [equipo_a, equipo_b]

    equipos = [equipo_a, equipo_b]
    off_ratings = [ratings_data.loc[eq, 'Rating Ofensivo'] for eq in equipos]
    def_ratings = [ratings_data.loc[eq, 'Rating Defensivo'] for eq in equipos]

    fig = go.Figure()

    fig.add_trace(go.Bar(
        name='Rating Ofensivo',
        x=equipos,
        y=off_ratings,
        marker_color=MD_GREEN,
        marker_line_color=MD_PRIMARY,
        marker_line_width=1.5,
        text=[f'{val:.2f}' for val in off_ratings],
        textposition='outside',
        textfont=dict(size=14, color=MD_GREEN, family=MD_FONT),
        hovertemplate='<b>%{x}</b><br>Rating Ofensivo: %{y:.2f}<extra></extra>'
    ))

    fig.add_trace(go.Bar(
        name='Rating Defensivo',
        x=equipos,
        y=def_ratings,
        marker_color=MD_RED,
        marker_line_color=MD_PRIMARY_VARIANT,
        marker_line_width=1.5,
        text=[f'{val:.2f}' for val in def_ratings],
        textposition='outside',
        textfont=dict(size=14, color=MD_RED, family=MD_FONT),
        hovertemplate='<b>%{x}</b><br>Rating Defensivo: %{y:.2f}<extra></extra>'
    ))

    fig.update_layout(
        title=_md_title('Ratings Ofensivo vs Defensivo'),
        xaxis=_md_axis(),
        yaxis=_md_axis('Puntos por 100 Posesiones'),
        barmode='group',
        showlegend=True,
        legend=_md_legend(),
        **_md_layout_defaults(),
    )

    return fig


def crear_grafico_pace(comparacion_df, equipo_a, equipo_b):
    """
    Crea un gráfico de barras comparando el ritmo de juego.

    Args:
        comparacion_df (pd.DataFrame): DataFrame con datos de comparación
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B

    Returns:
        plotly.graph_objects.Figure: Gráfico de Plotly
    """
    pace_a = comparacion_df.loc['Ritmo de Juego', equipo_a]
    pace_b = comparacion_df.loc['Ritmo de Juego', equipo_b]

    fig = go.Figure()

    color_a = MD_PRIMARY if pace_a >= pace_b else MD_SECONDARY
    color_b = MD_PRIMARY if pace_b >= pace_a else MD_SECONDARY

    fig.add_trace(go.Bar(
        x=[equipo_a, equipo_b],
        y=[pace_a, pace_b],
        marker_color=[color_a, color_b],
        marker_line_color=MD_PRIMARY_VARIANT,
        marker_line_width=1.5,
        text=[f'{pace_a:.2f}', f'{pace_b:.2f}'],
        textposition='outside',
        textfont=dict(size=16, color=MD_PRIMARY, family=MD_FONT, weight='bold'),
        hovertemplate='<b>%{x}</b><br>Pace: %{y:.2f} posesiones/48min<extra></extra>'
    ))

    fig.update_layout(
        title=_md_title('Ritmo de Juego (Pace)'),
        xaxis=_md_axis(),
        yaxis=_md_axis('Posesiones por 48 minutos'),
        showlegend=False,
        **_md_layout_defaults(),
    )

    return fig


def crear_grafico_ast_to(comparacion_df, equipo_a, equipo_b):
    """
    Crea un gráfico de barras comparando el ratio AST/TO.

    Args:
        comparacion_df (pd.DataFrame): DataFrame con datos de comparación
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B

    Returns:
        plotly.graph_objects.Figure: Gráfico de Plotly
    """
    ast_to_a = comparacion_df.loc['AST/TO', equipo_a]
    ast_to_b = comparacion_df.loc['AST/TO', equipo_b]

    fig = go.Figure()

    color_a = MD_PRIMARY if ast_to_a >= ast_to_b else MD_SECONDARY
    color_b = MD_PRIMARY if ast_to_b >= ast_to_a else MD_SECONDARY

    fig.add_trace(go.Bar(
        x=[equipo_a, equipo_b],
        y=[ast_to_a, ast_to_b],
        marker_color=[color_a, color_b],
        marker_line_color=MD_PRIMARY_VARIANT,
        marker_line_width=1.5,
        text=[f'{ast_to_a:.2f}', f'{ast_to_b:.2f}'],
        textposition='outside',
        textfont=dict(size=16, color=MD_PRIMARY, family=MD_FONT, weight='bold'),
        hovertemplate='<b>%{x}</b><br>AST/TO: %{y:.2f}<br>Mayor es mejor<extra></extra>'
    ))

    fig.update_layout(
        title=_md_title('Ratio Asistencias / Pérdidas (AST/TO)'),
        xaxis=_md_axis(),
        yaxis=_md_axis('Relación AST/TO'),
        showlegend=False,
        **_md_layout_defaults(),
    )

    return fig


def crear_grafico_3p(comparacion_df, equipo_a, equipo_b):
    """
    Crea un gráfico de barras comparando el porcentaje de tiros de 3 puntos.

    Args:
        comparacion_df (pd.DataFrame): DataFrame con datos de comparación
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B

    Returns:
        plotly.graph_objects.Figure: Gráfico de Plotly
    """
    p3_a = comparacion_df.loc['3P%', equipo_a]
    p3_b = comparacion_df.loc['3P%', equipo_b]

    fig = go.Figure()

    color_a = MD_PRIMARY if p3_a >= p3_b else MD_SECONDARY
    color_b = MD_PRIMARY if p3_b >= p3_a else MD_SECONDARY

    fig.add_trace(go.Bar(
        x=[equipo_a, equipo_b],
        y=[p3_a, p3_b],
        marker_color=[color_a, color_b],
        marker_line_color=MD_PRIMARY_VARIANT,
        marker_line_width=1.5,
        text=[f'{p3_a:.1%}', f'{p3_b:.1%}'],
        textposition='outside',
        textfont=dict(size=16, color=MD_PRIMARY, family=MD_FONT, weight='bold'),
        hovertemplate='<b>%{x}</b><br>3P%: %{y:.1%}<br>Mayor es mejor<extra></extra>'
    ))

    yaxis = _md_axis('Porcentaje de Efectividad')
    yaxis['tickformat'] = '.0%'

    fig.update_layout(
        title=_md_title('Porcentaje de Tiros de 3 Puntos'),
        xaxis=_md_axis(),
        yaxis=yaxis,
        showlegend=False,
        **_md_layout_defaults(),
    )

    return fig


# Peso de cada factor (Oliver 2004) para etiquetas
_FACTOR_WEIGHTS = {'PETC': 40, 'TP': 25, 'PRO': 20, 'TTL': 15}


def crear_grafico_cuatro_factores(factores_df, equipo_a, equipo_b):
    """
    Crea un gráfico de barras horizontales comparando los 4 Factores entre dos equipos.
    Incluye peso de cada factor y colores según quién gana en cada métrica.
    """
    factores = factores_df.index.tolist()
    valores_a = [factores_df.loc[factor, equipo_a] for factor in factores]
    valores_b = [factores_df.loc[factor, equipo_b] for factor in factores]

    etiquetas_y = [f"{f} ({_FACTOR_WEIGHTS.get(f, 0)}%)" for f in factores]

    colores_a = []
    colores_b = []
    for i, factor in enumerate(factores):
        if factor == 'TP':
            mejor_a = valores_a[i] <= valores_b[i]
        else:
            mejor_a = valores_a[i] >= valores_b[i]
        colores_a.append(MD_GREEN if mejor_a else MD_SECONDARY)
        colores_b.append(MD_GREEN if not mejor_a else MD_SECONDARY)

    fig = go.Figure()

    fig.add_trace(go.Bar(
        name=equipo_a,
        y=etiquetas_y,
        x=valores_a,
        orientation='h',
        marker_color=colores_a,
        marker_line_color=MD_PRIMARY,
        marker_line_width=1,
        text=[f'{v:.3f}' if f == 'TP' else f'{v:.2f}' for v, f in zip(valores_a, factores)],
        textposition='inside',
        textfont=dict(size=10, color=MD_TEXT_PRIMARY, family=MD_FONT),
        insidetextanchor='middle',
        hovertemplate=f'<b>{equipo_a}</b><br>%{{y}}<br>Valor: %{{x:.3f}}<extra></extra>',
        width=0.35,
    ))

    fig.add_trace(go.Bar(
        name=equipo_b,
        y=etiquetas_y,
        x=valores_b,
        orientation='h',
        marker_color=colores_b,
        marker_line_color=MD_PRIMARY_VARIANT,
        marker_line_width=1,
        text=[f'{v:.3f}' if f == 'TP' else f'{v:.2f}' for v, f in zip(valores_b, factores)],
        textposition='inside',
        textfont=dict(size=10, color=MD_TEXT_PRIMARY, family=MD_FONT),
        insidetextanchor='middle',
        hovertemplate=f'<b>{equipo_b}</b><br>%{{y}}<br>Valor: %{{x:.3f}}<extra></extra>',
        width=0.35,
    ))

    yaxis = _md_axis('')
    yaxis['tickfont'] = dict(size=11, color=MD_TEXT_SECONDARY, family=MD_FONT)
    yaxis['categoryorder'] = 'array'
    yaxis['categoryarray'] = list(reversed(etiquetas_y))

    fig.update_layout(
        title=dict(
            text='<b>Los 4 Factores (Four Factors)</b>'
                 f'<br><sub style="font-size: 0.72em; color: {MD_TEXT_SECONDARY};">'
                 'Mayor es mejor salvo TP (menor es mejor). Peso entre paréntesis.</sub>',
            font=dict(size=18, color=MD_PRIMARY, family=MD_FONT),
            x=0.5,
            xanchor='center',
        ),
        barmode='group',
        bargap=0.25,
        bargroupgap=0.05,
        xaxis=_md_axis('Valor'),
        yaxis=yaxis,
        showlegend=True,
        legend=_md_legend(),
        **_md_layout_defaults(height=420),
    )
    xaxis = _md_axis('Valor')
    x_max_val = max(max(valores_a), max(valores_b)) if valores_a and valores_b else 1
    xaxis['range'] = [0, x_max_val * 1.08]
    fig.update_layout(xaxis=xaxis, margin=dict(l=140, r=50, t=90, b=50))
    return fig


def crear_grafico_radar_cuatro_factores(factores_df, equipo_a, equipo_b):
    """
    Crea un gráfico de radar comparando los 4 Factores (normalizado 0–100).
    TP se invierte para que mayor área = mejor en todos los ejes.
    """
    factores = factores_df.index.tolist()
    valores_a = [factores_df.loc[factor, equipo_a] for factor in factores]
    valores_b = [factores_df.loc[factor, equipo_b] for factor in factores]

    max_valores = [max(valores_a[i], valores_b[i]) for i in range(len(factores))]

    valores_a_norm = []
    valores_b_norm = []
    for i, factor in enumerate(factores):
        if max_valores[i] == 0:
            valores_a_norm.append(0)
            valores_b_norm.append(0)
        else:
            if factor == 'TP':
                valores_a_norm.append((1 - valores_a[i] / max_valores[i]) * 100)
                valores_b_norm.append((1 - valores_b[i] / max_valores[i]) * 100)
            else:
                valores_a_norm.append((valores_a[i] / max_valores[i]) * 100)
                valores_b_norm.append((valores_b[i] / max_valores[i]) * 100)

    nombres_cortos = {
        'PETC': 'PETC (40%)',
        'TP': 'TP (25%)',
        'PRO': 'PRO (20%)',
        'TTL': 'TTL (15%)',
    }
    etiquetas = [nombres_cortos.get(f, f) for f in factores]

    valores_a_cerrado = valores_a_norm + [valores_a_norm[0]]
    valores_b_cerrado = valores_b_norm + [valores_b_norm[0]]
    etiquetas_cerradas = etiquetas + [etiquetas[0]]

    fig = go.Figure()

    fig.add_trace(go.Scatterpolar(
        r=valores_a_cerrado,
        theta=etiquetas_cerradas,
        fill='toself',
        fillcolor='rgba(208, 188, 255, 0.35)',
        name=equipo_a,
        line=dict(color=MD_PRIMARY, width=2.5),
        marker=dict(size=6, color=MD_PRIMARY),
    ))

    fig.add_trace(go.Scatterpolar(
        r=valores_b_cerrado,
        theta=etiquetas_cerradas,
        fill='toself',
        fillcolor='rgba(255, 180, 171, 0.35)',
        name=equipo_b,
        line=dict(color=MD_RED, width=2.5),
        marker=dict(size=6, color=MD_RED),
    ))

    fig.update_layout(
        polar=dict(
            bgcolor='rgba(0,0,0,0)',
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                tickfont=dict(size=11, color=MD_TEXT_SECONDARY, family=MD_FONT),
                gridcolor=MD_DIVIDER,
                tickvals=[25, 50, 75, 100],
            ),
            angularaxis=dict(
                tickfont=dict(size=12, color=MD_TEXT_PRIMARY, family=MD_FONT),
                linecolor=MD_DIVIDER,
            ),
        ),
        title=dict(
            text='<b>Radar 4 Factores</b>'
                 f'<br><sub style="font-size: 0.72em; color: {MD_TEXT_SECONDARY};">'
                 'Área mayor = mejor (TP invertido). Peso del factor entre paréntesis.</sub>',
            font=dict(size=18, color=MD_PRIMARY, family=MD_FONT),
            x=0.5,
            xanchor='center',
        ),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            font=dict(size=11, color=MD_TEXT_SECONDARY, family=MD_FONT),
            bgcolor='rgba(0,0,0,0)',
        ),
        **_md_layout_defaults(height=480),
    )
    fig.update_layout(margin=dict(l=80, r=80, t=100, b=50))
    return fig


def crear_grafico_elo(ratings_elo, equipo_a=None, equipo_b=None):
    """
    Crea un gráfico de barras mostrando los ratings de Elo de todos los equipos.

    Args:
        ratings_elo (pd.Series): Series con ratings Elo de cada equipo
        equipo_a (str, optional): Nombre del equipo A para resaltar
        equipo_b (str, optional): Nombre del equipo B para resaltar

    Returns:
        plotly.graph_objects.Figure: Gráfico de Plotly
    """
    if ratings_elo.empty:
        fig = go.Figure()
        fig.add_annotation(
            text="No hay datos de Elo disponibles",
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False,
        )
        return fig

    ratings_ordenados = ratings_elo.sort_values(ascending=False)

    colores = []
    for equipo in ratings_ordenados.index:
        if equipo == equipo_a:
            colores.append(MD_PRIMARY)
        elif equipo == equipo_b:
            colores.append(MD_RED)
        else:
            colores.append(MD_SECONDARY)

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=ratings_ordenados.index,
        y=ratings_ordenados.values,
        marker_color=colores,
        marker_line_color=MD_PRIMARY_VARIANT,
        marker_line_width=1,
        text=[f'{val:.0f}' for val in ratings_ordenados.values],
        textposition='outside',
        textfont=dict(size=10, color=MD_PRIMARY, family=MD_FONT),
        hovertemplate='<b>%{x}</b><br>Rating Elo: %{y:.0f}<extra></extra>'
    ))

    fig.update_layout(
        title=_md_title('Ratings Elo de la Temporada'),
        xaxis=_md_axis(tickangle=45),
        yaxis=_md_axis('Rating Elo'),
        showlegend=False,
        **_md_layout_defaults(height=600),
    )
    fig.update_layout(margin=dict(l=20, r=20, t=80, b=150))

    return fig


def _short_team_label(full_name):
    """Última palabra del nombre del equipo para etiquetas de eje (evitar solapamiento)."""
    parts = (full_name or "").strip().split()
    return parts[-1] if len(parts) > 1 else (full_name or "")[:12]


def crear_comparacion_elo(rating_a, rating_b, equipo_a, equipo_b):
    """
    Crea un gráfico comparativo de ratings Elo entre dos equipos.
    Barras horizontales; en eje Y se usan nombres cortos, en hover el nombre completo.
    """
    fig = go.Figure()

    mejor_a = rating_a >= rating_b
    color_a = MD_GREEN if mejor_a else MD_SECONDARY
    color_b = MD_GREEN if not mejor_a else MD_SECONDARY

    diff = rating_a - rating_b
    favor = equipo_a if diff >= 0 else equipo_b

    labels_y_cortos = [_short_team_label(equipo_a), _short_team_label(equipo_b)]

    fig.add_trace(go.Bar(
        y=labels_y_cortos,
        x=[rating_a, rating_b],
        orientation='h',
        marker_color=[color_a, color_b],
        marker_line_color=[MD_PRIMARY, MD_PRIMARY_VARIANT],
        marker_line_width=1,
        text=[f'{rating_a:.0f}', f'{rating_b:.0f}'],
        textposition='inside',
        textfont=dict(size=13, color=MD_TEXT_PRIMARY, family=MD_FONT),
        insidetextanchor='middle',
        customdata=[[equipo_a], [equipo_b]],
        hovertemplate='<b>%{customdata[0]}</b><br>Rating Elo: %{x:.0f}<extra></extra>',
        width=0.5,
    ))

    yaxis = _md_axis('')
    yaxis['tickfont'] = dict(size=12, color=MD_TEXT_PRIMARY, family=MD_FONT)
    yaxis['categoryorder'] = 'array'
    yaxis['categoryarray'] = [labels_y_cortos[1], labels_y_cortos[0]]

    x_min = min(rating_a, rating_b, 1500)
    x_max = max(rating_a, rating_b, 1500)
    padding = (x_max - x_min) * 0.12 or 50
    x_range = [max(1200, x_min - padding), min(1800, x_max + padding)]

    fig.add_vline(
        x=1500,
        line_dash="dash",
        line_color=MD_TEXT_SECONDARY,
        line_width=1.5,
        opacity=0.7,
        annotation_text="Base 1500",
        annotation_position="right",
        annotation_font_size=10,
        annotation_font_color=MD_TEXT_SECONDARY,
    )

    fig.update_layout(
        title=dict(
            text='<b>Comparación Rating Elo</b>'
                 f'<br><sub style="font-size: 0.72em; color: {MD_TEXT_SECONDARY};">'
                 f'Diferencia: {diff:+.0f} a favor de {favor}</sub>',
            font=dict(size=18, color=MD_PRIMARY, family=MD_FONT),
            x=0.5,
            xanchor='center',
        ),
        xaxis=dict(**_md_axis('Rating Elo'), range=x_range),
        yaxis=yaxis,
        showlegend=False,
        **_md_layout_defaults(height=280),
    )
    fig.update_layout(margin=dict(l=100, r=120, t=90, b=50))
    return fig
