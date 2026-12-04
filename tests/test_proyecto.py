"""Pruebas funcionales basicas. Ejecutar: python tests/test_proyecto.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src import generar_datos, limpieza, modelo


def test_limpieza_y_modelo(tmp_path):
    crudo = tmp_path / "raw.csv"
    generar_datos.generar(crudo)
    limpio, rep = limpieza.ejecutar(crudo, tmp_path / "out")
    assert len(limpio) >= 200 and limpio.shape[1] >= 6
    assert limpio.duplicated().sum() == 0
    assert (limpio["cantidad"] > 0).all()
    assert limpio["precio_unitario"].dtype.kind == "f"
    tabla, mejor = modelo.entrenar_y_comparar(limpio, tmp_path / "out")
    assert len(tabla) == 3
    m = modelo.cargar_modelo(tmp_path / "out")
    p1 = modelo.predecir(m, 8, 1, "Centro", "Escritura", "Tienda", 38, 0.0)
    p2 = modelo.predecir(m, 8, 1, "Centro", "Escritura", "Tienda", 38, 0.2)
    assert p1 != p2  # la prediccion depende de las entradas


if __name__ == "__main__":
    import tempfile
    test_limpieza_y_modelo(Path(tempfile.mkdtemp()))
    print("OK")