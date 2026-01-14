"""
Funciones para crear visualizaciones de datos de NBA - Estilo Betting/Fintech
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def crear_grafico_ratings(comparacion_df, equipo_a, equipo_b):
    """
    Crea un gráfico de barras mejorado comparando ratings ofensivos y defensivos.
    
    Args:
        comparacion_df (pd.DataFrame): DataFrame con datos de comparación
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B
        
    Returns:
        plotly.graph_objects.Figure: Gráfico de Plotly
    """
    ratings_data = comparacion_df.loc[['Rating Ofensivo', 'Rating Defensivo']].T
    ratings_data.index = [equipo_a, equipo_b]
    
    # Crear gráfico con valores exactos
    fig = go.Figure()
    
    # Datos
    equipos = [equipo_a, equipo_b]
    off_ratings = [ratings_data.loc[eq, 'Rating Ofensivo'] for eq in equipos]
    def_ratings = [ratings_data.loc[eq, 'Rating Defensivo'] for eq in equipos]
    
    # Barras de Rating Ofensivo (verde neón)
    fig.add_trace(go.Bar(
        name='Rating Ofensivo',
        x=equipos,
        y=off_ratings,
        marker_color='#00ff88',
        marker_line_color='#00d9ff',
        marker_line_width=2,
        text=[f'{val:.2f}' for val in off_ratings],
        textposition='outside',
        textfont=dict(size=14, color='#00ff88', family='monospace'),
        hovertemplate='<b>%{x}</b><br>Rating Ofensivo: %{y:.2f}<extra></extra>'
    ))
    
    # Barras de Rating Defensivo (rojo)
    fig.add_trace(go.Bar(
        name='Rating Defensivo',
        x=equipos,
        y=def_ratings,
        marker_color='#ff4444',
        marker_line_color='#ff8c00',
        marker_line_width=2,
        text=[f'{val:.2f}' for val in def_ratings],
        textposition='outside',
        textfont=dict(size=14, color='#ff4444', family='monospace'),
        hovertemplate='<b>%{x}</b><br>Rating Defensivo: %{y:.2f}<extra></extra>'
    ))
    
    fig.update_layout(
        title=dict(
            text='<b>⚡ Ratings Ofensivo vs Defensivo</b>',
            font=dict(size=18, color='#00d9ff', family='Arial Black'),
            x=0.5,
            xanchor='center'
        ),
        xaxis=dict(
            title='',
            tickfont=dict(size=13, color='#b4b4ff', family='monospace'),
            gridcolor='rgba(180, 180, 255, 0.1)'
        ),
        yaxis=dict(
            title=dict(text='Puntos por 100 Posesiones', font=dict(size=12, color='#b4b4ff')),
            tickfont=dict(size=11, color='#b4b4ff', family='monospace'),
            gridcolor='rgba(180, 180, 255, 0.1)',
            zeroline=False
        ),
        barmode='group',
        plot_bgcolor='#0f1422',
        paper_bgcolor='#0a0e27',
        font=dict(color='#e0e0e0'),
        height=450,
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            font=dict(size=12, color='#b4b4ff'),
            bgcolor='rgba(0,0,0,0)',
            bordercolor='rgba(180, 180, 255, 0.3)'
        ),
        margin=dict(l=20, r=20, t=80, b=50)
    )
    
    return fig


def crear_grafico_pace(comparacion_df, equipo_a, equipo_b):
    """
    Crea un gráfico de barras mejorado comparando el ritmo de juego.
    
    Args:
        comparacion_df (pd.DataFrame): DataFrame con datos de comparación
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B
        
    Returns:
        plotly.graph_objects.Figure: Gráfico de Plotly
    """
    pace_a = comparacion_df.loc['Ritmo de Juego', equipo_a]
    pace_b = comparacion_df.loc['Ritmo de Juego', equipo_b]
    
    # Determinar mejor (mayor pace generalmente es mejor, pero depende del estilo de juego)
    mejor_pace = max(pace_a, pace_b)
    
    fig = go.Figure()
    
    # Colores según qué equipo tiene mayor pace
    color_a = '#00ff88' if pace_a >= pace_b else '#b4b4ff'
    color_b = '#00ff88' if pace_b >= pace_a else '#b4b4ff'
    
    fig.add_trace(go.Bar(
        x=[equipo_a, equipo_b],
        y=[pace_a, pace_b],
        marker_color=[color_a, color_b],
        marker_line_color='#00d9ff',
        marker_line_width=2,
        text=[f'{pace_a:.2f}', f'{pace_b:.2f}'],
        textposition='outside',
        textfont=dict(size=16, color='#00d9ff', family='monospace', weight='bold'),
        hovertemplate='<b>%{x}</b><br>Pace: %{y:.2f} posesiones/48min<extra></extra>'
    ))
    
    fig.update_layout(
        title=dict(
            text='<b>🏃 Ritmo de Juego (Pace)</b>',
            font=dict(size=18, color='#00d9ff', family='Arial Black'),
            x=0.5,
            xanchor='center'
        ),
        xaxis=dict(
            title='',
            tickfont=dict(size=13, color='#b4b4ff', family='monospace'),
            gridcolor='rgba(180, 180, 255, 0.1)'
        ),
        yaxis=dict(
            title=dict(text='Posesiones por 48 minutos', font=dict(size=12, color='#b4b4ff')),
            tickfont=dict(size=11, color='#b4b4ff', family='monospace'),
            gridcolor='rgba(180, 180, 255, 0.1)',
            zeroline=False
        ),
        plot_bgcolor='#0f1422',
        paper_bgcolor='#0a0e27',
        font=dict(color='#e0e0e0'),
        height=450,
        showlegend=False,
        margin=dict(l=20, r=20, t=80, b=50)
    )
    
    return fig


def crear_grafico_ast_to(comparacion_df, equipo_a, equipo_b):
    """
    Crea un gráfico de barras mejorado comparando el ratio AST/TO.
    
    Args:
        comparacion_df (pd.DataFrame): DataFrame con datos de comparación
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B
        
    Returns:
        plotly.graph_objects.Figure: Gráfico de Plotly
    """
    ast_to_a = comparacion_df.loc['AST/TO', equipo_a]
    ast_to_b = comparacion_df.loc['AST/TO', equipo_b]
    
    # Mayor es mejor
    mejor_ast_to = max(ast_to_a, ast_to_b)
    
    fig = go.Figure()
    
    color_a = '#00ff88' if ast_to_a >= ast_to_b else '#b4b4ff'
    color_b = '#00ff88' if ast_to_b >= ast_to_a else '#b4b4ff'
    
    fig.add_trace(go.Bar(
        x=[equipo_a, equipo_b],
        y=[ast_to_a, ast_to_b],
        marker_color=[color_a, color_b],
        marker_line_color='#00d9ff',
        marker_line_width=2,
        text=[f'{ast_to_a:.2f}', f'{ast_to_b:.2f}'],
        textposition='outside',
        textfont=dict(size=16, color='#00d9ff', family='monospace', weight='bold'),
        hovertemplate='<b>%{x}</b><br>AST/TO: %{y:.2f}<br>Mayor es mejor<extra></extra>'
    ))
    
    fig.update_layout(
        title=dict(
            text='<b>🎯 Ratio Asistencias/Pérdidas (AST/TO)</b>',
            font=dict(size=18, color='#00d9ff', family='Arial Black'),
            x=0.5,
            xanchor='center'
        ),
        xaxis=dict(
            title='',
            tickfont=dict(size=13, color='#b4b4ff', family='monospace'),
            gridcolor='rgba(180, 180, 255, 0.1)'
        ),
        yaxis=dict(
            title=dict(text='Relación AST/TO', font=dict(size=12, color='#b4b4ff')),
            tickfont=dict(size=11, color='#b4b4ff', family='monospace'),
            gridcolor='rgba(180, 180, 255, 0.1)',
            zeroline=False
        ),
        plot_bgcolor='#0f1422',
        paper_bgcolor='#0a0e27',
        font=dict(color='#e0e0e0'),
        height=450,
        showlegend=False,
        margin=dict(l=20, r=20, t=80, b=50)
    )
    
    return fig


def crear_grafico_3p(comparacion_df, equipo_a, equipo_b):
    """
    Crea un gráfico de barras mejorado comparando el porcentaje de tiros de 3 puntos.
    
    Args:
        comparacion_df (pd.DataFrame): DataFrame con datos de comparación
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B
        
    Returns:
        plotly.graph_objects.Figure: Gráfico de Plotly
    """
    p3_a = comparacion_df.loc['3P%', equipo_a]
    p3_b = comparacion_df.loc['3P%', equipo_b]
    
    # Mayor es mejor
    mejor_p3 = max(p3_a, p3_b)
    
    fig = go.Figure()
    
    color_a = '#00ff88' if p3_a >= p3_b else '#b4b4ff'
    color_b = '#00ff88' if p3_b >= p3_a else '#b4b4ff'
    
    fig.add_trace(go.Bar(
        x=[equipo_a, equipo_b],
        y=[p3_a, p3_b],
        marker_color=[color_a, color_b],
        marker_line_color='#00d9ff',
        marker_line_width=2,
        text=[f'{p3_a:.1%}', f'{p3_b:.1%}'],
        textposition='outside',
        textfont=dict(size=16, color='#00d9ff', family='monospace', weight='bold'),
        hovertemplate='<b>%{x}</b><br>3P%: %{y:.1%}<br>Mayor es mejor<extra></extra>'
    ))
    
    fig.update_layout(
        title=dict(
            text='<b>🏀 Porcentaje de Tiros de 3 Puntos</b>',
            font=dict(size=18, color='#00d9ff', family='Arial Black'),
            x=0.5,
            xanchor='center'
        ),
        xaxis=dict(
            title='',
            tickfont=dict(size=13, color='#b4b4ff', family='monospace'),
            gridcolor='rgba(180, 180, 255, 0.1)'
        ),
        yaxis=dict(
            title=dict(text='Porcentaje de Efectividad', font=dict(size=12, color='#b4b4ff')),
            tickfont=dict(size=11, color='#b4b4ff', family='monospace'),
            tickformat='.0%',
            gridcolor='rgba(180, 180, 255, 0.1)',
            zeroline=False
        ),
        plot_bgcolor='#0f1422',
        paper_bgcolor='#0a0e27',
        font=dict(color='#e0e0e0'),
        height=450,
        showlegend=False,
        margin=dict(l=20, r=20, t=80, b=50)
    )
    
    return fig


def crear_grafico_cuatro_factores(factores_df, equipo_a, equipo_b):
    """
    Crea un gráfico de barras comparando los 4 Factores entre dos equipos.
    
    Args:
        factores_df (pd.DataFrame): DataFrame con los 4 factores calculados
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B
        
    Returns:
        plotly.graph_objects.Figure: Gráfico de Plotly
    """
    factores = factores_df.index.tolist()
    valores_a = [factores_df.loc[factor, equipo_a] for factor in factores]
    valores_b = [factores_df.loc[factor, equipo_b] for factor in factores]
    
    # Nombres más descriptivos
    nombres_factores = {
        'PETC': 'PETC (Efectividad Tiro)',
        'TP': 'TP (Tasa Pérdidas)',
        'PRO': 'PRO (Rebote Ofensivo)',
        'TTL': 'TTL (Tasa Tiros Libres)'
    }
    etiquetas = [nombres_factores.get(f, f) for f in factores]
    
    fig = go.Figure()
    
    # Determinar qué equipo es mejor en cada factor
    # Para PETC, PRO, TTL: mayor es mejor
    # Para TP: menor es mejor
    colores_a = []
    colores_b = []
    
    for i, factor in enumerate(factores):
        if factor == 'TP':
            # Para TP, menor es mejor
            mejor_a = valores_a[i] <= valores_b[i]
        else:
            # Para los demás, mayor es mejor
            mejor_a = valores_a[i] >= valores_b[i]
        
        colores_a.append('#00ff88' if mejor_a else '#b4b4ff')
        colores_b.append('#00ff88' if not mejor_a else '#b4b4ff')
    
    # Barras del equipo A
    fig.add_trace(go.Bar(
        name=equipo_a,
        x=etiquetas,
        y=valores_a,
        marker_color=colores_a,
        marker_line_color='#00d9ff',
        marker_line_width=2,
        text=[f'{val:.2f}' if factor != 'TP' else f'{val:.3f}' 
              for val, factor in zip(valores_a, factores)],
        textposition='outside',
        textfont=dict(size=12, color='#00ff88', family='monospace'),
        hovertemplate=f'<b>{equipo_a}</b><br>%{{x}}: %{{y:.3f}}<extra></extra>'
    ))
    
    # Barras del equipo B
    fig.add_trace(go.Bar(
        name=equipo_b,
        x=etiquetas,
        y=valores_b,
        marker_color=colores_b,
        marker_line_color='#00d9ff',
        marker_line_width=2,
        text=[f'{val:.2f}' if factor != 'TP' else f'{val:.3f}' 
              for val, factor in zip(valores_b, factores)],
        textposition='outside',
        textfont=dict(size=12, color='#ff4444', family='monospace'),
        hovertemplate=f'<b>{equipo_b}</b><br>%{{x}}: %{{y:.3f}}<extra></extra>'
    ))
    
    fig.update_layout(
        title=dict(
            text='<b>🎯 Los 4 Factores (Four Factors)</b><br><sub style="font-size: 0.7em; color: #b4b4ff;">PETC (40%) | TP (25%) | PRO (20%) | TTL (15%)</sub>',
            font=dict(size=18, color='#00d9ff', family='Arial Black'),
            x=0.5,
            xanchor='center'
        ),
        xaxis=dict(
            title='',
            tickfont=dict(size=12, color='#b4b4ff', family='monospace'),
            gridcolor='rgba(180, 180, 255, 0.1)'
        ),
        yaxis=dict(
            title=dict(text='Valor del Factor', font=dict(size=12, color='#b4b4ff')),
            tickfont=dict(size=11, color='#b4b4ff', family='monospace'),
            gridcolor='rgba(180, 180, 255, 0.1)',
            zeroline=False
        ),
        barmode='group',
        plot_bgcolor='#0f1422',
        paper_bgcolor='#0a0e27',
        font=dict(color='#e0e0e0'),
        height=500,
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            font=dict(size=12, color='#b4b4ff'),
            bgcolor='rgba(0,0,0,0)',
            bordercolor='rgba(180, 180, 255, 0.3)'
        ),
        margin=dict(l=20, r=20, t=100, b=50)
    )
    
    return fig


def crear_grafico_radar_cuatro_factores(factores_df, equipo_a, equipo_b):
    """
    Crea un gráfico de radar (spider chart) comparando los 4 Factores.
    
    Args:
        factores_df (pd.DataFrame): DataFrame con los 4 factores calculados
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B
        
    Returns:
        plotly.graph_objects.Figure: Gráfico de Plotly
    """
    factores = factores_df.index.tolist()
    valores_a = [factores_df.loc[factor, equipo_a] for factor in factores]
    valores_b = [factores_df.loc[factor, equipo_b] for factor in factores]
    
    # Normalizar valores para el radar (0-100)
    # Para TP, invertimos porque menor es mejor
    max_valores = [max(valores_a[i], valores_b[i]) for i in range(len(factores))]
    
    valores_a_norm = []
    valores_b_norm = []
    
    for i, factor in enumerate(factores):
        if max_valores[i] == 0:
            valores_a_norm.append(0)
            valores_b_norm.append(0)
        else:
            if factor == 'TP':
                # Para TP, invertimos: menor valor = mayor score
                valores_a_norm.append((1 - valores_a[i] / max_valores[i]) * 100)
                valores_b_norm.append((1 - valores_b[i] / max_valores[i]) * 100)
            else:
                valores_a_norm.append((valores_a[i] / max_valores[i]) * 100)
                valores_b_norm.append((valores_b[i] / max_valores[i]) * 100)
    
    # Nombres más descriptivos
    nombres_factores = {
        'PETC': 'PETC<br>(Efectividad)',
        'TP': 'TP<br>(Pérdidas)',
        'PRO': 'PRO<br>(Rebote Of.)',
        'TTL': 'TTL<br>(Tiros Libres)'
    }
    etiquetas = [nombres_factores.get(f, f) for f in factores]
    
    fig = go.Figure()
    
    # Cerrar el polígono (añadir el primer valor al final)
    valores_a_norm_cerrado = valores_a_norm + [valores_a_norm[0]]
    valores_b_norm_cerrado = valores_b_norm + [valores_b_norm[0]]
    etiquetas_cerradas = etiquetas + [etiquetas[0]]
    
    fig.add_trace(go.Scatterpolar(
        r=valores_a_norm_cerrado,
        theta=etiquetas_cerradas,
        fill='toself',
        name=equipo_a,
        line_color='#00ff88',
        marker_color='#00ff88',
        line_width=3
    ))
    
    fig.add_trace(go.Scatterpolar(
        r=valores_b_norm_cerrado,
        theta=etiquetas_cerradas,
        fill='toself',
        name=equipo_b,
        line_color='#ff4444',
        marker_color='#ff4444',
        line_width=3,
        opacity=0.6
    ))
    
    fig.update_layout(
        polar=dict(
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                tickfont=dict(size=10, color='#b4b4ff'),
                gridcolor='rgba(180, 180, 255, 0.2)'
            ),
            angularaxis=dict(
                tickfont=dict(size=12, color='#b4b4ff', family='monospace'),
                linecolor='rgba(180, 180, 255, 0.3)'
            )
        ),
        title=dict(
            text='<b>📊 Comparación de 4 Factores (Radar)</b>',
            font=dict(size=18, color='#00d9ff', family='Arial Black'),
            x=0.5,
            xanchor='center'
        ),
        plot_bgcolor='#0f1422',
        paper_bgcolor='#0a0e27',
        font=dict(color='#e0e0e0'),
        height=500,
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            font=dict(size=12, color='#b4b4ff')
        ),
        margin=dict(l=20, r=20, t=100, b=50)
    )
    
    return fig


def crear_grafico_elo(ratings_elo, equipo_a=None, equipo_b=None):
    """
    Crea un gráfico de barras mostrando los ratings de Elo de todos los equipos.
    Si se proporcionan equipos específicos, los resalta.
    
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
            x=0.5, y=0.5, showarrow=False
        )
        return fig
    
    # Ordenar por rating
    ratings_ordenados = ratings_elo.sort_values(ascending=False)
    
    # Determinar colores
    colores = []
    for equipo in ratings_ordenados.index:
        if equipo == equipo_a:
            colores.append('#00ff88')
        elif equipo == equipo_b:
            colores.append('#ff4444')
        else:
            colores.append('#b4b4ff')
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        x=ratings_ordenados.index,
        y=ratings_ordenados.values,
        marker_color=colores,
        marker_line_color='#00d9ff',
        marker_line_width=1.5,
        text=[f'{val:.0f}' for val in ratings_ordenados.values],
        textposition='outside',
        textfont=dict(size=10, color='#00d9ff', family='monospace'),
        hovertemplate='<b>%{x}</b><br>Rating Elo: %{y:.0f}<extra></extra>'
    ))
    
    fig.update_layout(
        title=dict(
            text='<b>📊 Ratings Elo de la Temporada</b>',
            font=dict(size=18, color='#00d9ff', family='Arial Black'),
            x=0.5,
            xanchor='center'
        ),
        xaxis=dict(
            title='',
            tickfont=dict(size=10, color='#b4b4ff', family='monospace'),
            tickangle=45,
            gridcolor='rgba(180, 180, 255, 0.1)'
        ),
        yaxis=dict(
            title=dict(text='Rating Elo', font=dict(size=12, color='#b4b4ff')),
            tickfont=dict(size=11, color='#b4b4ff', family='monospace'),
            gridcolor='rgba(180, 180, 255, 0.1)',
            zeroline=False
        ),
        plot_bgcolor='#0f1422',
        paper_bgcolor='#0a0e27',
        font=dict(color='#e0e0e0'),
        height=600,
        showlegend=False,
        margin=dict(l=20, r=20, t=80, b=150)
    )
    
    return fig


