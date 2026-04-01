"""
NBA Analytics — Aplicación principal de Streamlit
"""

import pandas as pd
import streamlit as st
from datetime import datetime
import threading
import time
import os

try:
    from streamlit_autorefresh import st_autorefresh
except ImportError:
    st_autorefresh = None

from auth import (
    init_auth,
    authenticate,
    validate_session,
    invalidate_session,
    check_rate_limit,
    log_prediction,
    cleanup_expired_sessions,
)

from utils.nba_cdn import (
    get_scoreboard,
    get_live_team_stats,
    get_box_score_teams,
    get_player_stats_df as get_cdn_player_stats_df,
)
from nba_api.stats.static import teams as nba_teams

from config import (
    APP_PAGE_TITLE,
    DEFAULT_TEAM_A,
    DEFAULT_TEAM_B,
    NUM_TEMPORADAS_RECIENTES,
)
from utils import (
    obtener_temporada_actual,
    validar_temporada_disponible,
    generar_lista_temporadas,
    obtener_datos_nba,
)
from utils.data_processing import (
    agregar_ratings_elo,
    preparar_comparacion,
    procesar_datos_nba,
)
from utils.data_updater import DataUpdater
from analysis.four_factors import (
    calcular_cuatro_factores_comparacion,
    calcular_cuatro_factores_equipo,
    calcular_score_mejorado_cuatro_factores_elo,
    predecir_probabilidad_cuatro_factores_elo,
)
from analysis.predictions import calcular_net_rating
from ml.model_inference import (
    predecir_partido as predecir_ml,
    reset_cache as reset_ml_cache,
)
from ml.live_prediction import predecir_en_vivo, get_model_stats as get_live_model_stats
from analysis.visualizations import (
    crear_comparacion_elo,
    crear_grafico_3p,
    crear_grafico_ast_to,
    crear_grafico_cuatro_factores,
    crear_grafico_pace,
    crear_grafico_radar_cuatro_factores,
    crear_grafico_ratings,
)
from ui import (
    apply_custom_styles,
    render_bento_grid,
    render_comparison_table,
    render_loading_skeleton,
    render_loading_basketball,
)
from ui.styles import mi


# ──────────────────────────────────────────────
# Page Configuration
# ──────────────────────────────────────────────

st.set_page_config(
    layout="wide",
    page_title=APP_PAGE_TITLE,
    page_icon="🏀",
    initial_sidebar_state="expanded",
)

apply_custom_styles()


# ──────────────────────────────────────────────
# Cached Resources - Evita recargar modelos en cada request
# ──────────────────────────────────────────────


@st.cache_resource(show_spinner=False)
def get_cached_ml_model():
    """Carga el modelo ML una sola vez y lo cachea."""
    from ml.model_inference import cargar_modelo as _cargar

    return _cargar()


@st.cache_resource(show_spinner=False)
def get_cached_live_models():
    """Carga los modelos en vivo una sola vez."""
    from ml.live_prediction import _load_live_models

    return _load_live_models()


# ──────────────────────────────────────────────
# Smart Cache Helpers - Mantiene datos sin recargar página
# ──────────────────────────────────────────────


def load_cached_data(key, loader_func, ttl_seconds=300):
    """
    Carga datos con caché en session_state.
    Solo recarga si los datos no existen o pasaron más de ttl_seconds.

    Args:
        key: Clave única para identificar los datos en session_state
        loader_func: Función que carga los datos (sin argumentos)
        ttl_seconds: Tiempo de vida del caché en segundos (default: 5 min)

    Returns:
        Los datos cargados o del caché
    """
    import time

    cache_key = f"cache_{key}"
    timestamp_key = f"cache_{key}_timestamp"

    now = time.time()
    last_load = st.session_state.get(timestamp_key, 0)

    if cache_key not in st.session_state or (now - last_load) > ttl_seconds:
        st.session_state[cache_key] = loader_func()
        st.session_state[timestamp_key] = now

    return st.session_state[cache_key]


def invalidate_cache(key):
    """Invalida el caché de un dato específico."""
    cache_key = f"cache_{key}"
    timestamp_key = f"cache_{key}_timestamp"
    if cache_key in st.session_state:
        del st.session_state[cache_key]
    if timestamp_key in st.session_state:
        del st.session_state[timestamp_key]


def invalidate_all_caches():
    """Invalida todos los cachés de la aplicación."""
    keys_to_remove = [
        k for k in list(st.session_state.keys()) if k.startswith("cache_")
    ]
    for k in keys_to_remove:
        del st.session_state[k]


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────


def _get_elo_rating(datos):
    """Safely extract Elo rating from team data with fallback to 1500."""
    if "Rating Elo" in datos.index:
        return datos.get("Rating Elo", 1500)
    return 1500


def _build_match_context(datos_a, datos_b, equipo_a, equipo_b, df_nba):
    """Compute all derived matchup data once and bundle into dict."""
    factores_a = calcular_cuatro_factores_equipo(datos_a, df_nba)
    factores_b = calcular_cuatro_factores_equipo(datos_b, df_nba)
    rating_elo_a = _get_elo_rating(datos_a)
    rating_elo_b = _get_elo_rating(datos_b)
    prob_a = predecir_probabilidad_cuatro_factores_elo(
        factores_a, factores_b, rating_elo_a, rating_elo_b
    )

    ml_result = predecir_ml(
        home_team=equipo_b,
        visitor_team=equipo_a,
        elo_home=rating_elo_b,
        elo_visitor=rating_elo_a,
        rest_home=3,
        rest_visitor=3,
    )

    if ml_result is not None:
        prob_a_ml = ml_result["prob_visitante"]
        prob_b_ml = ml_result["prob_local"]
        ml_info = {
            "prob_a_ml": prob_a_ml,
            "prob_b_ml": prob_b_ml,
            "modelo_tipo": ml_result.get("modelo_tipo", "ML"),
            "confianza": ml_result.get("confianza", 0),
        }
    else:
        ml_info = {
            "prob_a_ml": prob_a,
            "prob_b_ml": 1 - prob_a,
            "modelo_tipo": "baseline_6040",
            "confianza": max(prob_a, 1 - prob_a),
        }

    return {
        "datos_a": datos_a,
        "datos_b": datos_b,
        "equipo_a": equipo_a,
        "equipo_b": equipo_b,
        "df_nba": df_nba,
        "factores_a": factores_a,
        "factores_b": factores_b,
        "rating_elo_a": rating_elo_a,
        "rating_elo_b": rating_elo_b,
        "prob_a": prob_a,
        "prob_b": 1 - prob_a,
        "score_a": calcular_score_mejorado_cuatro_factores_elo(
            factores_a, rating_elo_a
        ),
        "score_b": calcular_score_mejorado_cuatro_factores_elo(
            factores_b, rating_elo_b
        ),
        "net_rating_a": calcular_net_rating(
            datos_a["Rating Ofensivo"], datos_a["Rating Defensivo"]
        ),
        "net_rating_b": calcular_net_rating(
            datos_b["Rating Ofensivo"], datos_b["Rating Defensivo"]
        ),
        "comparacion_df": preparar_comparacion(datos_a, datos_b, equipo_a, equipo_b),
        "ml_info": ml_info,
    }


# ──────────────────────────────────────────────
# Sidebar
# ──────────────────────────────────────────────


@st.cache_data(ttl=30)
def _get_estado_actualizacion(temporada):
    """Estado de datos (cache 30s para reducir consultas a BD en producción)."""
    try:
        updater = DataUpdater()
        return updater.obtener_estado_actualizacion(temporada)
    except Exception:
        return None


