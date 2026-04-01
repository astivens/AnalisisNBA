"""
rebuild_dataset.py - Pipeline completo de re-descarga, dataset y reentrenamiento.

Ejecutar localmente (requiere acceso a stats.nba.com):
    python ml/rebuild_dataset.py

Pasos:
  1. Re-descarga partidos de todas las temporadas con stats de box score
  2. Guarda en BD con columnas HOME_FGM, HOME_FGA, VISITOR_OREB, etc.
  3. Reconstruye el dataset de entrenamiento
  4. Reentrena y guarda el modelo de producción
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd

TEMPORADAS = [
    "2020-21",
    "2021-22",
    "2022-23",
    "2023-24",
    "2024-25",
    "2025-26",
]

DELAY_ENTRE_TEMPORADAS = 3  # segundos entre llamadas para evitar rate-limit


def _get_db():
    from utils.database import get_db_manager
    return get_db_manager()


def paso1_redownload(db, temporadas, forzar=False):
    """Re-descarga partidos con stats completas de box score."""
    from utils.game_results import obtener_resultados_temporada_completa

    print("\n=== PASO 1: Descarga de partidos con box score stats ===")
    total_nuevos = 0

    for temporada in temporadas:
        print(f"\n  [{temporada}] descargando...")
        try:
            existentes = db.cargar_partidos(temporada)
            tiene_box = (
                not existentes.empty
                and "HOME_FGM" in existentes.columns
                and existentes["HOME_FGM"].sum() > 0
            )
            if tiene_box and not forzar:
                print(f"  [{temporada}] ya tiene stats de box score ({len(existentes)} partidos) — omitiendo")
                continue

            df = obtener_resultados_temporada_completa(temporada, db_manager=None)
            if df.empty:
                print(f"  [{temporada}] sin datos (¿bloqueado o sin partidos?)")
                continue

            tiene_box_nuevo = "HOME_FGM" in df.columns and df["HOME_FGM"].sum() > 0
            print(f"  [{temporada}] {len(df)} partidos  |  box score: {'✓' if tiene_box_nuevo else '✗'}")

            db.guardar_partidos(df, temporada)
            total_nuevos += len(df)
            time.sleep(DELAY_ENTRE_TEMPORADAS)

        except Exception as e:
            print(f"  [{temporada}] ERROR: {e}")

    print(f"\nPaso 1 completado. Partidos nuevos/actualizados: {total_nuevos}")


def paso2_dataset(db):
    """Reconstruye el dataset desde la BD."""
    from ml.dataset_builder import construir_dataset, guardar_dataset

    print("\n=== PASO 2: Construyendo dataset ===")
    dataset = construir_dataset(db_manager=db)
    if dataset.empty:
        print("ERROR: dataset vacío. Verifica que la BD tiene datos.")
        return None

    ruta = guardar_dataset(dataset)
    print(f"Dataset guardado: {ruta}  ({len(dataset)} filas, {len(dataset.columns)} cols)")
    return dataset


def paso3_entrenamiento():
    """Reentrena el modelo de producción."""
    from ml.model_training import entrenar_pipeline_completo

    print("\n=== PASO 3: Reentrenando modelo ===")
    resultado = entrenar_pipeline_completo()
    if resultado:
        print("Modelo guardado. Métricas por tipo:")
        for tipo, info in resultado.items():
            metricas = info.get("metricas", {})
            val_acc = metricas.get("val_accuracy", "N/A")
            test_acc = metricas.get("test_accuracy", "N/A")
            print(f"  [{tipo}]  val_accuracy={val_acc:.4f}  test_accuracy={test_acc:.4f}")
    else:
        print("ERROR: entrenamiento falló.")
    return resultado


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Pipeline de re-descarga y reentrenamiento NBA")
    parser.add_argument("--forzar", action="store_true", help="Re-descarga aunque ya tenga box scores")
    parser.add_argument("--solo-dataset", action="store_true", help="Solo reconstruye dataset (sin descargar)")
    parser.add_argument("--solo-train", action="store_true", help="Solo reentrena (usa dataset existente)")
    args = parser.parse_args()

    db = _get_db()

    if args.solo_train:
        paso3_entrenamiento()
    elif args.solo_dataset:
        paso2_dataset(db)
        paso3_entrenamiento()
    else:
        paso1_redownload(db, TEMPORADAS, forzar=args.forzar)
        ds = paso2_dataset(db)
        if ds is not None:
            paso3_entrenamiento()

    print("\n✓ Pipeline completado.")
