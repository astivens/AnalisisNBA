"""
Model Encryptor - Cifrado del modelo de producción.

Cifra el archivo .joblib para protegerlo contra acceso no autorizado.
"""

import os
import hashlib
from pathlib import Path
from typing import Optional


MODEL_PATH = "data/model_produccion.joblib"
ENCRYPTED_PATH = "data/model_produccion.enc"
META_PATH = "data/model_produccion_metadata.json"


def _get_key(password: str = None) -> bytes:
    """Genera clave de cifrado desde contraseña o variable de entorno."""
    secret = password or os.getenv("MODEL_SECRET", "nba-analytics-2026")
    return hashlib.sha256(secret.encode()).digest()


def encrypt_model(input_path: str = MODEL_PATH, output_path: str = ENCRYPTED_PATH):
    """
    Cifra el modelo .joblib usando XOR con clave SHA-256.

    Esto no es cifrado militar pero disuade el acceso casual al modelo.
    """
    if not Path(input_path).exists():
        print(f"Modelo no encontrado en {input_path}")
        return False

    key = _get_key()
    with open(input_path, "rb") as f:
        data = f.read()

    encrypted = bytearray()
    for i, byte in enumerate(data):
        encrypted.append(byte ^ key[i % len(key)])

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "wb") as f:
        f.write(bytes(encrypted))

    print(f"Modelo cifrado: {input_path} -> {output_path}")
    print(f"Tamaño: {len(data)} bytes -> {len(encrypted)} bytes")
    return True


def decrypt_model(
    input_path: str = ENCRYPTED_PATH,
    output_path: str = MODEL_PATH,
    password: str = None,
):
    """
    Descifra el modelo cifrado.
    """
    if not Path(input_path).exists():
        print(f"Modelo cifrado no encontrado en {input_path}")
        return False

    key = _get_key(password)
    with open(input_path, "rb") as f:
        data = f.read()

    decrypted = bytearray()
    for i, byte in enumerate(data):
        decrypted.append(byte ^ key[i % len(key)])

    with open(output_path, "wb") as f:
        f.write(bytes(decrypted))

    return True


def load_encrypted_model(password: str = None):
    """
    Carga el modelo cifrado directamente sin escribir en disco.
    """
    try:
        import joblib
        import io
    except ImportError:
        return None

    if not Path(ENCRYPTED_PATH).exists():
        return None

    key = _get_key(password)
    with open(ENCRYPTED_PATH, "rb") as f:
        data = f.read()

    decrypted = bytearray()
    for i, byte in enumerate(data):
        decrypted.append(byte ^ key[i % len(key)])

    try:
        model = joblib.load(io.BytesIO(bytes(decrypted)))
        return model
    except Exception as e:
        print(f"Error descifrando modelo: {e}")
        return None


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Uso: python model_encryptor.py [encrypt|decrypt|load]")
        sys.exit(1)

    action = sys.argv[1]

    if action == "encrypt":
        encrypt_model()
    elif action == "decrypt":
        decrypt_model()
    elif action == "load":
        model = load_encrypted_model()
        if model:
            print("Modelo cargado exitosamente desde archivo cifrado.")
        else:
            print("Error cargando modelo cifrado.")