def _render_api_status(temporada):
    """Minimal API status indicator with popover for details and force-sync."""
    try:
        estado = _get_estado_actualizacion(temporada)
        if estado is None:
            return

        keys = ["equipos", "partidos", "ratings_elo", "factores_cuatro"]
        labels_map = {
            "equipos": "Equipos",
            "partidos": "Partidos",
            "ratings_elo": "Elo",
            "factores_cuatro": "4 Factores",
        }
        needs_update = sum(1 for k in keys if estado[k]["necesita_actualizar"])

        if needs_update == 0:
            dot_color = "var(--md-green)"
            status_label = "Sincronizado"
        elif needs_update <= 2:
            dot_color = "var(--md-orange)"
            status_label = f"{needs_update} pendientes"
        else:
            dot_color = "var(--md-red)"
            status_label = f"{needs_update} pendientes"

        detail_lines = []
        for k in keys:
            mark = "✓" if not estado[k]["necesita_actualizar"] else "⟳"
            detail_lines.append(f"{mark} {labels_map[k]}")
        tooltip = "&#10;".join(detail_lines)

        st.sidebar.markdown("---")

        col_dot, col_pop = st.sidebar.columns([4, 1])
        with col_dot:
            st.markdown(
                f'<div class="api-status" title="{tooltip}">'
                f'<span class="status-dot" style="background:{dot_color};"></span>'
                f'<span class="status-text">{status_label}</span>'
                f"</div>",
                unsafe_allow_html=True,
            )
        with col_pop:
            with st.popover("⚙"):
                st.markdown("**Estado de datos**")
                for k in keys:
                    icon = "✅" if not estado[k]["necesita_actualizar"] else "🔄"
                    st.caption(f"{icon} {labels_map[k]}: {estado[k]['razon']}")

                st.markdown("---")
                if st.button("Sincronizar", key="sync_pop", width="stretch"):
                    with st.spinner("Sincronizando..."):
                        updater = DataUpdater()
                        updater.actualizar_solo_necesario(temporada, forzar=False)
                        obtener_datos_nba.clear()
                        validar_temporada_disponible.clear()
                        _get_estado_actualizacion.clear()
                        st.rerun()

                if st.button("Forzar todo", key="force_pop", width="stretch"):
                    with st.spinner("Forzando actualización completa..."):
                        updater = DataUpdater()
                        updater.actualizar_solo_necesario(temporada, forzar=True)
                        obtener_datos_nba.clear()
                        validar_temporada_disponible.clear()
                        _get_estado_actualizacion.clear()
                        st.rerun()
    except Exception:
        pass


def render_sidebar():
    """Render the sidebar: logo, season, navigation. Returns (season, view)."""
    try:
        st.sidebar.image("assets/LOGOSIDE.png", width="stretch")
    except Exception:
        pass

    temporada_actual = obtener_temporada_actual()
    temporada_inicial = temporada_actual
    if not validar_temporada_disponible(temporada_actual):
        año_inicio = int(temporada_actual.split("-")[0])
        temporada_inicial = f"{año_inicio - 1}-{str(año_inicio)[-2:]}"

    temporadas = generar_lista_temporadas(temporada_inicial, NUM_TEMPORADAS_RECIENTES)
    try:
        idx_default = temporadas.index(temporada_inicial)
    except ValueError:
        idx_default = 0

    temporada = st.sidebar.selectbox("Temporada", temporadas, index=idx_default)

    if "ultima_temporada" not in st.session_state:
        st.session_state.ultima_temporada = temporada
    elif st.session_state.ultima_temporada != temporada:
        st.session_state.ultima_temporada = temporada
        if "partido_seleccionado" in st.session_state:
            del st.session_state.partido_seleccionado

    st.sidebar.markdown("---")

    with st.sidebar.expander("⚡ Caché de Datos", expanded=False):
        cache_ttl = st.slider(
            "Tiempo de caché (minutos)",
            min_value=1,
            max_value=60,
            value=st.session_state.get("cache_ttl_minutes", 5),
            help="Los datos se mantendrán en caché durante este tiempo. Mayor duración = más rápido.",
        )
        st.session_state.cache_ttl_minutes = cache_ttl

        if st.button("🔄 Recargar datos", use_container_width=True):
            invalidate_all_caches()
            st.rerun()

        last_load = st.session_state.get("cache_main_timestamp", None)
        if last_load:
            import time

            elapsed = int(time.time() - last_load)
            st.caption(f"Última carga: hace {elapsed}s")

    st.sidebar.markdown("---")

    vista = st.sidebar.radio(
        "Navegación",
        options=["comparacion", "partidos", "rankings", "historial"],
        format_func=lambda x: {
            "comparacion": "Comparación de Equipos",
            "partidos": "Partidos del Día",
            "rankings": "Rankings Elo",
            "historial": "Historial de Predicciones",
        }[x],
        label_visibility="collapsed",
    )

    return temporada, vista


# ──────────────────────────────────────────────
# View — Game Detail (box score + comparison + prediction)
# ──────────────────────────────────────────────

_TRICODE_TO_NAME = {t["abbreviation"]: t["full_name"] for t in nba_teams.get_teams()}

_AUTO_SYNC_INTERVAL_SEC = 20
_AUTO_SYNC_LOCK = threading.Lock()


def _listar_partidos_hoy():
    """Retorna lista de juegos del scoreboard de hoy (puede ser vacía)."""
    return get_scoreboard().get("scoreboard", {}).get("games", [])


def _sync_historial_predicciones_hoy(temporada):
    """
    Sincroniza historial automáticamente:
    - guarda predicción para cada partido del día (GAME_ID) aunque no abras el detalle
    - cuando termina (Final), guarda resultado real y acierto
    """
    from utils.database import get_db_manager

    with _AUTO_SYNC_LOCK:
        try:
            juegos = _listar_partidos_hoy()
        except Exception:
            return

        if not juegos:
            return

        df_nba_raw = obtener_datos_nba(temporada=temporada, usar_persistencia=True)
        if df_nba_raw.empty:
            return

        df_nba = procesar_datos_nba(df_nba_raw)
        df_nba = agregar_ratings_elo(df_nba, temporada=temporada)
        equipos_set = set(df_nba["Equipo"].tolist())

        db = get_db_manager()
        hoy_str = datetime.now().strftime("%Y-%m-%d")

        for juego in juegos:
            try:
                game_id = str(juego.get("gameId", "") or "")
                if not game_id:
                    continue

                home = juego.get("homeTeam", {}) or {}
                away = juego.get("awayTeam", {}) or {}

                home_name = (
                    f"{home.get('teamCity', '')} {home.get('teamName', '')}".strip()
                )
                away_name = (
                    f"{away.get('teamCity', '')} {away.get('teamName', '')}".strip()
                )

                if not home_name and home.get("teamTricode"):
                    home_name = _TRICODE_TO_NAME.get(
                        home.get("teamTricode"), home.get("teamTricode")
                    )
                if not away_name and away.get("teamTricode"):
                    away_name = _TRICODE_TO_NAME.get(
                        away.get("teamTricode"), away.get("teamTricode")
                    )

                if home_name not in equipos_set or away_name not in equipos_set:
                    continue

                datos_away = df_nba[df_nba["Equipo"] == away_name].iloc[0]
                datos_home = df_nba[df_nba["Equipo"] == home_name].iloc[0]
                ctx = _build_match_context(
                    datos_away, datos_home, away_name, home_name, df_nba
                )

                ml_info = ctx.get("ml_info", {})
                if ml_info.get("modelo_tipo") != "baseline_6040":
                    favorito = away_name if ml_info["prob_a_ml"] > 0.5 else home_name
                    prob_favorito = float(
                        max(ml_info["prob_a_ml"], ml_info["prob_b_ml"])
                    )
                else:
                    favorito = away_name if ctx["prob_a"] > 0.5 else home_name
                    prob_favorito = float(max(ctx["prob_a"], ctx["prob_b"]))

                payload = {
                    "GAME_ID": game_id,
                    "temporada": temporada,
                    "GAME_DATE": hoy_str,
                    "HOME_TEAM": home_name,
                    "VISITOR_TEAM": away_name,
                    "predicho_ganador": favorito,
                    "prob_predicha": prob_favorito,
                }

                if juego.get("gameStatus") == 3:
                    hs = home.get("score")
                    vs = away.get("score")
                    if hs is not None and vs is not None:
                        payload["HOME_SCORE"] = int(hs)
                        payload["VISITOR_SCORE"] = int(vs)
                        ganador_real = home_name if int(hs) > int(vs) else away_name
                        payload["ganador_real"] = ganador_real
                        payload["acerto"] = 1 if ganador_real == favorito else 0

                db.upsert_prediccion_partido(payload)
            except Exception:
                continue


@st.cache_resource
def _start_auto_sync_worker():
    """
    Worker en background (una vez por proceso) que sincroniza el historial cada N segundos.
    - Partidos de hoy: predicciones y resultados en vivo
    - Pendientes: predicciones de días anteriores sin resultado (scoreboard por fecha)
    - Datos derivados: equipos, partidos, Elo y 4 factores vía DataUpdater (BD + ficheros)
    Todo corre automáticamente aunque nadie visite la app.
    """
    stop_flag = {"stop": False}
    iter_count = [0]

    def _loop():
        from utils.data_updater import DataUpdater

        updater = DataUpdater()
        first_run = True

        while not stop_flag["stop"]:
            try:
                temporada_actual = obtener_temporada_actual()
                _sync_historial_predicciones_hoy(temporada_actual)
                iter_count[0] += 1

                # Primera vez: sincroniza todo lo necesario (incluye Elo y 4 factores)
                if first_run:
                    try:
                        updater.actualizar_solo_necesario(temporada_actual, forzar=True)
                    except Exception:
                        pass
                    first_run = False
                # Cada ~4 minutos: refresca datos derivados si hace falta (según TTL interno)
                elif iter_count[0] % 12 == 0:
                    try:
                        updater.actualizar_solo_necesario(
                            temporada_actual, forzar=False
                        )
                    except Exception:
                        pass

                # Cada ~2 minutos: completa predicciones antiguas sin resultado real
                if iter_count[0] % 6 == 0:
                    _sync_historial_pendiente(temporada_actual)
            except Exception:
                pass
            time.sleep(_AUTO_SYNC_INTERVAL_SEC)

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    return stop_flag


