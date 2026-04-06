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


@st.cache_data(ttl=3600)
def _cargar_historial_temporada(temporada: str) -> pd.DataFrame:
    """Carga todos los partidos de una temporada desde la BD (cacheado 1h)."""
    try:
        from utils.database import get_db_manager
        db = get_db_manager()
        df = db.cargar_partidos(temporada)
        if df.empty:
            return pd.DataFrame()
        df["GAME_DATE"] = pd.to_datetime(df["GAME_DATE"], errors="coerce")
        for col in df.columns:
            if col not in ("GAME_ID", "GAME_DATE", "HOME_TEAM", "VISITOR_TEAM",
                           "HOME_ABBR", "VISITOR_ABBR", "RESULT"):
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
        return df.sort_values("GAME_DATE").reset_index(drop=True)
    except Exception:
        return pd.DataFrame()


_STAT_BASES = ["PTS", "FGM", "FGA", "FG3M", "FG3A", "FTM", "FTA",
               "OREB", "DREB", "REB", "AST", "TOV", "STL", "BLK", "PF"]


def _preparar_historial(equipo: str, df_partidos: pd.DataFrame, rol: str) -> pd.DataFrame:
    """
    Construye el historial de un equipo con stats normalizadas al prefijo que
    espera _construir_features_partido: HOME_* para rol='home', VISITOR_* para 'visitor'.
    Usa TODOS los partidos del equipo (local y visitante) para maximizar la muestra.
    """
    if df_partidos.empty:
        return pd.DataFrame()

    prefix = "HOME" if rol == "home" else "VISITOR"
    frames = []

    as_home = df_partidos[df_partidos.get("HOME_TEAM", pd.Series(dtype=str)) == equipo].copy() \
        if "HOME_TEAM" in df_partidos.columns else pd.DataFrame()
    as_visitor = df_partidos[df_partidos.get("VISITOR_TEAM", pd.Series(dtype=str)) == equipo].copy() \
        if "VISITOR_TEAM" in df_partidos.columns else pd.DataFrame()

    for src_df, src_prefix, won_mask_fn in [
        (as_home, "HOME", lambda d: d.get("HOME_SCORE", 0) > d.get("VISITOR_SCORE", 0)),
        (as_visitor, "VISITOR", lambda d: d.get("VISITOR_SCORE", 0) > d.get("HOME_SCORE", 0)),
    ]:
        if src_df.empty:
            continue
        row = pd.DataFrame({"GAME_DATE": src_df["GAME_DATE"].values})
        for s in _STAT_BASES:
            src_col = f"{src_prefix}_{s}"
            row[f"{prefix}_{s}"] = src_df[src_col].values if src_col in src_df.columns else 0

        home_score = pd.to_numeric(src_df.get("HOME_SCORE", 0), errors="coerce").fillna(0).values
        visitor_score = pd.to_numeric(src_df.get("VISITOR_SCORE", 0), errors="coerce").fillna(0).values
        if src_prefix == "HOME":
            won = home_score > visitor_score
            margin = home_score - visitor_score
        else:
            won = visitor_score > home_score
            margin = visitor_score - home_score

        row["RESULT"] = ["W" if w else "L" for w in won]
        row[f"{prefix}_MARGIN"] = margin

        # Derived 4-factor stats
        fgm = row.get(f"{prefix}_FGM", 0).values
        fga = row.get(f"{prefix}_FGA", pd.Series([1] * len(row))).values
        fg3m = row.get(f"{prefix}_FG3M", 0).values
        fta = row.get(f"{prefix}_FTA", 0).values
        oreb = row.get(f"{prefix}_OREB", 0).values
        dreb = row.get(f"{prefix}_DREB", 0).values
        tov = row.get(f"{prefix}_TOV", 0).values
        pts = row.get(f"{prefix}_PTS", 0).values
        fga_safe = pd.to_numeric(fga, errors="coerce")
        fga_safe = pd.array(fga_safe).fillna(1)
        import numpy as np
        fga_v = fga_safe if hasattr(fga_safe, '__len__') else [fga_safe]
        fga_v = pd.to_numeric(row.get(f"{prefix}_FGA", pd.Series([1]*len(row))), errors="coerce").fillna(1).values

        row[f"{prefix}_PETC"] = [
            100 * (m + 0.5 * t) / a if a > 0 else 0
            for m, t, a in zip(fgm, fg3m, fga_v)
        ]
        denom_tp = fga_v + 0.44 * pd.to_numeric(row.get(f"{prefix}_FTA", pd.Series([0]*len(row))), errors="coerce").fillna(0).values + tov
        row[f"{prefix}_TP"] = [t / d if d > 0 else 0 for t, d in zip(tov, denom_tp)]
        total_reb = oreb + dreb
        row[f"{prefix}_PRO"] = [o / r if r > 0 else 0 for o, r in zip(oreb, total_reb)]
        row[f"{prefix}_TTL"] = [f / a if a > 0 else 0 for f, a in zip(
            pd.to_numeric(row.get(f"{prefix}_FTA", pd.Series([0]*len(row))), errors="coerce").fillna(0).values,
            fga_v,
        )]
        oreb_pct = [o / (o + d) if (o + d) > 0 else 0.25 for o, d in zip(oreb, dreb)]
        poss = [
            a + 0.4 * f - 1.07 * op * (a - m) + t
            for a, f, op, m, t in zip(fga_v, fta, oreb_pct, fgm, tov)
        ]
        row[f"{prefix}_OFF_RATING"] = [
            (p / max(pos, 1)) * 100 for p, pos in zip(pts, poss)
        ]
        row[f"{prefix}_TS"] = [
            100 * p / (2 * (a + 0.44 * f)) if (a + 0.44 * f) > 0 else 0
            for p, a, f in zip(pts, fga_v, fta)
        ]

        frames.append(row)

    if not frames:
        return pd.DataFrame()

    result = pd.concat(frames, ignore_index=True)
    result["GAME_DATE"] = pd.to_datetime(result["GAME_DATE"], errors="coerce")
    return result.sort_values("GAME_DATE").reset_index(drop=True)


