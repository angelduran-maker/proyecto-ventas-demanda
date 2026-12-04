"""Ejecuta todo el flujo: generar datos (si faltan), limpiar y entrenar.

Lo usa el contenedor 'procesador' de Docker Compose.
Uso local: python -m src.pipeline
"""
import os
from pathlib import Path

import pandas as pd

from src import generar_datos, limpieza, modelo

BASE = Path(__file__).resolve().parent.parent
RAW = Path(os.environ.get("RAW_CSV", BASE / "data" / "raw" / "ventas_raw.csv"))
SALIDA = Path(os.environ.get("SALIDA_DIR", BASE / "salida"))


def main():
    if not RAW.exists():
        print("No hay CSV crudo, generando datos sinteticos...")
        generar_datos.generar(RAW)
    print("1/2 Limpiando datos...")
    limpio, rep = limpieza.ejecutar(RAW, SALIDA)
    print(f"    {rep['registros_originales']} registros -> {rep['registros_limpios']} limpios")
    print("2/2 Entrenando y comparando modelos...")
    tabla, mejor = modelo.entrenar_y_comparar(pd.read_csv(SALIDA / "ventas_limpias.csv"), SALIDA)
    print(tabla.to_string(index=False))
    print("Mejor modelo:", mejor)
    print("Archivos guardados en", SALIDA)


if __name__ == "__main__":
    main()