def _resolve_team_names():
    """Resolve full team names for the selected game from session state."""
    equipos = st.session_state.get("equipos_partido")
    if equipos and equipos[0] and equipos[1]:
        return equipos
    label = st.session_state.get("nombres_partido", "")
    parts = label.split(" vs ")
    if len(parts) == 2:
        return (
            _TRICODE_TO_NAME.get(parts[0].strip(), parts[0].strip()),
            _TRICODE_TO_NAME.get(parts[1].strip(), parts[1].strip()),
        )
    return None, None


def _render_boxscore_tab(game_id):
    """Box score content for the Estadísticas tab."""
    with st.spinner("Cargando estadísticas en vivo..."):
        try:
            stats = get_cdn_player_stats_df(game_id)

            if stats.empty:
                st.error("Estadísticas no disponibles aún para este partido.")
                return

            columnas = [
                "PLAYER_NAME",
                "TEAM_ABBREVIATION",
                "MIN",
                "PTS",
                "REB",
                "AST",
                "STL",
                "BLK",
                "FG_PCT",
            ]
            stats_f = stats[columnas].copy()
            equipos = stats_f["TEAM_ABBREVIATION"].unique()

            col_config = {
                "PLAYER_NAME": st.column_config.TextColumn("Jugador"),
                "TEAM_ABBREVIATION": None,
                "MIN": st.column_config.TextColumn("MIN"),
                "PTS": st.column_config.NumberColumn("PTS", format="%d"),
                "REB": st.column_config.NumberColumn("REB", format="%d"),
                "AST": st.column_config.NumberColumn("AST", format="%d"),
                "STL": st.column_config.NumberColumn("STL", format="%d"),
                "BLK": st.column_config.NumberColumn("BLK", format="%d"),
                "FG_PCT": st.column_config.NumberColumn("FG%", format="%.1f%%"),
            }

            t1, t2 = st.tabs([equipos[0], equipos[1]])
            with t1:
                df_t1 = stats_f[stats_f["TEAM_ABBREVIATION"] == equipos[0]]
                st.dataframe(
                    df_t1.sort_values("PTS", ascending=False),
                    column_config=col_config,
                    width="stretch",
                    hide_index=True,
                )
            with t2:
                df_t2 = stats_f[stats_f["TEAM_ABBREVIATION"] == equipos[1]]
                st.dataframe(
                    df_t2.sort_values("PTS", ascending=False),
                    column_config=col_config,
                    width="stretch",
                    hide_index=True,
                )
        except Exception:
            st.error("Estadísticas no disponibles aún para este partido.")


def _obtener_partido_hoy_por_id(game_id):
    """Devuelve el diccionario del partido de hoy para game_id, o None si no está o no es final."""
    try:
        juegos = get_scoreboard().get("scoreboard", {}).get("games", [])
        for j in juegos:
            if str(j.get("gameId")) == str(game_id):
                return j
    except Exception:
        pass
    return None


def _render_game_detail(temporada):
    """Full game detail: box score + comparison + prediction in tabs."""
    game_id = st.session_state.partido_seleccionado

    if st.button("← Volver a Partidos", width="stretch", key="btn_volver_partido"):
        del st.session_state.partido_seleccionado
        st.session_state._volver_pressed = True
        return

    titulo = st.session_state.nombres_partido
    equipo_a_name, equipo_b_name = _resolve_team_names()

    st.markdown(
        f"## {mi('sports_basketball')} {titulo}",
        unsafe_allow_html=True,
    )

    cache_key = f"partido_data_{game_id}_{temporada}"
    ctx = st.session_state.get(cache_key)

    if ctx is None:
        placeholder = st.empty()
        with placeholder.container():
            render_loading_basketball("Cargando datos del partido...")

        df_nba_raw = obtener_datos_nba(temporada=temporada, usar_persistencia=True)
        if df_nba_raw.empty:
            placeholder.empty()
            st.warning("Datos de temporada no disponibles.")
            return

        df_nba = procesar_datos_nba(df_nba_raw)
        df_nba = agregar_ratings_elo(df_nba, temporada=temporada)
        equipos_df = df_nba["Equipo"].tolist()

        if equipo_a_name not in equipos_df or equipo_b_name not in equipos_df:
            placeholder.empty()
            st.warning(
                f"Equipos no encontrados en datos de temporada: "
                f"{equipo_a_name}, {equipo_b_name}"
            )
            return

        datos_a = df_nba[df_nba["Equipo"] == equipo_a_name].iloc[0]
        datos_b = df_nba[df_nba["Equipo"] == equipo_b_name].iloc[0]
        ctx = _build_match_context(
            datos_a, datos_b, equipo_a_name, equipo_b_name, df_nba
        )

        st.session_state[cache_key] = ctx
        placeholder.empty()

    if not equipo_a_name or not equipo_b_name:
        st.info("No se pudieron identificar los equipos para la comparación.")
        return

    tab_stats, tab_comp, tab_pred = st.tabs(
        [
            "Estadísticas",
            "Comparación",
            "Predicción",
        ]
    )

    with tab_stats:
        _render_boxscore_tab(game_id)

    with tab_comp:
        _render_tab_overview(ctx)
        _render_tab_analysis(ctx)

    with tab_pred:
        juego = _obtener_partido_hoy_por_id(game_id)
        if juego is not None and juego.get("gameStatus") == 3:
            home = juego.get("homeTeam", {})
            away = juego.get("awayTeam", {})
            home_score = home.get("score")
            visitor_score = away.get("score")
            if home_score is not None and visitor_score is not None:
                ganador_real = (
                    equipo_b_name if home_score > visitor_score else equipo_a_name
                )
            favorito = equipo_a_name if ctx["prob_a"] > 0.5 else equipo_b_name
            ml_info = ctx.get("ml_info", {})
            if ml_info.get("modelo_tipo") != "baseline_6040":
                favorito = (
                    equipo_a_name if ml_info["prob_a_ml"] > 0.5 else equipo_b_name
                )
            acerto = ganador_real == favorito
            marcador = f"{visitor_score} – {home_score} (visitante – local)"
            if acerto:
                st.success(
                    f"**Predicción acertada.** Se predijo victoria de {favorito}. "
                    f"Resultado: {marcador}."
                )
            else:
                st.warning(
                    f"**Predicción fallida.** Se predijo victoria de {favorito}, "
                    f"ganó {ganador_real}. Resultado: {marcador}."
                )

        # Guardar/actualizar historial de predicciones en BD (solo partidos reales)
        try:
            from utils.database import get_db_manager

            db = get_db_manager()

            ml_info = ctx.get("ml_info", {})
            if ml_info.get("modelo_tipo") != "baseline_6040":
                favorito = (
                    equipo_a_name if ml_info["prob_a_ml"] > 0.5 else equipo_b_name
                )
                prob_favorito = float(max(ml_info["prob_a_ml"], ml_info["prob_b_ml"]))
            else:
                favorito = equipo_a_name if ctx["prob_a"] > 0.5 else equipo_b_name
                prob_favorito = float(max(ctx["prob_a"], ctx["prob_b"]))

            payload = {
                "GAME_ID": str(game_id),
                "temporada": temporada,
                "GAME_DATE": datetime.now().strftime("%Y-%m-%d"),
                "HOME_TEAM": equipo_b_name,
                "VISITOR_TEAM": equipo_a_name,
                "predicho_ganador": favorito,
                "prob_predicha": prob_favorito,
            }

            juego_final = _obtener_partido_hoy_por_id(game_id)
            if juego_final is not None and juego_final.get("gameStatus") == 3:
                home = juego_final.get("homeTeam", {})
                away = juego_final.get("awayTeam", {})
                hs = home.get("score")
                vs = away.get("score")
                if hs is not None and vs is not None:
                    payload["HOME_SCORE"] = int(hs)
                    payload["VISITOR_SCORE"] = int(vs)
                    ganador_real = equipo_b_name if int(hs) > int(vs) else equipo_a_name
                    payload["ganador_real"] = ganador_real
                    payload["acerto"] = 1 if ganador_real == favorito else 0

            db.upsert_prediccion_partido(payload)
        except Exception as e:
            st.error(
                f"No se pudo guardar el historial de predicción: {type(e).__name__}: {e}"
            )

        _render_tab_prediction(ctx)