def _build_match_context(datos_a, datos_b, equipo_a, equipo_b, df_nba, temporada: str = None):
    """Compute all derived matchup data once and bundle into dict."""
    factores_a = calcular_cuatro_factores_equipo(datos_a, df_nba)
    factores_b = calcular_cuatro_factores_equipo(datos_b, df_nba)
    rating_elo_a = _get_elo_rating(datos_a)
    rating_elo_b = _get_elo_rating(datos_b)
    prob_a = predecir_probabilidad_cuatro_factores_elo(
        factores_a, factores_b, rating_elo_a, rating_elo_b
    )

    historial_home = pd.DataFrame()
    historial_visitor = pd.DataFrame()
    if temporada:
        df_hist = _cargar_historial_temporada(temporada)
        if not df_hist.empty:
            historial_home = _preparar_historial(equipo_b, df_hist, "home")
            historial_visitor = _preparar_historial(equipo_a, df_hist, "visitor")

    ml_result = predecir_ml(
        home_team=equipo_b,
        visitor_team=equipo_a,
        elo_home=rating_elo_b,
        elo_visitor=rating_elo_a,
        historial_home=historial_home,
        historial_visitor=historial_visitor,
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
                    datos_away, datos_home, away_name, home_name, df_nba,
                    temporada=temporada,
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
            datos_a, datos_b, equipo_a_name, equipo_b_name, df_nba,
            temporada=temporada,
        )

        st.session_state[cache_key] = ctx
        placeholder.empty()

    if not equipo_a_name or not equipo_b_name:
        st.info("No se pudieron identificar los equipos para la comparación.")
        return

    tab_pred, tab_stats = st.tabs(["🎯 Predicción", "📋 Estadísticas"])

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

    with tab_stats:
        _render_boxscore_tab(game_id)
        st.markdown("---")
        render_bento_grid(
            ctx["datos_a"], ctx["datos_b"],
            equipo_a_name, equipo_b_name,
            ctx["net_rating_a"], ctx["net_rating_b"],
            ctx["prob_a"], ctx["prob_b"],
        )
        with st.expander("📊 Tabla comparativa", expanded=False):
            render_comparison_table(ctx["comparacion_df"], equipo_a_name, equipo_b_name)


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


def _pred_mini_bar(prob_away: float, short_away: str, short_home: str) -> str:
    """Mini barra de probabilidad para las cards de partidos."""
    prob_home = 1 - prob_away
    pct_a = prob_away * 100
    pct_h = prob_home * 100
    col_a = "#2563eb" if pct_a >= pct_h else "#1e2a45"
    col_h = "#2563eb" if pct_h > pct_a else "#1e2a45"
    return (
        f'<div style="display:flex;border-radius:6px;overflow:hidden;height:26px;'
        f'margin:0.5rem 0 0.3rem;border:1px solid rgba(255,255,255,0.1);">'
        f'<div style="width:{pct_a:.0f}%;background:{col_a};display:flex;'
        f'align-items:center;padding:0 8px;font-size:0.75rem;font-weight:700;color:rgba(255,255,255,0.95);">'
        f'{short_away}&nbsp;{pct_a:.0f}%</div>'
        f'<div style="width:{pct_h:.0f}%;background:{col_h};display:flex;'
        f'align-items:center;justify-content:flex-end;padding:0 8px;font-size:0.75rem;'
        f'font-weight:700;color:rgba(255,255,255,0.95);">{pct_h:.0f}%&nbsp;{short_home}</div>'
        f'</div>'
    )


def _computar_pred_card(juego: dict, df_nba: pd.DataFrame, equipos_set: set) -> dict:
    """
    Calcula la predicción pre-partido para una tarjeta.
    Retorna dict con pred_prob_away, pred_favorito, pred_is_ml, pred_disponible.
    No cachea; el llamador decide si guardar en session_state.
    """
    home = juego.get("homeTeam", {})
    away = juego.get("awayTeam", {})
    home_full = f"{home.get('teamCity','')} {home.get('teamName','')}".strip()
    away_full = f"{away.get('teamCity','')} {away.get('teamName','')}".strip()
    if not home_full and home.get("teamTricode"):
        home_full = _TRICODE_TO_NAME.get(home["teamTricode"], home["teamTricode"])
    if not away_full and away.get("teamTricode"):
        away_full = _TRICODE_TO_NAME.get(away["teamTricode"], away["teamTricode"])

    result = {
        "pred_prob_away": 0.5,
        "pred_favorito": "",
        "pred_is_ml": False,
        "pred_disponible": False,
        "home_full": home_full,
        "away_full": away_full,
    }

    if df_nba.empty or home_full not in equipos_set or away_full not in equipos_set:
        return result

    try:
        d_away = df_nba[df_nba["Equipo"] == away_full].iloc[0]
        d_home = df_nba[df_nba["Equipo"] == home_full].iloc[0]
        elo_a = _get_elo_rating(d_away)
        elo_h = _get_elo_rating(d_home)
        ml = predecir_ml(home_team=home_full, visitor_team=away_full,
                         elo_home=elo_h, elo_visitor=elo_a)
        if ml is not None:
            prob_away = ml["prob_visitante"]
            is_ml = True
        else:
            prob_away = predecir_probabilidad_cuatro_factores_elo(
                calcular_cuatro_factores_equipo(d_away, df_nba),
                calcular_cuatro_factores_equipo(d_home, df_nba),
                elo_a, elo_h,
            )
            is_ml = False
        result.update({
            "pred_prob_away": prob_away,
            "pred_favorito": away_full if prob_away > 0.5 else home_full,
            "pred_is_ml": is_ml,
            "pred_disponible": True,
            "_elo_a": elo_a,
            "_elo_h": elo_h,
        })
    except Exception:
        pass
    return result