def crear_comparacion_elo(rating_a, rating_b, equipo_a, equipo_b):
    """
    Crea un gráfico comparativo de ratings Elo entre dos equipos.
    
    Args:
        rating_a (float): Rating Elo del equipo A
        rating_b (float): Rating Elo del equipo B
        equipo_a (str): Nombre del equipo A
        equipo_b (str): Nombre del equipo B
        
    Returns:
        plotly.graph_objects.Figure: Gráfico de Plotly
    """
    fig = go.Figure()
    
    # Determinar mejor equipo
    mejor_a = rating_a >= rating_b
    
    color_a = '#00ff88' if mejor_a else '#b4b4ff'
    color_b = '#00ff88' if not mejor_a else '#b4b4ff'
    
    fig.add_trace(go.Bar(
        x=[equipo_a, equipo_b],
        y=[rating_a, rating_b],
        marker_color=[color_a, color_b],
        marker_line_color='#00d9ff',
        marker_line_width=2,
        text=[f'{rating_a:.0f}', f'{rating_b:.0f}'],
        textposition='outside',
        textfont=dict(size=16, color='#00d9ff', family='monospace', weight='bold'),
        hovertemplate='<b>%{x}</b><br>Rating Elo: %{y:.0f}<extra></extra>'
    ))
    
    # Línea de referencia en 1500
    fig.add_hline(
        y=1500,
        line_dash="dash",
        line_color="#b4b4ff",
        opacity=0.5,
        annotation_text="Rating Base (1500)",
        annotation_position="right",
        annotation_font_size=10,
        annotation_font_color="#b4b4ff"
    )
    
    fig.update_layout(
        title=dict(
            text='<b>⚔️ Comparación de Ratings Elo</b>',
            font=dict(size=18, color='#00d9ff', family='Arial Black'),
            x=0.5,
            xanchor='center'
        ),
        xaxis=dict(
            title='',
            tickfont=dict(size=13, color='#b4b4ff', family='monospace'),
            gridcolor='rgba(180, 180, 255, 0.1)'
        ),
        yaxis=dict(
            title=dict(text='Rating Elo', font=dict(size=12, color='#b4b4ff')),
            tickfont=dict(size=11, color='#b4b4ff', family='monospace'),
            gridcolor='rgba(180, 180, 255, 0.1)',
            zeroline=False
        ),
        plot_bgcolor='#0f1422',
        paper_bgcolor='#0a0e27',
        font=dict(color='#e0e0e0'),
        height=400,
        showlegend=False,
        margin=dict(l=20, r=20, t=80, b=50)
    )
    
    return fig