# ──────────────────────────────────────────────
# View — Today's Games (main area)
# ──────────────────────────────────────────────

_DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
_MESES = [
    "Enero",
    "Febrero",
    "Marzo",
    "Abril",
    "Mayo",
    "Junio",
    "Julio",
    "Agosto",
    "Septiembre",
    "Octubre",
    "Noviembre",
    "Diciembre",
]


def _render_todays_games_page(temporada):
    """Render today's NBA games as enriched cards in the main area."""
    if "partido_seleccionado" in st.session_state:
        _render_game_detail(temporada)
        return

    if st_autorefresh:
        st_autorefresh(interval=30000, limit=None, key="partidos_refresh")

    hoy = datetime.now()
    fecha_fmt = (
        f"{_DIAS[hoy.weekday()]}, {hoy.day} de {_MESES[hoy.month - 1]} {hoy.year}"
    )

    st.markdown(
        f"## {mi('sports_basketball')} Partidos de Hoy",
        unsafe_allow_html=True,
    )
    st.caption(fecha_fmt)

    placeholder = st.empty()
    try:
        with placeholder.container():
            render_loading_skeleton("Cargando partidos del día...")
        with st.spinner("Cargando partidos del día..."):
            juegos = get_scoreboard().get("scoreboard", {}).get("games", [])
        placeholder.empty()

        if not juegos:
            st.info("No hay partidos programados para hoy.")
            return

        num_cols = min(3, len(juegos))
        for row_start in range(0, len(juegos), num_cols):
            cols = st.columns(num_cols)
            batch = juegos[row_start : row_start + num_cols]
            for j, juego in enumerate(batch):
                game_id = juego.get("gameId")
                home = juego.get("homeTeam", {})
                away = juego.get("awayTeam", {})
                vis = away.get("teamTricode", "???")
                loc = home.get("teamTricode", "???")
                vis_score = away.get("score", 0)
                loc_score = home.get("score", 0)
                game_status = juego.get("gameStatus", 1)
                status_text = juego.get("gameStatusText", "")

                if game_status == 2:
                    badge_cls = "game-badge--live"
                    score_html = (
                        f'<div class="game-score">'
                        f'{vis_score}<span class="score-sep">:</span>{loc_score}'
                        f"</div>"
                    )
                elif game_status == 3:
                    badge_cls = "game-badge--final"
                    score_html = (
                        f'<div class="game-score">'
                        f'{vis_score}<span class="score-sep">:</span>{loc_score}'
                        f"</div>"
                    )
                else:
                    badge_cls = "game-badge--pre"
                    score_html = (
                        '<div class="game-score">'
                        '—<span class="score-sep">:</span>—'
                        "</div>"
                    )

                home_full = (
                    f"{home.get('teamCity', '')} {home.get('teamName', '')}".strip()
                )
                away_full = (
                    f"{away.get('teamCity', '')} {away.get('teamName', '')}".strip()
                )

                with cols[j]:
                    st.markdown(
                        f'<div class="game-card">'
                        f'<span class="game-badge {badge_cls}">{status_text}</span>'
                        f'<div class="game-teams" style="margin-top:0.6rem;">'
                        f'{vis}<span class="game-at">@</span>{loc}'
                        f"</div>"
                        f"{score_html}"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        "Ver partido",
                        key=f"btn_{game_id}",
                        width="stretch",
                    ):
                        st.session_state.partido_seleccionado = game_id
                        st.session_state.nombres_partido = f"{vis} vs {loc}"
                        st.session_state.equipos_partido = (away_full, home_full)
                        st.rerun()

    except Exception as e:
        placeholder.empty()
        st.error(f"Error al cargar partidos: {e}")


# ──────────────────────────────────────────────
# View — Tab: Overview
# ──────────────────────────────────────────────


def _render_tab_overview(ctx):
    """Bento grid summary + comparison table."""
    render_bento_grid(
        ctx["datos_a"],
        ctx["datos_b"],
        ctx["equipo_a"],
        ctx["equipo_b"],
        ctx["net_rating_a"],
        ctx["net_rating_b"],
        ctx["prob_a"],
        ctx["prob_b"],
    )
    render_comparison_table(ctx["comparacion_df"], ctx["equipo_a"], ctx["equipo_b"])


# ──────────────────────────────────────────────
# View — Tab: Analysis
# ──────────────────────────────────────────────