def _render_todays_games_page(temporada):
    """Render today's NBA games as enriched prediction cards."""
    if "partido_seleccionado" in st.session_state:
        _render_game_detail(temporada)
        return

    if st_autorefresh:
        st_autorefresh(interval=30000, limit=None, key="partidos_refresh")

    hoy = datetime.now()
    fecha_hoy = hoy.strftime("%Y-%m-%d")
    fecha_fmt = (
        f"{_DIAS[hoy.weekday()]}, {hoy.day} de {_MESES[hoy.month - 1]} {hoy.year}"
    )

    st.markdown(
        f"## {mi('sports_basketball')} Partidos de Hoy",
        unsafe_allow_html=True,
    )
    st.caption(fecha_fmt)

    # ── Paso 1: scoreboard (CDN, <1s) ─────────────────────────────────────────
    juegos = []
    placeholder = st.empty()
    try:
        with placeholder.container():
            render_loading_skeleton("Cargando partidos del día...")
        juegos = get_scoreboard().get("scoreboard", {}).get("games", [])
        placeholder.empty()
    except Exception as e:
        placeholder.empty()
        st.error(f"No se pudo cargar el scoreboard: {e}")
        return

    if not juegos:
        st.info("No hay partidos programados para hoy.")
        return

    any_live = any(j.get("gameStatus") == 2 for j in juegos)
    if any_live:
        st.markdown(
            '<span style="background:#c0392b;color:#fff;font-size:0.68rem;font-weight:700;'
            'padding:2px 9px;border-radius:10px;letter-spacing:0.04em;">● Partidos en curso</span>',
            unsafe_allow_html=True,
        )

    # ── Paso 2: datos de equipos desde session_state (sin bloquear los cards) ──
    _df_key = f"df_nba_{temporada}"
    _pred_key = f"pred_cache_{fecha_hoy}"
    df_nba: pd.DataFrame = st.session_state.get(_df_key, pd.DataFrame())
    equipos_set: set = set(df_nba["Equipo"].tolist()) if not df_nba.empty else set()
    pred_cache: dict = st.session_state.get(_pred_key, {})

    try:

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

                # ── Predicción pre-partido: leer caché o calcular una vez ────
                _elo_a = 1500
                _elo_h = 1500

                if game_status != 2 and game_id in pred_cache:
                    # Usar valores precalculados (no cambian hasta el día siguiente)
                    _pc = pred_cache[game_id]
                    home_full = _pc.get("home_full") or f"{home.get('teamCity','')} {home.get('teamName','')}".strip()
                    away_full = _pc.get("away_full") or f"{away.get('teamCity','')} {away.get('teamName','')}".strip()
                    pred_prob_away = _pc["pred_prob_away"]
                    pred_favorito = _pc["pred_favorito"]
                    pred_is_ml = _pc["pred_is_ml"]
                    pred_disponible = _pc["pred_disponible"]
                    _elo_a = _pc.get("_elo_a", 1500)
                    _elo_h = _pc.get("_elo_h", 1500)
                else:
                    home_full = f"{home.get('teamCity','')} {home.get('teamName','')}".strip()
                    away_full = f"{away.get('teamCity','')} {away.get('teamName','')}".strip()
                    if not home_full and home.get("teamTricode"):
                        home_full = _TRICODE_TO_NAME.get(home["teamTricode"], home["teamTricode"])
                    if not away_full and away.get("teamTricode"):
                        away_full = _TRICODE_TO_NAME.get(away["teamTricode"], away["teamTricode"])
                    # Calcular y guardar en caché si no es live
                    _p = _computar_pred_card(juego, df_nba, equipos_set)
                    pred_prob_away = _p["pred_prob_away"]
                    pred_favorito = _p["pred_favorito"]
                    pred_is_ml = _p["pred_is_ml"]
                    pred_disponible = _p["pred_disponible"]
                    _elo_a = _p.get("_elo_a", 1500)
                    _elo_h = _p.get("_elo_h", 1500)
                    if game_status != 2 and pred_disponible:
                        pred_cache[game_id] = _p
                        st.session_state[_pred_key] = pred_cache

                # ── Stats en vivo (solo si el partido está en curso) ──────────
                live_data = None
                if game_status == 2 and game_id:
                    try:
                        live_data = get_live_team_stats(str(game_id))
                    except Exception:
                        pass

                live_prob_away = pred_prob_away
                if live_data and live_data.get("period", 0) > 0:
                    try:
                        live_res = predecir_en_vivo(
                            quarter=live_data["period"],
                            home_score=int(live_data["home"]["score"]),
                            visitor_score=int(live_data["visitor"]["score"]),
                            home_fg_pct=float(live_data["home"]["fg_pct"]),
                            visitor_fg_pct=float(live_data["visitor"]["fg_pct"]),
                            elo_diff=-(_elo_a - _elo_h),
                        )
                        if live_res:
                            live_prob_away = live_res["prob_visitante"]
                    except Exception:
                        pass

                # ── Determinar si acertó (para partidos finalizados) ──────────
                acerto_badge = ""
                if game_status == 3 and pred_disponible:
                    try:
                        hs, vs = int(loc_score or 0), int(vis_score or 0)
                        ganador_real = home_full if hs > vs else away_full
                        acerto = ganador_real == pred_favorito
                        acerto_badge = (
                            '<span style="background:#166534;color:#86efac;font-size:0.65rem;'
                            'font-weight:700;padding:2px 7px;border-radius:10px;margin-left:6px;">✓ ACERTÓ</span>'
                            if acerto else
                            '<span style="background:#7f1d1d;color:#fca5a5;font-size:0.65rem;'
                            'font-weight:700;padding:2px 7px;border-radius:10px;margin-left:6px;">✗ FALLÓ</span>'
                        )
                    except Exception:
                        pass

                # ── Renderizar card ───────────────────────────────────────────
                with cols[j]:
                    if game_status == 2:
                        badge_html = (
                            '<span style="background:#c0392b;color:#fff;font-size:0.65rem;'
                            'font-weight:700;padding:2px 8px;border-radius:10px;'
                            'letter-spacing:0.04em;">● EN VIVO</span>'
                        )
                        period_label = {1:"Q1",2:"Q2",3:"Q3",4:"Q4"}.get(
                            live_data.get("period",1) if live_data else 1, "En curso"
                        )
                        score_display = (
                            f'<span style="font-size:1.35rem;font-weight:700;letter-spacing:0.02em;">'
                            f'{vis_score}<span style="color:#555;margin:0 4px;">:</span>{loc_score}'
                            f'</span> <span style="font-size:0.72rem;color:#888;">{period_label}</span>'
                        )
                    elif game_status == 3:
                        badge_html = (
                            f'<span style="background:#2a2a3a;color:#888;font-size:0.65rem;'
                            f'padding:2px 8px;border-radius:10px;">Final</span>{acerto_badge}'
                        )
                        score_display = (
                            f'<span style="font-size:1.35rem;font-weight:700;">'
                            f'{vis_score}<span style="color:#555;margin:0 4px;">:</span>{loc_score}'
                            f'</span>'
                        )
                    else:
                        badge_html = (
                            f'<span style="background:#1a3a1a;color:#4ade80;font-size:0.65rem;'
                            f'padding:2px 8px;border-radius:10px;">{status_text}</span>'
                        )
                        score_display = (
                            '<span style="font-size:1.2rem;color:#555;">vs</span>'
                        )

                    # Mini barra de predicción
                    bar_html = ""
                    badge_model = ""
                    if pred_disponible:
                        use_prob = live_prob_away if game_status == 2 else pred_prob_away
                        bar_html = _pred_mini_bar(use_prob, vis, loc)
                        badge_model = (
                            '<span style="font-size:0.6rem;color:#3b82f6;margin-left:4px;">ML</span>'
                            if pred_is_ml else
                            '<span style="font-size:0.6rem;color:#666;margin-left:4px;">4F+Elo</span>'
                        )
                        if game_status == 2 and live_data:
                            delta = (live_prob_away - pred_prob_away) * 100
                            delta_txt = (
                                f'<span style="font-size:0.65rem;color:#888;"> · '
                                f'Pre: {pred_prob_away*100:.0f}% '
                                f'{"↑" if delta > 0 else "↓"}{abs(delta):.0f}pp</span>'
                            )
                            badge_model += delta_txt

                    _pred_label = (
                        f'<div style="font-size:0.7rem;color:#888;margin-top:0.3rem;">'
                        f'Predicción{badge_model}</div>'
                    ) if pred_disponible else ""
                    st.markdown(
                        f'<div style="background:rgba(255,255,255,0.05);border:1px solid '
                        f'rgba(255,255,255,0.11);border-radius:14px;padding:1.1rem 1.2rem 0.95rem;">'
                        f'<div style="display:flex;justify-content:space-between;align-items:center;'
                        f'margin-bottom:0.65rem;">{badge_html}</div>'
                        f'<div style="display:flex;justify-content:space-between;align-items:center;'
                        f'margin:0.4rem 0 0.5rem;">'
                        f'<span style="font-weight:700;font-size:1.05rem;letter-spacing:0.01em;">{vis}</span>'
                        f'{score_display}'
                        f'<span style="font-weight:700;font-size:1.05rem;letter-spacing:0.01em;">{loc}</span>'
                        f'</div>'
                        f'{bar_html}'
                        f'{_pred_label}'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        "Ver detalle",
                        key=f"btn_{game_id}",
                        width="stretch",
                    ):
                        st.session_state.partido_seleccionado = game_id
                        st.session_state.nombres_partido = f"{vis} vs {loc}"
                        st.session_state.equipos_partido = (away_full, home_full)
                        st.rerun()

    except Exception as e:
        st.error(f"Error al renderizar partidos: {e}")

    # ── Carga de datos en background (aparece debajo de los cards) ─────────────
    # Si df_nba ya está en session_state este bloque no se ejecuta (instant).
    # Si es primera visita: los cards ya se mostraron arriba; este spinner es
    # la única demora visible y solo ocurre una vez por sesión.
    if _df_key not in st.session_state:
        with st.spinner("Calculando predicciones…"):
            try:
                _raw = obtener_datos_nba(temporada=temporada, usar_persistencia=True)
                if not _raw.empty:
                    _proc = procesar_datos_nba(_raw)
                    _proc = agregar_ratings_elo(_proc, temporada=temporada)
                    st.session_state[_df_key] = _proc
                    # Precalcular predicciones de todos los juegos no-live
                    _eq_set = set(_proc["Equipo"].tolist())
                    _preds: dict = {}
                    for _j in juegos:
                        if _j.get("gameStatus") != 2:
                            _p = _computar_pred_card(_j, _proc, _eq_set)
                            if _p["pred_disponible"]:
                                _preds[_j.get("gameId")] = _p
                    st.session_state[_pred_key] = _preds
                    st.rerun()  # solo ocurre UNA VEZ: re-dibuja con predicciones
            except Exception:
                pass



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


