"""
Auth System - Autenticación y control de acceso para la app NBA.

Protege el acceso a la aplicación con login y gestiona sesiones.
"""

import hashlib
import os
import json
import time
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict


USERS_FILE = "data/users.json"
SESSIONS_FILE = "data/sessions.json"
SESSION_TIMEOUT_HOURS = 8
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 30


def _hash_password(password: str, salt: str = None) -> tuple:
    """Genera hash de contraseña con salt."""
    if salt is None:
        salt = os.urandom(32).hex()
    hashed = hashlib.sha256(f"{salt}{password}".encode()).hexdigest()
    return hashed, salt


def _load_users() -> Dict:
    """Carga la base de datos de usuarios."""
    if not Path(USERS_FILE).exists():
        return {}
    with open(USERS_FILE, "r") as f:
        return json.load(f)


def _save_users(users: Dict):
    """Guarda la base de datos de usuarios."""
    Path(USERS_FILE).parent.mkdir(parents=True, exist_ok=True)
    with open(USERS_FILE, "w") as f:
        json.dump(users, f, indent=2)


def _load_sessions() -> Dict:
    """Carga sesiones activas."""
    if not Path(SESSIONS_FILE).exists():
        return {}
    with open(SESSIONS_FILE, "r") as f:
        return json.load(f)


def _save_sessions(sessions: Dict):
    """Guarda sesiones activas."""
    Path(SESSIONS_FILE).parent.mkdir(parents=True, exist_ok=True)
    with open(SESSIONS_FILE, "w") as f:
        json.dump(sessions, f, indent=2)


def create_admin_user(username: str = "admin", password: str = "NBA2026!"):
    """Crea un usuario administrador por defecto."""
    users = _load_users()
    if username in users:
        return False
    hashed, salt = _hash_password(password)
    users[username] = {
        "password_hash": hashed,
        "salt": salt,
        "role": "admin",
        "created": datetime.now().isoformat(),
        "max_predictions_per_hour": 100,
        "failed_attempts": 0,
        "locked_until": None,
    }
    _save_users(users)
    return True


def authenticate(username: str, password: str) -> Optional[Dict]:
    """
    Autentica un usuario. Retorna dict con token si es exitoso.
    """
    users = _load_users()
    if username not in users:
        return None

    user = users[username]

    # Check lockout
    if user.get("locked_until"):
        lock_time = datetime.fromisoformat(user["locked_until"])
        if datetime.now() < lock_time:
            remaining = (lock_time - datetime.now()).total_seconds() / 60
            return {"error": f"Cuenta bloqueada. Intenta en {remaining:.0f} minutos."}
        else:
            user["failed_attempts"] = 0
            user["locked_until"] = None
            _save_users(users)

    hashed, _ = _hash_password(password, user["salt"])
    if hashed != user["password_hash"]:
        user["failed_attempts"] = user.get("failed_attempts", 0) + 1
        if user["failed_attempts"] >= MAX_FAILED_ATTEMPTS:
            user["locked_until"] = (
                datetime.now() + timedelta(minutes=LOCKOUT_MINUTES)
            ).isoformat()
            _save_users(users)
            return {
                "error": f"Demasiados intentos fallidos. Cuenta bloqueada por {LOCKOUT_MINUTES} minutos."
            }
        _save_users(users)
        return {
            "error": f"Contraseña incorrecta. Intentos restantes: {MAX_FAILED_ATTEMPTS - user['failed_attempts']}"
        }

    # Reset failed attempts on success
    user["failed_attempts"] = 0
    user["locked_until"] = None
    _save_users(users)

    # Create session
    token = os.urandom(32).hex()
    sessions = _load_sessions()
    sessions[token] = {
        "username": username,
        "role": user["role"],
        "created": datetime.now().isoformat(),
        "expires": (
            datetime.now() + timedelta(hours=SESSION_TIMEOUT_HOURS)
        ).isoformat(),
        "max_predictions_per_hour": user.get("max_predictions_per_hour", 50),
        "predictions_this_hour": 0,
        "last_prediction_reset": datetime.now().isoformat(),
    }
    _save_sessions(sessions)

    return {
        "token": token,
        "username": username,
        "role": user["role"],
        "expires": sessions[token]["expires"],
    }


def validate_session(token: str) -> Optional[Dict]:
    """Valida un token de sesión. Retorna info del usuario si es válido."""
    sessions = _load_sessions()
    if token not in sessions:
        return None

    session = sessions[token]
    expires = datetime.fromisoformat(session["expires"])
    if datetime.now() > expires:
        del sessions[token]
        _save_sessions(sessions)
        return None

    return session


def invalidate_session(token: str):
    """Invalida una sesión (logout)."""
    sessions = _load_sessions()
    if token in sessions:
        del sessions[token]
        _save_sessions(sessions)


def cleanup_expired_sessions():
    """Elimina sesiones expiradas."""
    sessions = _load_sessions()
    now = datetime.now()
    expired = [
        t for t, s in sessions.items() if datetime.fromisoformat(s["expires"]) < now
    ]
    for t in expired:
        del sessions[t]
    if expired:
        _save_sessions(sessions)


def check_rate_limit(token: str) -> Dict:
    """
    Verifica rate limiting para predicciones.
    Retorna dict con allowed: bool y remaining: int.
    """
    sessions = _load_sessions()
    if token not in sessions:
        return {"allowed": False, "remaining": 0, "error": "Sesión inválida"}

    session = sessions[token]
    now = datetime.now()
    reset_time = datetime.fromisoformat(
        session.get("last_prediction_reset", now.isoformat())
    )

    # Reset counter cada hora
    if (now - reset_time).total_seconds() >= 3600:
        session["predictions_this_hour"] = 0
        session["last_prediction_reset"] = now.isoformat()

    max_preds = session.get("max_predictions_per_hour", 50)
    current = session.get("predictions_this_hour", 0)

    if current >= max_preds:
        _save_sessions(sessions)
        return {
            "allowed": False,
            "remaining": 0,
            "reset_in_minutes": int(3600 - (now - reset_time).total_seconds()) // 60,
        }

    session["predictions_this_hour"] = current + 1
    _save_sessions(sessions)

    return {
        "allowed": True,
        "remaining": max_preds - current - 1,
        "max_per_hour": max_preds,
    }


def log_prediction(token: str, prediction_data: Dict):
    """Registra una predicción para auditoría."""
    log_dir = Path("data/logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"predictions_{datetime.now().strftime('%Y%m')}.jsonl"

    session = validate_session(token)
    if not session:
        return

    entry = {
        "timestamp": datetime.now().isoformat(),
        "username": session["username"],
        "token_prefix": token[:8],
        **prediction_data,
    }

    with open(log_file, "a") as f:
        f.write(json.dumps(entry) + "\n")


def init_auth():
    """Inicializa el sistema de autenticación."""
    Path("data").mkdir(parents=True, exist_ok=True)
    Path("data/logs").mkdir(parents=True, exist_ok=True)
    create_admin_user()
    cleanup_expired_sessions()


if __name__ == "__main__":
    init_auth()
    print("Sistema de autenticación inicializado.")
    print("Usuario admin creado: admin / NBA2026!")
    print("Cambia la contraseña inmediatamente.")