def _render_analysis_efficiency(ctx):
    """Sub-section: Efficiency & Pace charts."""
    eq_a, eq_b = ctx["equipo_a"], ctx["equipo_b"]
    comp = ctx["comparacion_df"]

    st.markdown(f"### {mi('bolt')} Eficiencia y Ritmo", unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(crear_grafico_ratings(comp, eq_a, eq_b), width="stretch")
    with col2:
        st.plotly_chart(crear_grafico_pace(comp, eq_a, eq_b), width="stretch")

    with st.expander("ℹ️ ¿Qué significan estas métricas?"):
        st.markdown("""
        - **Rating Ofensivo**: Puntos anotados por cada 100 posesiones (mayor es mejor)
        - **Rating Defensivo**: Puntos permitidos por cada 100 posesiones (menor es mejor)
        - **Ritmo (Pace)**: Velocidad de juego medida en posesiones por 48 minutos
        """)


def _render_analysis_playmaking(ctx):
    """Sub-section: Playmaking charts (AST/TO, 3P%)."""
    eq_a, eq_b = ctx["equipo_a"], ctx["equipo_b"]
    comp = ctx["comparacion_df"]

    st.markdown(
        f"### {mi('sports_basketball')} Creación de Juego", unsafe_allow_html=True
    )
    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(crear_grafico_ast_to(comp, eq_a, eq_b), width="stretch")
    with col2:
        st.plotly_chart(crear_grafico_3p(comp, eq_a, eq_b), width="stretch")

    with st.expander("ℹ️ ¿Qué significan estas métricas?"):
        st.markdown("""
        - **AST/TO**: Ratio asistencias / pérdidas. Valores altos indican mejor manejo de balón
        - **3P%**: Porcentaje de tiro de 3 puntos. Crítico en el baloncesto moderno
        """)


def _render_analysis_four_factors(ctx):
    """Sub-section: 4 Factors + Elo deep-dive."""
    eq_a, eq_b = ctx["equipo_a"], ctx["equipo_b"]
    df_nba = ctx["df_nba"]

    st.markdown(f"### {mi('functions')} Los 4 Factores + Elo", unsafe_allow_html=True)
    st.markdown("""
    Los **4 Factores** son las métricas que más correlacionan con ganar partidos (Oliver, 2004):
    **PETC** (40%) · **TP** (25%) · **PRO** (20%) · **TTL** (15%) — combinados con el **sistema Elo**.
    """)

    factores_df = calcular_cuatro_factores_comparacion(
        ctx["datos_a"], ctx["datos_b"], eq_a, eq_b, df_nba
    )

    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(
            crear_grafico_cuatro_factores(factores_df, eq_a, eq_b),
            width="stretch",
        )
    with col2:
        st.plotly_chart(
            crear_grafico_radar_cuatro_factores(factores_df, eq_a, eq_b),
            width="stretch",
        )

    if "Rating Elo" in df_nba.columns:
        st.markdown(
            f"### {mi('compare_arrows')} Comparación Rating Elo",
            unsafe_allow_html=True,
        )
        st.plotly_chart(
            crear_comparacion_elo(ctx["rating_elo_a"], ctx["rating_elo_b"], eq_a, eq_b),
            width="stretch",
        )

        st.markdown(
            f"### {mi('trending_up')} Scores Mejorados (4 Factores + Elo)",
            unsafe_allow_html=True,
        )
        col1, col2 = st.columns(2)
        with col1:
            st.metric(
                f"{eq_a} — Score Mejorado",
                f"{ctx['score_a']:.2f}",
                f"Elo: {ctx['rating_elo_a']:.0f}",
            )
        with col2:
            st.metric(
                f"{eq_b} — Score Mejorado",
                f"{ctx['score_b']:.2f}",
                f"Elo: {ctx['rating_elo_b']:.0f}",
            )

    st.markdown(f"### {mi('list_alt')} Valores Detallados", unsafe_allow_html=True)
    st.dataframe(
        factores_df.style.format({eq_a: "{:.3f}", eq_b: "{:.3f}"}),
        width="stretch",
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


def _render_tab_analysis(ctx):
    """Analysis tab with horizontal sub-navigation for progressive disclosure."""
    seccion = st.radio(
        "Sección de análisis",
        ["Eficiencia", "Creación de Juego", "4 Factores + Elo"],
        horizontal=True,
        label_visibility="collapsed",
    )

    if seccion == "Eficiencia":
        _render_analysis_efficiency(ctx)
    elif seccion == "Creación de Juego":
        _render_analysis_playmaking(ctx)
    else:
        _render_analysis_four_factors(ctx)


# ──────────────────────────────────────────────
# View — Tab: Prediction
# ──────────────────────────────────────────────


def _render_tab_prediction(ctx):
    """Predicción completa: pre-partido, en vivo, evolución y métricas."""
    eq_a, eq_b = ctx["equipo_a"], ctx["equipo_b"]
    ml_info = ctx.get("ml_info", {})
    modelo_tipo = ml_info.get("modelo_tipo", "baseline_6040")

    token = st.session_state.get("auth_token", "")
    user = st.session_state.get("auth_user", "unknown")

    if modelo_tipo != "baseline_6040":
        prob_a_pct = round(ml_info["prob_a_ml"] * 100, 1)
        prob_b_pct = round(ml_info["prob_b_ml"] * 100, 1)
    else:
        prob_a_pct = round(ctx["prob_a"] * 100, 1)
        prob_b_pct = round(ctx["prob_b"] * 100, 1)

    score_a, score_b = ctx["score_a"], ctx["score_b"]
    elo_a, elo_b = ctx["rating_elo_a"], ctx["rating_elo_b"]

    modelo_label = {
        "histgrad": "HistGradientBoosting (ML)",
        "logistica": "Regresión Logística (ML)",
        "xgboost": "XGBoost (ML)",
        "lightgbm": "LightGBM (ML)",
        "baseline_6040": "4 Factores + Elo (60/40)",
    }.get(modelo_tipo, modelo_tipo)

    # ──────────────────────────────────────────────
    # SECCIÓN 1: Predicción Pre-Partido
    # ──────────────────────────────────────────────
    st.markdown(f"## {mi('psychology')} Predicción — {modelo_label}", unsafe_allow_html=True)
    if modelo_tipo != "baseline_6040":
        st.caption("7,128 partidos · 104 features · 67% accuracy")

    favorito = eq_a if prob_a_pct > prob_b_pct else eq_b
    favorito_prob = max(prob_a_pct, prob_b_pct)

    if abs(prob_a_pct - prob_b_pct) < 5:
        st.warning(
            f"**Partido cerrado.** La diferencia es menor al 5%. Cualquier equipo puede ganar."
        )
    else:
        st.success(
            f"**{favorito}** es favorito con un **{favorito_prob}%** de probabilidad de victoria."
        )

    col_a, col_vs, col_b = st.columns([2, 1, 2])

    with col_a:
        cls_a = (
            "prediction-card favorite" if prob_a_pct > prob_b_pct else "prediction-card"
        )
        st.markdown(f"<div class='{cls_a}'>", unsafe_allow_html=True)
        st.metric(eq_a, f"{prob_a_pct}%", f"Score: {score_a:.2f}")
        st.markdown(
            f"<div class='elo-badge'>Elo: {elo_a:.0f}</div></div>",
            unsafe_allow_html=True,
        )

    with col_vs:
        st.markdown(
            "<div style='display:flex;align-items:center;justify-content:center;height:100%;'>"
            "<span class='hero-vs' style='font-size:1rem;padding:0.5rem 1.5rem;'>VS</span>"
            "</div>",
            unsafe_allow_html=True,
        )

    with col_b:
        cls_b = (
            "prediction-card favorite" if prob_b_pct > prob_a_pct else "prediction-card"
        )
        st.markdown(f"<div class='{cls_b}'>", unsafe_allow_html=True)
        st.metric(eq_b, f"{prob_b_pct}%", f"Score: {score_b:.2f}")
        st.markdown(
            f"<div class='elo-badge'>Elo: {elo_b:.0f}</div></div>",
            unsafe_allow_html=True,
        )

    if modelo_tipo != "baseline_6040":
        st.caption(f"Fuente: Modelo ML calibrado ({modelo_tipo})")
    else:
        st.caption(
            "Fuente: Modelo baseline 60% 4 Factores + 40% Elo (sin modelo ML entrenado)"
        )

    # ──────────────────────────────────────────────
    # Factores Clave
    # ──────────────────────────────────────────────
    st.markdown("### 📊 Factores Clave")

    elo_diff = elo_a - elo_b
    rest_diff = 0
    factors = []

    if abs(elo_diff) > 50:
        fav_elo = eq_a if elo_diff > 0 else eq_b
        factors.append(("Ventaja de Elo", fav_elo, f"+{abs(elo_diff):.0f} puntos"))
    else:
        factors.append(("Elo parejo", "—", f"Diferencia: {elo_diff:.0f}"))

    rest_home = ml_info.get("rest_home", 3)
    rest_visitor = ml_info.get("rest_visitor", 3)
    if rest_home != rest_visitor:
        fav_rest = eq_b if rest_home > rest_visitor else eq_a
        factors.append(
            ("Descanso", fav_rest, f"+{abs(rest_home - rest_visitor)} día(s)")
        )

    if modelo_tipo != "baseline_6040":
        factors.append(("Modelo ML", modelo_tipo, "104 features analizadas"))
    else:
        factors.append(("Modelo", "Baseline 60/40", "4 Factores + Elo"))

    factors.append(("Localía", eq_b, "+3-5% típico"))

    col_factors = st.columns(min(len(factors), 5))
    for i, (label, value, detail) in enumerate(factors):
        with col_factors[i]:
            st.markdown(
                f"""
                <div style="background: rgba(255,255,255,0.05); padding: 0.75rem; border-radius: 0.5rem;
                            border: 1px solid rgba(255,255,255,0.1); text-align: center;">
                    <div style="font-size: 0.75rem; color: #888; margin-bottom: 0.25rem;">{label}</div>
                    <div style="font-size: 0.9rem; font-weight: 600; color: #fff;">{value}</div>
                    <div style="font-size: 0.7rem; color: #666;">{detail}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # ──────────────────────────────────────────────
    # SECCIÓN 2: Predicción en Vivo
    # ──────────────────────────────────────────────
    st.markdown("---")
    st.markdown("### 📺 Predicción en Vivo")

    # Buscar partido en vivo entre los dos equipos seleccionados.
    # Primero intenta con partido_seleccionado (vista Partidos del Día);
    # si no existe, busca en el scoreboard de hoy por nombre de equipo.
    _live_game_id = st.session_state.get("partido_seleccionado")
    _live_data = None

    if not _live_game_id:
        try:
            _juegos = get_scoreboard().get("scoreboard", {}).get("games", [])
            for _j in _juegos:
                if _j.get("gameStatus") != 2:  # solo partidos en curso
                    continue
                _h = _j.get("homeTeam", {})
                _a = _j.get("awayTeam", {})
                _home_full = f"{_h.get('teamCity', '')} {_h.get('teamName', '')}".strip()
                _away_full = f"{_a.get('teamCity', '')} {_a.get('teamName', '')}".strip()
                if {eq_a, eq_b} == {_home_full, _away_full}:
                    _live_game_id = _j.get("gameId")
                    break
        except Exception:
            pass

    if _live_game_id:
        try:
            _live_data = get_live_team_stats(str(_live_game_id))
        except Exception:
            pass

    # Si el partido no está en curso _live_data es None (CDN devuelve 403 en pre-game)
    _live_active = _live_data is not None and _live_data.get("period", 0) > 0

    live_result = None
    live_prob_a = prob_a_pct / 100
    live_prob_b = prob_b_pct / 100
    quarter_sel = 1
    home_live_score = 0
    visitor_live_score = 0

    if not _live_active:
        st.info("El partido aún no está en curso. La sección se activará automáticamente cuando empiece.")
    else:
        st.caption("Datos cargados automáticamente del partido en curso. Puedes ajustarlos manualmente.")

        _q_default    = max(0, min(3, _live_data["period"] - 1))
        _home_default  = int(_live_data["home"]["score"])
        _visit_default = int(_live_data["visitor"]["score"])
        _fg_h_default  = round(float(_live_data["home"]["fg_pct"]),    2)
        _fg_v_default  = round(float(_live_data["visitor"]["fg_pct"]), 2)

        col_inputs = st.columns([1, 1, 1, 1, 1])
        with col_inputs[0]:
            quarter_sel = st.selectbox(
                "Quarter",
                [1, 2, 3, 4],
                index=_q_default,
                help="Selecciona el quarter actual del partido",
            )
        with col_inputs[1]:
            home_live_score = st.number_input(
                f"{eq_b}",
                min_value=0,
                value=_home_default,
                key="live_home",
                help=f"Puntos actuales de {eq_b} (local)",
            )
        with col_inputs[2]:
            visitor_live_score = st.number_input(
                f"{eq_a}",
                min_value=0,
                value=_visit_default,
                key="live_away",
                help=f"Puntos actuales de {eq_a} (visitante)",
            )
        with col_inputs[3]:
            live_fg_home = st.number_input(
                "FG% Local",
                min_value=0.0,
                max_value=1.0,
                value=_fg_h_default,
                step=0.01,
                key="live_fg_h",
                help=f"Porcentaje de tiros de campo de {eq_b}",
            )
        with col_inputs[4]:
            live_fg_visitor = st.number_input(
                "FG% Visit.",
                min_value=0.0,
                max_value=1.0,
                value=_fg_v_default,
                step=0.01,
                key="live_fg_v",
                help=f"Porcentaje de tiros de campo de {eq_a}",
            )

    if _live_active and quarter_sel <= 3 and (home_live_score > 0 or visitor_live_score > 0):
        token = st.session_state.get("auth_token", "")
        rate = check_rate_limit(token)
        if not rate["allowed"]:
            st.error(
                f"⚠️ Límite de predicciones alcanzado. Reinicia en {rate.get('reset_in_minutes', 60)} minutos."
            )
        else:
            elo_diff_ctx = elo_a - elo_b
            live_result = predecir_en_vivo(
                quarter=quarter_sel,
                home_score=home_live_score,
                visitor_score=visitor_live_score,
                home_fg_pct=live_fg_home,
                visitor_fg_pct=live_fg_visitor,
                elo_diff=-elo_diff_ctx,
            )
            if live_result:
                live_prob_b = live_result["prob_local"]
                live_prob_a = live_result["prob_visitante"]
                log_prediction(
                    token,
                    {
                        "type": "live",
                        "game": f"{eq_a} @ {eq_b}",
                        "quarter": quarter_sel,
                        "score": f"{visitor_live_score}-{home_live_score}",
                        "pred_local": live_prob_b,
                        "pred_visitor": live_prob_a,
                    },
                )

    # ──────────────────────────────────────────────
    # SECCIÓN 3: Evolución de la Predicción
    # ──────────────────────────────────────────────
    st.markdown("---")
    st.markdown("### 📈 Evolución")

    evolution_data = [
        {
            "momento": "Pre-Partido",
            "prob_a": prob_a_pct / 100,
            "prob_b": prob_b_pct / 100,
        },
    ]

    if live_result:
        quarter_labels = {1: "Q1", 2: "Halftime", 3: "Q3"}
        evolution_data.append(
            {
                "momento": f"{quarter_labels.get(quarter_sel, f'Q{quarter_sel}')} ({visitor_live_score}-{home_live_score})",
                "prob_a": live_prob_a,
                "prob_b": live_prob_b,
            }
        )

    evolution_df = pd.DataFrame(evolution_data)

    for _, row in evolution_df.iterrows():
        bar_a = "█" * int(row["prob_a"] * 30)
        bar_b = "█" * int(row["prob_b"] * 30)
        delta_a = ""
        delta_b = ""
        if len(evolution_df) > 1 and row["momento"] != "Pre-Partido":
            prev = evolution_df.iloc[0]
            da = row["prob_a"] - prev["prob_a"]
            db = row["prob_b"] - prev["prob_b"]
            delta_a = f" {'↑' if da > 0 else '↓'}{abs(da) * 100:.0f}pp"
            delta_b = f" {'↑' if db > 0 else '↓'}{abs(db) * 100:.0f}pp"

        st.markdown(
            f"**{row['momento']}**\n"
            f"- {eq_a.split()[-1]}: `{bar_a}` **{row['prob_a']:.0%}** {delta_a}\n"
            f"- {eq_b.split()[-1]}: `{bar_b}` **{row['prob_b']:.0%}** {delta_b}"
        )

    if live_result:
        stats = get_live_model_stats()
        q_key = f"Q{quarter_sel}"
        if q_key in stats:
            st.caption(
                f"Modelo en vivo Q{quarter_sel}: accuracy {stats[q_key]['accuracy']:.1%}"
            )

        if abs(live_prob_a - live_prob_b) < 0.1:
            st.warning("⚡ **Partido muy parejo.** Cualquiera puede ganar.")
        elif live_prob_a > 0.75:
            st.success(f"🔥 **{eq_a}** domina con **{live_prob_a:.0%}**")
        elif live_prob_b > 0.75:
            st.success(f"🔥 **{eq_b}** domina con **{live_prob_b:.0%}**")
        else:
            fav = eq_a if live_prob_a > live_prob_b else eq_b
            st.info(
                f"**{fav}** tiene ligera ventaja ({max(live_prob_a, live_prob_b):.0%})"
            )

    # ──────────────────────────────────────────────
    # SECCIÓN 4: Métricas del Modelo
    # ──────────────────────────────────────────────
    st.markdown("---")

    with st.expander("ℹ️ Sobre el Modelo de Predicción"):
        if modelo_tipo != "baseline_6040":
            live_stats = get_live_model_stats()
            st.markdown(f"""
            ### 🧠 Metodología ML

            **Entrenamiento:**
            - **7,128 partidos** de 6 temporadas (2020-21 a 2025-26)
            - **104 features** calculadas con información disponible ANTES del tip-off
            - Validación temporal estricta: entrenado en 2020-24, validado en 2024-25, test en 2025-26

            **Features utilizadas:**
            - **Elo**: Diferencia de rating pre-partido
            - **4 Factores rolling**: PETC, TP, PRO, TTL con ventanas de 3, 5 y 10 partidos
            - **Stats básicas**: PTS, FGM, FGA, FG3%, FTM, FTA, REB, AST, TOV, STL, BLK
            - **Ratings**: Offensive Rating, True Shooting %
            - **Contexto calendario**: Días de descanso, back-to-back, 3-en-4, 4-en-5
            - **Travel fatigue**: Cruces de zona horaria, road trips consecutivos
            - **Momentum**: Rendimiento reciente vs expectation, racha actual

            **Modelo actual:** {modelo_label}
            """)

            col_m1, col_m2 = st.columns(2)
            with col_m1:
                st.markdown("#### 📊 Métricas de Evaluación")
                st.markdown(f"""
                | Métrica | Validación (2024-25) | Test (2025-26) |
                |---|---|---|
                | **Accuracy** | 67.0% | 65.8% |
                | **LogLoss** | 0.609 | 0.617 |
                | **Brier Score** | 0.211 | 0.214 |
                """)

            with col_m2:
                st.markdown("#### 📺 Predicción en Vivo")
                st.markdown(f"""
                | Quarter | Accuracy | Cuándo usar |
                |---|---|---|
                | **Q1** | {live_stats.get("Q1", {}).get("accuracy", 0):.1%} | Después del 1er cuarto |
                | **Halftime** | {live_stats.get("Q2", {}).get("accuracy", 0):.1%} | Al descanso |
                | **Q3** | {live_stats.get("Q3", {}).get("accuracy", 0):.1%} | Antes del 4to cuarto |
                """)

            st.markdown("#### 🏆 Comparación con Referencias")
            st.markdown(f"""
            | Modelo | Accuracy | Notas |
            |---|---|---|
            | Random (coin flip) | 50.0% | Línea base |
            | Solo Elo | ~60% | Con ventaja de localía |
            | Baseline 60/40 | ~60% | 4 Factores + Elo |
            | **Nuestro modelo** | **65.8-67.0%** | 104 features |
            | FiveThirtyEight | 66-68% | Referencia industry |
            | Mercado apuestas | 65-68% | Closing line value |
            """)

            st.markdown(f"""
            #### 📋 Detalles del Partido

            **{eq_a} (Visitante):**
            - Score Mejorado: **{score_a:.2f}**
            - Rating Elo: **{elo_a:.0f}**
            - Probabilidad ML: **{prob_a_pct}%**

            **{eq_b} (Local):**
            - Score Mejorado: **{score_b:.2f}**
            - Rating Elo: **{elo_b:.0f}**
            - Probabilidad ML: **{prob_b_pct}%**

            #### ⚠️ Limitaciones
            - Este modelo no considera lesiones de último momento
            - No incluye decisiones de coaching (rest management, rotaciones)
            - Los resultados reales pueden variar significativamente
            - Úsalo como referencia analítica, no como predicción garantizada
            """)
        else:
            st.markdown(f"""
            ### Metodología (Baseline 60/40)

            Este modelo combina los **4 Factores** (60%) con el **sistema Elo** (40%) para predecir resultados.

            **Los 4 Factores evalúan:**
            - **PETC** (40%): Porcentaje Efectivo de Tiro de Campo
            - **TP** (25%): Tasa de Pérdidas
            - **PRO** (20%): Porcentaje de Rebote Ofensivo
            - **TTL** (15%): Tasa de Tiros Libres

            **Nota:** No hay un modelo ML entrenado aún. Ejecuta el pipeline de entrenamiento para mejorar las predicciones.

            **{eq_a}:** Score {score_a:.2f}, Elo {elo_a:.0f}, Probabilidad {prob_a_pct}%
            **{eq_b}:** Score {score_b:.2f}, Elo {elo_b:.0f}, Probabilidad {prob_b_pct}%
            """)


# ──────────────────────────────────────────────
# View — Rankings (standalone page)
# ──────────────────────────────────────────────


def _render_rankings_page(temporada):
    """Standalone Elo Rankings page with Top 3 podium."""
    placeholder = st.empty()
    with placeholder.container():
        render_loading_skeleton("Cargando rankings Elo...")
    with st.spinner("Cargando rankings Elo..."):
        df_nba_raw = obtener_datos_nba(temporada=temporada, usar_persistencia=True)
    placeholder.empty()
    if df_nba_raw.empty:
        st.error("No se pudieron cargar los datos.")
        st.stop()

    df_nba = procesar_datos_nba(df_nba_raw)
    df_nba = agregar_ratings_elo(df_nba, temporada=temporada)

    st.markdown(
        f"## {mi('leaderboard')} Rankings Elo — {temporada}",
        unsafe_allow_html=True,
    )

    if "Rating Elo" not in df_nba.columns:
        st.info("Los ratings Elo no están disponibles para esta temporada.")
        return

    rankings = (
        df_nba[["Equipo", "Rating Elo", "Victorias", "Derrotas"]]
        .sort_values("Rating Elo", ascending=False)
        .copy()
    )
    rankings.insert(0, "Rank", range(1, len(rankings) + 1))

    top3 = rankings.head(3)
    medals = ["🥇", "🥈", "🥉"]
    first_cls = ["podium-card--first", "", ""]
    podium_order = [1, 0, 2]

    cols = st.columns([1, 1.15, 1])
    for col_idx, rank_idx in enumerate(podium_order):
        if rank_idx < len(top3):
            row = top3.iloc[rank_idx]
            with cols[col_idx]:
                st.markdown(
                    f'<div class="podium-card {first_cls[rank_idx]}">'
                    f'<div class="podium-rank">{medals[rank_idx]}</div>'
                    f'<div class="podium-team">{row["Equipo"]}</div>'
                    f'<div class="podium-elo">{row["Rating Elo"]:.0f}</div>'
                    f'<div class="podium-record">'
                    f"{int(row['Victorias'])}W — {int(row['Derrotas'])}L</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

    st.markdown("")
    st.dataframe(rankings, width="stretch", hide_index=True)


def _sync_historial_pendiente(temporada):
    """
    Actualiza en BD las predicciones sin resultado real usando el scoreboard por fecha.
    Esto cubre partidos de días anteriores aunque la app no estuviera abierta entonces.
    """
    from utils.database import get_db_manager

    db = get_db_manager()
    df = db.cargar_predicciones_partidos(temporada)

    if df.empty or "GAME_ID" not in df.columns:
        return

    df["GAME_DATE"] = pd.to_datetime(df["GAME_DATE"], errors="coerce")

    pendientes = df[
        df["ganador_real"].isna() & df["GAME_DATE"].notna() & df["GAME_ID"].notna()
    ]
    if pendientes.empty:
        return

    juegos_por_fecha = {}
    for fecha, group in pendientes.groupby(pendientes["GAME_DATE"].dt.date):
        fecha_str = fecha.strftime("%Y-%m-%d")
        try:
            # get_scoreboard solo sirve para hoy; para fechas pasadas
            # retorna lista vacía — los resultados ya están en la BD.
            data = get_scoreboard(fecha_str)
            juegos_por_fecha[fecha] = (
                data.get("scoreboard", {}).get("games", [])
            )
        except Exception:
            continue

    for idx, row in pendientes.iterrows():
        game_id = str(row["GAME_ID"])
        fecha = row["GAME_DATE"].date()
        juegos = juegos_por_fecha.get(fecha, [])
        if not juegos:
            continue

        for juego in juegos:
            if str(juego.get("gameId")) != game_id:
                continue
            if juego.get("gameStatus") != 3:
                break

            home = juego.get("homeTeam", {}) or {}
            away = juego.get("awayTeam", {}) or {}
            hs = home.get("score")
            vs = away.get("score")
            if hs is None or vs is None:
                break

            home_name = row.get("HOME_TEAM")
            away_name = row.get("VISITOR_TEAM")
            ganador_real = home_name if int(hs) > int(vs) else away_name
            acerto = 1 if ganador_real == row.get("predicho_ganador") else 0

            payload = {
                "GAME_ID": game_id,
                "temporada": temporada,
                "GAME_DATE": row["GAME_DATE"].strftime("%Y-%m-%d"),
                "HOME_TEAM": home_name,
                "VISITOR_TEAM": away_name,
                "HOME_SCORE": int(hs),
                "VISITOR_SCORE": int(vs),
                "ganador_real": ganador_real,
                "acerto": acerto,
                "predicho_ganador": row.get("predicho_ganador"),
                "prob_predicha": row.get("prob_predicha"),
            }

            try:
                db.upsert_prediccion_partido(payload)
            except Exception:
                pass

            break


def _render_historial_page(temporada):
    """Historial de predicciones (partidos reales) y % de acierto en el tiempo."""
    from utils.database import get_db_manager

    # Antes de mostrar, intentar completar resultados faltantes (ganador_real/acerto)
    _sync_historial_pendiente(temporada)

    placeholder = st.empty()
    with placeholder.container():
        render_loading_skeleton("Cargando historial de predicciones...")
    with st.spinner("Cargando historial de predicciones..."):
        db = get_db_manager()
        df = db.cargar_predicciones_partidos(temporada)
    placeholder.empty()

    st.markdown(
        f"## {mi('history')} Historial de Predicciones — {temporada}",
        unsafe_allow_html=True,
    )

    try:
        from pathlib import Path

        modelo_path = Path("data/model_produccion.joblib")
        meta_path = Path("data/model_produccion_metadata.json")
        if modelo_path.exists() and meta_path.exists():
            import json

            with open(meta_path, "r") as f:
                meta = json.load(f)
            st.success(
                f"**Modelo ML activo:** {meta.get('tipo_modelo', 'N/A')} "
                f"(entrenado {meta.get('fecha_entrenamiento', 'N/A')})"
            )
            if "metricas" in meta:
                cols_m = st.columns(4)
                metricas_map = {
                    "val_accuracy": ("Val Accuracy", "{:.1%}"),
                    "val_logloss": ("Val LogLoss", "{:.4f}"),
                    "val_brier": ("Val Brier Score", "{:.4f}"),
                    "test_accuracy": ("Test Accuracy", "{:.1%}"),
                }
                for i, (key, (label, fmt)) in enumerate(metricas_map.items()):
                    if key in meta["metricas"]:
                        with cols_m[i]:
                            st.metric(label, fmt.format(meta["metricas"][key]))
    except Exception:
        pass

    if df.empty:
        st.info(
            "Aún no hay predicciones guardadas. Abre un partido del día para generar registros."
        )
        return

    # Normalizar fechas
    df["GAME_DATE"] = pd.to_datetime(df["GAME_DATE"], errors="coerce")
    df["fecha_prediccion"] = pd.to_datetime(df["fecha_prediccion"], errors="coerce")

    rango = st.radio(
        "Rango temporal",
        ["7 días", "30 días", "Temporada completa"],
        horizontal=True,
        label_visibility="collapsed",
    )
    if rango != "Temporada completa":
        days = 7 if rango == "7 días" else 30
        cutoff = pd.Timestamp.now() - pd.Timedelta(days=days)
        df_view = df[df["fecha_prediccion"] >= cutoff].copy()
    else:
        df_view = df.copy()

    df_eval = df_view[df_view["acerto"].notna()].copy()
    total_eval = len(df_eval)
    acc = float(df_eval["acerto"].mean()) if total_eval > 0 else 0.0

    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("Acierto", f"{acc * 100:.1f}%")
    with c2:
        st.metric("Predicciones evaluadas", f"{total_eval}")
    with c3:
        st.metric("Predicciones totales", f"{len(df_view)}")

    st.markdown("### Evolución temporal")
    if total_eval > 0 and df_eval["GAME_DATE"].notna().any():
        daily = (
            df_eval.dropna(subset=["GAME_DATE"])
            .groupby(df_eval["GAME_DATE"].dt.date)["acerto"]
            .mean()
            .rename("acierto")
            .to_frame()
        )
        st.line_chart(daily)
    else:
        st.caption(
            "Aún no hay suficientes partidos finalizados para graficar la evolución."
        )

    st.markdown("### Detalle (resultado vs predicción)")
    df_show = df_view.copy()
    df_show["Prob."] = (df_show["prob_predicha"].fillna(0) * 100).round(1)
    df_show["Marcador"] = df_show.apply(
        lambda r: (
            f"{r['VISITOR_SCORE']}–{r['HOME_SCORE']}"
            if pd.notna(r.get("HOME_SCORE")) and pd.notna(r.get("VISITOR_SCORE"))
            else ""
        ),
        axis=1,
    )
    df_show["Estado"] = df_show["acerto"].map({1: "✅", 0: "❌"}).fillna("—")

    cols = [
        "GAME_DATE",
        "VISITOR_TEAM",
        "HOME_TEAM",
        "predicho_ganador",
        "Prob.",
        "ganador_real",
        "Estado",
        "Marcador",
        "fecha_prediccion",
    ]
    cols = [c for c in cols if c in df_show.columns]
    st.dataframe(
        df_show[cols].sort_values("fecha_prediccion", ascending=False),
        width="stretch",
        hide_index=True,
    )


# ──────────────────────────────────────────────
# Main View — Data loading + tab orchestration
# ──────────────────────────────────────────────


def _render_main(temporada):
    """Load data, show team selectors with record, and render tabs."""
    placeholder = st.empty()
    with placeholder.container():
        render_loading_skeleton("Cargando datos de equipos...")
    with st.spinner("Cargando datos de equipos..."):
        df_nba_raw = obtener_datos_nba(temporada=temporada, usar_persistencia=True)
    placeholder.empty()
    if df_nba_raw.empty:
        st.error("No se pudieron cargar los datos.")
        st.stop()

    df_nba = procesar_datos_nba(df_nba_raw)
    df_nba = agregar_ratings_elo(df_nba, temporada=temporada)

    equipos = sorted(df_nba["Equipo"].unique().tolist())

    st.sidebar.markdown("---")
    st.sidebar.markdown(
        f"#### {mi('compare_arrows')} Comparar Equipos",
        unsafe_allow_html=True,
    )
    equipo_a = st.sidebar.selectbox(
        "Equipo A",
        equipos,
        index=equipos.index(DEFAULT_TEAM_A) if DEFAULT_TEAM_A in equipos else 0,
        key="team_a_select",
    )
    equipo_b = st.sidebar.selectbox(
        "Equipo B",
        equipos,
        index=equipos.index(DEFAULT_TEAM_B) if DEFAULT_TEAM_B in equipos else 1,
        key="team_b_select",
    )

    rec_a = df_nba[df_nba["Equipo"] == equipo_a].iloc[0]
    rec_b = df_nba[df_nba["Equipo"] == equipo_b].iloc[0]
    st.sidebar.caption(
        f"{equipo_a.split()[-1]}: {int(rec_a['Victorias'])}W–{int(rec_a['Derrotas'])}L  ·  "
        f"{equipo_b.split()[-1]}: {int(rec_b['Victorias'])}W–{int(rec_b['Derrotas'])}L"
    )

    st.markdown(
        f"""
    <div class="hero-header">
        <div class="hero-teams">
            <span class="hero-team">{equipo_a}</span>
            <span class="hero-vs">VS</span>
            <span class="hero-team">{equipo_b}</span>
        </div>
        <div class="hero-subtitle">NBA Analytics · {temporada}</div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    datos_a = df_nba[df_nba["Equipo"] == equipo_a].iloc[0]
    datos_b = df_nba[df_nba["Equipo"] == equipo_b].iloc[0]
    ctx = _build_match_context(datos_a, datos_b, equipo_a, equipo_b, df_nba)

    tab_overview, tab_analysis, tab_prediction = st.tabs(
        [
            "Resumen",
            "Análisis",
            "Predicción",
        ]
    )

    with tab_overview:
        _render_tab_overview(ctx)

    with tab_analysis:
        _render_tab_analysis(ctx)

    with tab_prediction:
        _render_tab_prediction(ctx)


def _render_login_page():
    """Página de login."""
    st.markdown(
        """
        <div style="text-align: center; padding: 3rem 1rem;">
            <h1 style="font-size: 3rem; margin-bottom: 0.5rem;">🏀</h1>
            <h2 style="margin-bottom: 0.25rem;">NBA Analytics</h2>
            <p style="color: #888; margin-bottom: 2rem;">Sistema de Predicción con Machine Learning</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        with st.form("login_form", clear_on_submit=False):
            username = st.text_input("Usuario", placeholder="Ingresa tu usuario")
            password = st.text_input(
                "Contraseña", type="password", placeholder="Ingresa tu contraseña"
            )
            submitted = st.form_submit_button(
                "Iniciar Sesión", use_container_width=True
            )

            if submitted:
                if not username or not password:
                    st.error("Por favor ingresa usuario y contraseña.")
                else:
                    result = authenticate(username, password)
                    if result and "token" in result:
                        st.session_state["auth_token"] = result["token"]
                        st.session_state["auth_user"] = result["username"]
                        st.session_state["auth_role"] = result["role"]
                        st.rerun()
                    elif result and "error" in result:
                        st.error(result["error"])
                    else:
                        st.error("Usuario no encontrado.")

        st.caption("¿No tienes acceso? Contacta al administrador del sistema.")


def _require_auth():
    """
    Verifica autenticación. Retorna True si está autenticado, False si debe mostrar login.
    """
    init_auth()

    token = st.session_state.get("auth_token")
    if not token:
        return False

    session = validate_session(token)
    if not session:
        st.session_state.pop("auth_token", None)
        st.session_state.pop("auth_user", None)
        st.session_state.pop("auth_role", None)
        st.session_state.pop("_auth_last_check", None)
        return False

    st.session_state["auth_user"] = session["username"]
    st.session_state["auth_role"] = session["role"]
    return True


def _render_auth_header():
    """Muestra info del usuario autenticado en el sidebar."""
    user = st.session_state.get("auth_user", "unknown")
    role = st.session_state.get("auth_role", "user")

    st.sidebar.markdown("---")
    st.sidebar.markdown(
        f"""
        <div style="background: rgba(255,255,255,0.05); padding: 0.75rem; border-radius: 0.5rem;
                    border: 1px solid rgba(255,255,255,0.1);">
            <div style="font-size: 0.8rem; color: #888;">Conectado como</div>
            <div style="font-size: 1rem; font-weight: 600;">{user}</div>
            <div style="font-size: 0.7rem; color: #666;">Rol: {role}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.sidebar.button("Cerrar Sesión", use_container_width=True):
        token = st.session_state.get("auth_token")
        if token:
            invalidate_session(token)
        st.session_state.pop("auth_token", None)
        st.session_state.pop("auth_user", None)
        st.session_state.pop("auth_role", None)
        st.rerun()


# ──────────────────────────────────────────────
# Entry Point
# ──────────────────────────────────────────────


def main():
    """Application entry point with auth gate."""
    # Envolver el login en un contenedor vacíable para que Streamlit lo elimine
    # de inmediato al autenticarse, evitando el "ghost form" durante la carga lenta.
    _login_slot = st.empty()

    if not _require_auth():
        with _login_slot.container():
            _render_login_page()
        return

    # Limpia el slot del login antes de empezar a renderizar la app.
    # Esto envía el delta de borrado al frontend aunque obtener_datos_nba tarde.
    _login_slot.empty()

    _render_auth_header()

    import os

    db_url = os.getenv("DATABASE_URL", "")
    if db_url:
        st.sidebar.success(f"✅ PostgreSQL conectada")
    else:
        st.sidebar.warning("⚠️ Sin DATABASE_URL - usando SQLite")

    temporada, vista = render_sidebar()
    _start_auto_sync_worker()

    try:
        if vista == "comparacion":
            _render_main(temporada)
        elif vista == "partidos":
            _render_todays_games_page(temporada)
        elif vista == "rankings":
            _render_rankings_page(temporada)
        elif vista == "historial":
            _render_historial_page(temporada)
    except Exception as e:
        st.error(f"Error al cargar la vista: {type(e).__name__}: {e}")
        import traceback

        st.code(traceback.format_exc(), language="text")

    try:
        _render_api_status(temporada)
    except Exception:
        pass


if __name__ == "__main__":
    main()