def _render_tab_analisis_visual(ctx):
    """Tab Análisis: explicación visual y animada de cómo funciona la predicción."""
    eq_a, eq_b = ctx["equipo_a"], ctx["equipo_b"]
    short_a, short_b = eq_a.split()[-1], eq_b.split()[-1]
    ml_info = ctx.get("ml_info", {})
    is_ml = ml_info.get("modelo_tipo", "baseline_6040") != "baseline_6040"
    elo_a, elo_b = ctx["rating_elo_a"], ctx["rating_elo_b"]
    score_a, score_b = ctx["score_a"], ctx["score_b"]
    prob_a = ml_info.get("prob_a_ml", ctx["prob_a"]) if is_ml else ctx["prob_a"]
    prob_b = 1 - prob_a
    df_nba = ctx["df_nba"]

    # ── CSS animations ─────────────────────────────────────────────────────────
    st.markdown("""
    <style>
    @keyframes fillBar { from { width: 0%; } to { width: var(--w); } }
    @keyframes fadeUp  { from { opacity:0; transform:translateY(8px); }
                         to   { opacity:1; transform:translateY(0); } }
    @keyframes pulse   { 0%,100% { opacity:1; } 50% { opacity:.55; } }
    .anim-bar { animation: fillBar .9s cubic-bezier(.4,0,.2,1) forwards; }
    .anim-card { animation: fadeUp .5s ease forwards; }
    .live-dot  { animation: pulse 1.4s infinite; }
    </style>
    """, unsafe_allow_html=True)

    # ── Bento resumen compacto ──────────────────────────────────────────────────
    st.markdown(
        f"<h3 style='margin-bottom:0.25rem;'>📋 {short_a} vs {short_b}</h3>",
        unsafe_allow_html=True,
    )
    c1, c2, c3, c4 = st.columns(4)
    with c1: st.metric("Elo " + short_a, f"{elo_a:.0f}")
    with c2: st.metric("Elo " + short_b, f"{elo_b:.0f}")
    with c3: st.metric("Score 4F " + short_a, f"{score_a:.2f}")
    with c4: st.metric("Score 4F " + short_b, f"{score_b:.2f}")

    # ── Tabla de comparación (colapsada) ───────────────────────────────────────
    with st.expander("📊 Tabla comparativa de estadísticas", expanded=False):
        render_comparison_table(ctx["comparacion_df"], eq_a, eq_b)

    st.markdown("---")

    # ── Explicación de cómo funciona la IA ────────────────────────────────────
    st.markdown(
        "<h3 style='margin-bottom:0.1rem;'>🤖 ¿Cómo funciona la IA?</h3>",
        unsafe_allow_html=True,
    )
    st.caption("Tres modelos trabajando en capas para generar la predicción")

    modelo_tipo = ml_info.get("modelo_tipo", "baseline_6040")
    modelo_label = {"histgrad":"HistGradientBoosting","logistica":"Regresión Logística",
                    "xgboost":"XGBoost","lightgbm":"LightGBM"}.get(modelo_tipo, modelo_tipo)

    # Capas del modelo — explicación con barras animadas
    elo_diff = abs(elo_a - elo_b)
    score_diff = abs(score_a - score_b)
    elo_pct   = min(max(elo_diff / 4, 15), 95)
    ff_pct    = min(max(score_diff * 50, 15), 95)
    ml_pct    = min(max(abs(prob_a - 0.5) * 160 + 20, 30), 95)

    capas = [
        {
            "icon": "🧮", "color": "#3b82f6",
            "title": "Sistema Elo",
            "subtitle": "Historial de resultados · Base 1500 · K=32 · Ventaja local +100",
            "detail": f"{short_a} <strong>{elo_a:.0f}</strong> pts &nbsp;·&nbsp; {short_b} <strong>{elo_b:.0f}</strong> pts &nbsp;·&nbsp; Dif: {elo_diff:.0f}",
            "pct": elo_pct,
            "accuracy": "~60%",
            "desc_accuracy": "solo con Elo",
        },
        {
            "icon": "📐", "color": "#8b5cf6",
            "title": "4 Factores de Dean Oliver",
            "subtitle": "PETC (40%) · TP (25%) · PRO (20%) · TTL (15%)",
            "detail": f"Score {short_a} <strong>{score_a:.2f}</strong> &nbsp;·&nbsp; Score {short_b} <strong>{score_b:.2f}</strong>",
            "pct": ff_pct,
            "accuracy": "~60%",
            "desc_accuracy": "combinado con Elo",
        },
        {
            "icon": "🤖", "color": "#10b981",
            "title": f"ML — {modelo_label}" if is_ml else "Baseline 4F + Elo (60/40)",
            "subtitle": "104 features · Rolling 3/5/10 partidos · Descanso · B2B · Momentum" if is_ml
                        else "Combina 60% 4 Factores + 40% Elo directamente",
            "detail": f"Entrenado en 7,128 partidos · Temporadas 2020-26 · Validación temporal" if is_ml
                      else f"Prob {short_a} <strong>{prob_a*100:.1f}%</strong> · Prob {short_b} <strong>{prob_b*100:.1f}%</strong>",
            "pct": ml_pct,
            "accuracy": "65–67%",
            "desc_accuracy": "test 2025-26",
        },
    ]

    for i, c in enumerate(capas):
        active = (i == 2 and is_ml) or (i == 1 and not is_ml)
        border = f"2px solid {c['color']}" if active else "1px solid rgba(255,255,255,0.08)"
        bg = f"rgba(255,255,255,0.06)" if active else "rgba(255,255,255,0.03)"
        st.markdown(
            f"""<div class="anim-card" style="animation-delay:{i*0.1}s;
                margin-bottom:0.6rem;padding:0.8rem 1rem;border-radius:10px;
                background:{bg};border:{border};">
              <div style="display:flex;align-items:flex-start;gap:0.75rem;">
                <div style="font-size:1.3rem;line-height:1;">{c['icon']}</div>
                <div style="flex:1;min-width:0;">
                  <div style="display:flex;justify-content:space-between;align-items:center;
                               margin-bottom:0.15rem;flex-wrap:wrap;gap:4px;">
                    <span style="font-weight:700;font-size:0.9rem;">{c['title']}</span>
                    <span style="font-size:0.68rem;color:{c['color']};font-weight:600;">
                      {c['accuracy']} acc · {c['desc_accuracy']}</span>
                  </div>
                  <div style="font-size:0.74rem;color:#888;margin-bottom:0.35rem;">{c['subtitle']}</div>
                  <div style="background:rgba(255,255,255,0.05);border-radius:3px;height:6px;
                               overflow:hidden;margin-bottom:0.3rem;">
                    <div class="anim-bar" style="--w:{c['pct']:.0f}%;height:100%;
                         background:{c['color']};border-radius:3px;opacity:0.85;"></div>
                  </div>
                  <div style="font-size:0.71rem;color:#666;">{c['detail']}</div>
                </div>
              </div>
            </div>""",
            unsafe_allow_html=True,
        )

    # Predicción combinada
    fav = short_a if prob_a > prob_b else short_b
    fav_pct = max(prob_a, prob_b) * 100
    modelo_activo = f"ML activo ({modelo_label})" if is_ml else "4 Factores + Elo"
    st.markdown(
        f"""<div class="anim-card" style="animation-delay:0.35s;
            margin:0.5rem 0 1rem;padding:1rem 1.2rem;border-radius:12px;
            background:linear-gradient(135deg,rgba(30,79,163,0.3),rgba(16,185,129,0.15));
            border:1px solid rgba(30,79,163,0.4);">
          <div style="font-size:0.72rem;color:#aaa;margin-bottom:0.3rem;">Resultado combinado</div>
          <div style="display:flex;align-items:baseline;gap:0.5rem;">
            <span style="font-size:1.25rem;font-weight:700;">{fav}</span>
            <span style="font-size:1.5rem;font-weight:800;color:#10b981;">{fav_pct:.1f}%</span>
          </div>
          <div style="font-size:0.7rem;color:#666;margin-top:0.15rem;">{modelo_activo}</div>
        </div>""",
        unsafe_allow_html=True,
    )

    # Live prediction accuracy stats
    live_stats_model = get_live_model_stats()
    if any(live_stats_model.get(f"Q{q}", {}).get("accuracy") for q in [1, 2, 3]):
        st.markdown(
            '<div style="font-size:0.75rem;color:#888;margin-bottom:0.4rem;">'
            '📺 Modelos en vivo (accuracy por quarter)</div>',
            unsafe_allow_html=True,
        )
        qcols = st.columns(3)
        for qi, q in enumerate([1, 2, 3]):
            acc = live_stats_model.get(f"Q{q}", {}).get("accuracy", 0)
            with qcols[qi]:
                st.markdown(
                    f'<div style="text-align:center;padding:0.5rem;border-radius:8px;'
                    f'background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.07);">'
                    f'<div style="font-size:0.68rem;color:#888;">Q{q}</div>'
                    f'<div style="font-size:1.1rem;font-weight:700;color:#10b981;">'
                    f'{acc:.0%}</div></div>',
                    unsafe_allow_html=True,
                )

    st.markdown("---")

    # ── 4 Factores + Elo: gráficos ─────────────────────────────────────────────
    st.markdown("### 📐 4 Factores — detalle")
    factores_df = calcular_cuatro_factores_comparacion(
        ctx["datos_a"], ctx["datos_b"], eq_a, eq_b, df_nba
    )
    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(crear_grafico_cuatro_factores(factores_df, eq_a, eq_b), width="stretch")
    with col2:
        st.plotly_chart(crear_grafico_radar_cuatro_factores(factores_df, eq_a, eq_b), width="stretch")

    st.markdown("### 📈 Comparación Elo")
    st.plotly_chart(crear_comparacion_elo(elo_a, elo_b, eq_a, eq_b), width="stretch")

    # ── Eficiencia y ritmo (secundario, colapsado) ─────────────────────────────
    with st.expander("Eficiencia y Ritmo de Juego", expanded=False):
        _render_analysis_efficiency(ctx)
        _render_analysis_playmaking(ctx)


