"""
Caché en disco local para datos de NBA
Persiste entre sesiones y acelera la carga
"""

import os
import json
import pickle
import hashlib
import time
from pathlib import Path
from typing import Any, Optional
import pandas as pd

CACHE_DIR = Path(".cache")
CACHE_DIR.mkdir(exist_ok=True)

CACHE_TTL = {
    "equipos": 3600 * 24,  # 24 horas
    "partidos": 3600 * 6,  # 6 horas
    "rankings": 3600 * 12,  # 12 horas
    "temporadas": 3600 * 24 * 7,  # 1 semana
}


def _get_cache_path(key: str) -> Path:
    """Genera path único para cada clave."""
    key_hash = hashlib.md5(key.encode()).hexdigest()
    return CACHE_DIR / f"{key_hash}.cache"


def get_cache(key: str, ttl_name: str = "equipos") -> Optional[Any]:
    """
    Obtiene datos del caché si existe y no ha expirado.

    Args:
        key: Clave única para identificar los datos
        ttl_name: Nombre del TTL a usar (equipos, partidos, rankings, temporadas)

    Returns:
        Datos en caché o None si no existe/expiró
    """
    cache_path = _get_cache_path(key)
    if not cache_path.exists():
        return None

    try:
        with open(cache_path, "rb") as f:
            data = pickle.load(f)

        if "expires" in data and time.time() > data["expires"]:
            cache_path.unlink()
            return None

        return data["value"]
    except Exception:
        return None


def set_cache(key: str, value: Any, ttl_name: str = "equipos") -> None:
    """
    Guarda datos en caché con TTL.

    Args:
        key: Clave única para identificar los datos
        value: Datos a guardar (puede ser DataFrame, dict, etc.)
        ttl_name: Nombre del TTL a usar
    """
    cache_path = _get_cache_path(key)
    ttl = CACHE_TTL.get(ttl_name, 3600)

    data = {"value": value, "expires": time.time() + ttl, "created": time.time()}

    try:
        with open(cache_path, "wb") as f:
            pickle.dump(data, f)
    except Exception:
        pass


def invalidate_cache(key: str) -> None:
    """Elimina una entrada específica del caché."""
    cache_path = _get_cache_path(key)
    if cache_path.exists():
        cache_path.unlink()


def clear_all_cache() -> None:
    """Elimina todo el caché."""
    for cache_file in CACHE_DIR.glob("*.cache"):
        cache_file.unlink()


def get_cache_size() -> int:
    """Tamaño total del caché en bytes."""
    total = 0
    for cache_file in CACHE_DIR.glob("*.cache"):
        total += cache_file.stat().st_size
    return total


def cache_to_json(value: Any) -> dict:
    """Convierte value a formato JSON-serializable para caché."""
    if isinstance(value, pd.DataFrame):
        return {
            "_type": "dataframe",
            "data": value.to_dict(orient="records"),
            "columns": list(value.columns),
            "index": list(value.index) if value.index.name else None,
        }
    return {"_type": "raw", "data": value}


def cache_from_json(data: dict) -> Any:
    """Convierte datos del caché de vuelta al tipo original."""
    if data.get("_type") == "dataframe":
        df = pd.DataFrame(data["data"])
        if data.get("columns"):
            df = df[data["columns"]]
        if data.get("index") and data["index"] is not None:
            df.index = data["index"]
        return df
    return data.get("data")