# ──────────────────────────────────────────────
# View — Tab: Prediction
# ──────────────────────────────────────────────


def _prob_bar_html(label_a, prob_a, label_b, prob_b, height="56px"):
    """Barra de probabilidad horizontal bicolor para dos equipos."""
    col_a = "#2563eb" if prob_a >= prob_b else "#1e2a45"
    col_b = "#2563eb" if prob_b > prob_a else "#1e2a45"
    txt_a = "rgba(255,255,255,0.97)" if prob_a >= prob_b else "rgba(255,255,255,0.45)"
    txt_b = "rgba(255,255,255,0.97)" if prob_b > prob_a else "rgba(255,255,255,0.45)"
    short_a = label_a.split()[-1]
    short_b = label_b.split()[-1]
    return f"""
    <div style="border-radius:10px;overflow:hidden;height:{height};display:flex;
                border:1px solid rgba(255,255,255,0.14);margin:0.5rem 0 0.7rem 0;">
      <div style="width:{prob_a:.1f}%;background:{col_a};display:flex;align-items:center;
                  padding:0 18px;transition:width 0.4s;">
        <span style="color:{txt_a};font-weight:700;font-size:1.15rem;white-space:nowrap;">
          {short_a} &nbsp; {prob_a:.1f}%
        </span>
      </div>
      <div style="width:{prob_b:.1f}%;background:{col_b};display:flex;align-items:center;
                  justify-content:flex-end;padding:0 18px;transition:width 0.4s;">
        <span style="color:{txt_b};font-weight:700;font-size:1.15rem;white-space:nowrap;">
          {prob_b:.1f}% &nbsp; {short_b}
        </span>
      </div>
    </div>"""


def _render_tab_prediction(ctx):
    """Predicción completa: predicción principal, factores, en vivo y métricas."""
    eq_a, eq_b = ctx["equipo_a"], ctx["equipo_b"]
    ml_info = ctx.get("ml_info", {})
    modelo_tipo = ml_info.get("modelo_tipo", "baseline_6040")
    is_ml = modelo_tipo != "baseline_6040"

    token = st.session_state.get("auth_token", "")

    if is_ml:
        prob_a_pct = round(ml_info["prob_a_ml"] * 100, 1)
        prob_b_pct = round(ml_info["prob_b_ml"] * 100, 1)
    else:
        prob_a_pct = round(ctx["prob_a"] * 100, 1)
        prob_b_pct = round(ctx["prob_b"] * 100, 1)

    score_a, score_b = ctx["score_a"], ctx["score_b"]
    elo_a, elo_b = ctx["rating_elo_a"], ctx["rating_elo_b"]

    modelo_label = {
        "histgrad":   "HistGradientBoosting",
        "logistica":  "Regresión Logística",
        "xgboost":    "XGBoost",
        "lightgbm":   "LightGBM",
        "baseline_6040": "4 Factores + Elo (60/40)",
    }.get(modelo_tipo, modelo_tipo)

    diff = abs(prob_a_pct - prob_b_pct)
    if diff < 5:
        confianza_label, confianza_color = "Partido muy cerrado", "#e0a030"
    elif diff < 12:
        confianza_label, confianza_color = "Leve ventaja", "#a0c0e8"
    elif diff < 22:
        confianza_label, confianza_color = "Clara ventaja", "#60b080"
    else:
        confianza_label, confianza_color = "Alta ventaja", "#40d080"

    favorito = eq_a if prob_a_pct > prob_b_pct else eq_b

    # ──────────────────────────────────────────────
    # SECCIÓN 1: Hero — Predicción Principal
    # ──────────────────────────────────────────────
    badge_ml = (
        f'<span style="background:#1e4fa3;color:#fff;font-size:0.7rem;font-weight:600;'
        f'padding:2px 8px;border-radius:12px;margin-left:8px;">'
        f'ML · {modelo_label} · 67% acc</span>'
    ) if is_ml else (
        f'<span style="background:#333;color:#aaa;font-size:0.7rem;font-weight:600;'
        f'padding:2px 8px;border-radius:12px;margin-left:8px;">Baseline</span>'
    )

    st.markdown(
        f'<div style="display:flex;align-items:center;gap:0.5rem;margin-bottom:0.25rem;">'
        f'<span style="font-size:1.4rem;font-weight:700;">Predicción</span>'
        f'{badge_ml}</div>',
        unsafe_allow_html=True,
    )

    st.markdown(_prob_bar_html(eq_a, prob_a_pct, eq_b, prob_b_pct), unsafe_allow_html=True)

    col_left, col_right = st.columns(2)
    with col_left:
        st.markdown(
            f"<div style='font-size:0.85rem;color:#aaa;'>"
            f"{eq_a} (visitante) &nbsp;·&nbsp; Elo {elo_a:.0f} &nbsp;·&nbsp; Score {score_a:.2f}"
            f"</div>", unsafe_allow_html=True)
    with col_right:
        st.markdown(
            f"<div style='font-size:0.85rem;color:#aaa;text-align:right;'>"
            f"Elo {elo_b:.0f} &nbsp;·&nbsp; Score {score_b:.2f} &nbsp;·&nbsp; {eq_b} (local)"
            f"</div>", unsafe_allow_html=True)

    st.markdown(
        f'<div style="margin:0.5rem 0 0 0;font-size:0.9rem;">'
        f'<span style="color:{confianza_color};font-weight:600;">{confianza_label}</span>'
        f'<span style="color:#777;"> · Favorito: <strong style="color:#eee;">{favorito}</strong></span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # Log predicción pre-partido
    log_prediction(
        token,
        {
            "type": "pre_game",
            "game": f"{eq_a} @ {eq_b}",
            "modelo": modelo_tipo,
            "pred_visitor": prob_a_pct / 100,
            "pred_local": prob_b_pct / 100,
        },
    )

    # ──────────────────────────────────────────────
    # SECCIÓN 2: Por qué es favorito (razones concretas)
    # ──────────────────────────────────────────────
    st.markdown("---")
    st.markdown("### 📊 ¿Por qué es favorito?")

    factores_a = ctx.get("factores_a", {})
    factores_b = ctx.get("factores_b", {})
    elo_diff = elo_a - elo_b

    def _factor_card(label: str, val_a: float, val_b: float,
                     fmt: str = ".3f", higher_is_better: bool = True) -> str:
        fav = eq_a if (val_a > val_b) == higher_is_better else eq_b
        delta = val_a - val_b
        color = "#2563eb" if fav == eq_a else "#1e3a6a"
        fav_short = fav.split()[-1]
        return (
            f'<div style="background:rgba(255,255,255,0.05);padding:0.8rem 0.9rem;'
            f'border-radius:10px;border:1px solid rgba(255,255,255,0.1);">'
            f'<div style="font-size:0.7rem;color:#888;margin-bottom:0.3rem;">{label}</div>'
            f'<div style="display:flex;justify-content:space-between;align-items:baseline;">'
            f'<span style="font-size:0.95rem;font-weight:700;">{val_a:{fmt}}</span>'
            f'<span style="font-size:0.75rem;color:{color};font-weight:600;">'
            f'▶ {fav_short}</span>'
            f'<span style="font-size:0.95rem;font-weight:700;">{val_b:{fmt}}</span>'
            f'</div>'
            f'<div style="font-size:0.68rem;color:#666;margin-top:0.15rem;">'
            f'{eq_a.split()[-1]} vs {eq_b.split()[-1]} · dif {delta:+{fmt}}</div>'
            f'</div>'
        )

    # Elo
    elo_card = _factor_card("⚡ Elo Rating", elo_a, elo_b, ".0f", True)

    # 4 Factores (claves en mayúsculas según calcular_cuatro_factores_equipo)
    petc_card = _factor_card("🎯 % Tiro Efectivo (eFG%)",
                              factores_a.get("PETC", 0), factores_b.get("PETC", 0), ".3f", True)
    tp_card   = _factor_card("🔄 Tasa de Pérdidas (TOV%)",
                              factores_a.get("TP", 0), factores_b.get("TP", 0), ".3f", False)
    pro_card  = _factor_card("🏀 Reb. Ofensivo (ORB%)",
                              factores_a.get("PRO", 0), factores_b.get("PRO", 0), ".3f", True)
    ttl_card  = _factor_card("🆓 Tiros Libres (FTR)",
                              factores_a.get("TTL", 0), factores_b.get("TTL", 0), ".3f", True)

    # Subtítulo visitante / local
    st.markdown(
        f'<div style="display:flex;justify-content:space-between;'
        f'font-size:0.72rem;color:#666;margin-bottom:0.4rem;">'
        f'<span>← {eq_a} (visitante)</span><span>{eq_b} (local) →</span></div>',
        unsafe_allow_html=True,
    )
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(elo_card, unsafe_allow_html=True)
        st.markdown(pro_card, unsafe_allow_html=True)
    with c2:
        st.markdown(petc_card, unsafe_allow_html=True)
        st.markdown(ttl_card, unsafe_allow_html=True)
    with c3:
        st.markdown(tp_card, unsafe_allow_html=True)
        if is_ml:
            baseline_a = round(ctx["prob_a"] * 100, 1)
            baseline_b = round((1 - ctx["prob_a"]) * 100, 1)
            st.markdown(
                f'<div style="background:rgba(255,255,255,0.03);padding:0.8rem 0.9rem;'
                f'border-radius:10px;border:1px solid rgba(255,255,255,0.07);">'
                f'<div style="font-size:0.7rem;color:#888;margin-bottom:0.3rem;">'
                f'📐 Referencia 4F+Elo</div>'
                f'<div style="font-size:0.85rem;font-weight:600;">'
                f'{eq_a.split()[-1]} {baseline_a}%'
                f'<span style="color:#444;"> / </span>'
                f'{eq_b.split()[-1]} {baseline_b}%</div>'
                f'<div style="font-size:0.68rem;color:#555;margin-top:0.1rem;">'
                f'sin historial de forma</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f'<div style="background:rgba(255,255,255,0.03);padding:0.8rem 0.9rem;'
                f'border-radius:10px;border:1px solid rgba(255,255,255,0.07);">'
                f'<div style="font-size:0.7rem;color:#888;margin-bottom:0.2rem;">🏠 Ventaja Local</div>'
                f'<div style="font-size:0.85rem;font-weight:600;">{eq_b.split()[-1]}</div>'
                f'<div style="font-size:0.68rem;color:#555;">+3-5% histórico</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    # ──────────────────────────────────────────────
    # SECCIÓN 4: Predicción en Vivo
    # ──────────────────────────────────────────────
    st.markdown("---")

    _live_game_id = st.session_state.get("partido_seleccionado")
    _live_data = None

    if not _live_game_id:
        try:
            _juegos = get_scoreboard().get("scoreboard", {}).get("games", [])
            for _j in _juegos:
                if _j.get("gameStatus") != 2:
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

    _live_active = _live_data is not None and _live_data.get("period", 0) > 0

    live_result = None
    live_prob_a = prob_a_pct / 100
    live_prob_b = prob_b_pct / 100
    quarter_sel = 1
    home_live_score = 0
    visitor_live_score = 0

    if not _live_active:
        st.markdown(
            '<div style="display:flex;align-items:center;gap:0.5rem;color:#666;font-size:0.85rem;">'
            '<span>📺</span><span>Predicción en Vivo — el partido aún no está en curso</span>'
            '</div>',
            unsafe_allow_html=True,
        )
    else:
        _period = _live_data["period"]
        _q_label = {1: "Q1", 2: "Q2 / Medio Tiempo", 3: "Q3", 4: "Q4"}.get(_period, f"Q{_period}")
        _home_sc = int(_live_data["home"]["score"])
        _visit_sc = int(_live_data["visitor"]["score"])

        st.markdown(
            f'<div style="display:flex;align-items:center;gap:0.75rem;margin-bottom:0.5rem;">'
            f'<span style="background:#c0392b;color:#fff;font-size:0.7rem;font-weight:700;'
            f'padding:2px 8px;border-radius:12px;letter-spacing:0.05em;">● EN VIVO</span>'
            f'<span style="font-size:1rem;font-weight:600;">{_q_label}</span>'
            f'<span style="color:#888;font-size:0.9rem;">{eq_a.split()[-1]} '
            f'{_visit_sc} – {_home_sc} {eq_b.split()[-1]}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

        _q_default    = max(0, min(3, _period - 1))
        _fg_h_default = round(float(_live_data["home"]["fg_pct"]), 2)
        _fg_v_default = round(float(_live_data["visitor"]["fg_pct"]), 2)

        col_inputs = st.columns([1, 1, 1, 1, 1])
        with col_inputs[0]:
            quarter_sel = st.selectbox("Quarter", [1, 2, 3, 4], index=_q_default, key="live_quarter")
        with col_inputs[1]:
            home_live_score = st.number_input(f"{eq_b}", min_value=0, value=_home_sc, key="live_home")
        with col_inputs[2]:
            visitor_live_score = st.number_input(f"{eq_a}", min_value=0, value=_visit_sc, key="live_away")
        with col_inputs[3]:
            live_fg_home = st.number_input("FG% Local", min_value=0.0, max_value=1.0,
                                           value=_fg_h_default, step=0.01, key="live_fg_h")
        with col_inputs[4]:
            live_fg_visitor = st.number_input("FG% Visit.", min_value=0.0, max_value=1.0,
                                              value=_fg_v_default, step=0.01, key="live_fg_v")

        if quarter_sel <= 3 and (home_live_score > 0 or visitor_live_score > 0):
            rate = check_rate_limit(token)
            if not rate["allowed"]:
                st.error(f"⚠️ Límite de predicciones. Reinicia en {rate.get('reset_in_minutes', 60)} min.")
            else:
                live_result = predecir_en_vivo(
                    quarter=quarter_sel,
                    home_score=home_live_score,
                    visitor_score=visitor_live_score,
                    home_fg_pct=live_fg_home,
                    visitor_fg_pct=live_fg_visitor,
                    elo_diff=-(elo_a - elo_b),
                )
                if live_result:
                    live_prob_b = live_result["prob_local"]
                    live_prob_a = live_result["prob_visitante"]
                    log_prediction(token, {
                        "type": "live",
                        "game": f"{eq_a} @ {eq_b}",
                        "quarter": quarter_sel,
                        "score": f"{visitor_live_score}-{home_live_score}",
                        "pred_local": live_prob_b,
                        "pred_visitor": live_prob_a,
                    })

        if live_result:
            live_stats_model = get_live_model_stats()
            q_key = f"Q{quarter_sel}"
            acc_live = live_stats_model.get(q_key, {}).get("accuracy", 0)

            st.markdown(
                _prob_bar_html(eq_a, live_prob_a * 100, eq_b, live_prob_b * 100, height="44px"),
                unsafe_allow_html=True,
            )

            delta_a = (live_prob_a - prob_a_pct / 100) * 100
            delta_b = (live_prob_b - prob_b_pct / 100) * 100
            score_diff = visitor_live_score - home_live_score  # visitante - local
            fg_diff = live_fg_visitor - live_fg_home

            # Razones del favorito live
            live_fav = eq_a if live_prob_a > live_prob_b else eq_b
            reasons = []
            if abs(score_diff) >= 5:
                leader = eq_a if score_diff > 0 else eq_b
                reasons.append(f"▸ <b>{leader.split()[-1]}</b> gana por {abs(score_diff)} puntos")
            if abs(fg_diff) >= 0.04:
                better_fg = eq_a if fg_diff > 0 else eq_b
                reasons.append(f"▸ <b>{better_fg.split()[-1]}</b> mejor FG% "
                                f"({live_fg_visitor:.0%} vs {live_fg_home:.0%})")
            if abs(elo_a - elo_b) > 80:
                elo_lead = eq_a if elo_a > elo_b else eq_b
                reasons.append(f"▸ Elo: <b>{elo_lead.split()[-1]}</b> "
                                f"(+{abs(elo_a - elo_b):.0f})")
            if not reasons:
                reasons.append("▸ Partido muy parejo en todos los factores")

            reasons_html = " &nbsp;·&nbsp; ".join(reasons)
            acc_txt = f" · modelo Q{quarter_sel}: {acc_live:.0%}" if acc_live else ""
            st.markdown(
                f'<div style="margin-top:0.5rem;display:flex;justify-content:space-between;'
                f'align-items:center;flex-wrap:wrap;gap:0.5rem;">'
                f'<div style="font-size:0.8rem;color:#bbb;">{reasons_html}</div>'
                f'<div style="font-size:0.72rem;color:#666;">'
                f'{eq_a.split()[-1]} {live_prob_a:.0%} '
                f'({"↑" if delta_a > 0 else "↓"}{abs(delta_a):.0f}pp)'
                f'&nbsp;&nbsp;{eq_b.split()[-1]} {live_prob_b:.0%} '
                f'({"↑" if delta_b > 0 else "↓"}{abs(delta_b):.0f}pp)'
                f'{acc_txt}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    # ──────────────────────────────────────────────
    # SECCIÓN 5: Métricas del Modelo (expander)
    # ──────────────────────────────────────────────
    st.markdown("---")
    with st.expander("ℹ️ Sobre el Modelo de Predicción"):
        if is_ml:
            live_stats = get_live_model_stats()
            col_m1, col_m2 = st.columns(2)
            with col_m1:
                st.markdown("#### Entrenamiento")
                st.markdown(f"""
- **7,128 partidos** · 6 temporadas (2020-21 → 2025-26)
- **104 features** disponibles antes del tip-off
- Validación temporal: train 2020-24 / val 2024-25 / test 2025-26
- Modelo activo: **{modelo_label}**

| Métrica | Val 24-25 | Test 25-26 |
|---|---|---|
| Accuracy | 67.0% | 65.8% |
| LogLoss | 0.609 | 0.617 |
| Brier Score | 0.211 | 0.214 |
                """)
            with col_m2:
                st.markdown("#### Comparativa y En Vivo")
                st.markdown(f"""
| Referencia | Accuracy |
|---|---|
| Coin flip | 50% |
| Solo Elo | ~60% |
| Baseline 4F+Elo | ~60% |
| **Este modelo** | **65-67%** |
| FiveThirtyEight | 66-68% |

| Quarter | Accuracy en vivo |
|---|---|
| Q1 | {live_stats.get("Q1", {}).get("accuracy", 0):.1%} |
| Q2 | {live_stats.get("Q2", {}).get("accuracy", 0):.1%} |
| Q3 | {live_stats.get("Q3", {}).get("accuracy", 0):.1%} |
                """)

            st.markdown(f"""
**Features principales:** Elo diff · 4 Factores rolling (3/5/10 partidos) · Stats básicas ·
Offensive/Defensive Rating · Días de descanso · Back-to-back · Momentum

**{eq_a}:** Elo {elo_a:.0f} · Score {score_a:.2f} · ML {prob_a_pct}%  
**{eq_b}:** Elo {elo_b:.0f} · Score {score_b:.2f} · ML {prob_b_pct}%

> ⚠️ No incluye lesiones de último momento ni decisiones de coaching.
            """)
        else:
            st.markdown(f"""
### Baseline 4 Factores + Elo (60/40)

Combina los **4 Factores ofensivos** (60%) con el **sistema Elo** (40%).

| Factor | Peso | Qué mide |
|---|---|---|
| PETC | 40% | Porcentaje efectivo de tiro |
| TP | 25% | Tasa de pérdidas |
| PRO | 20% | Rebote ofensivo |
| TTL | 15% | Tasa de tiros libres |

**{eq_a}:** Score {score_a:.2f} · Elo {elo_a:.0f} · {prob_a_pct}%  
**{eq_b}:** Score {score_b:.2f} · Elo {elo_b:.0f} · {prob_b_pct}%

> Para predicciones más precisas, entrena y despliega un modelo ML.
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
    ctx = _build_match_context(datos_a, datos_b, equipo_a, equipo_b, df_nba, temporada=temporada)

    tab_prediction, tab_analysis = st.tabs(["🎯 Predicción", "📊 Análisis"])

    with tab_prediction:
        _render_tab_prediction(ctx)

    with tab_analysis:
        _render_tab_analisis_visual(ctx)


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
