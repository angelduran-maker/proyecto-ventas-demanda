import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

MESES = {1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril", 5: "Mayo", 6: "Junio",
         7: "Julio", 8: "Agosto", 9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre"}


def importar(ruta_csv):
    """Importa el CSV tal cual viene (todo como texto para detectar formatos)."""
    return pd.read_csv(ruta_csv, dtype=str, keep_default_na=True)


def _precio_a_numero(valor):
    """'$1,250.50' -> 1250.5. Si no se puede convertir regresa NaN."""
    if pd.isna(valor):
        return np.nan
    limpio = re.sub(r"[^0-9.\-]", "", str(valor))
    try:
        return float(limpio)
    except ValueError:
        return np.nan


def _fecha(valor):
    """Acepta AAAA-MM-DD y DD/MM/AAAA."""
    if pd.isna(valor):
        return pd.NaT
    v = str(valor).strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", v):
        return pd.to_datetime(v, format="%Y-%m-%d", errors="coerce")
    return pd.to_datetime(v, format="%d/%m/%Y", errors="coerce")


def limpiar(df_crudo):
    """Devuelve (df_limpio, reporte)."""
    df = df_crudo.copy()
    reporte = {"registros_originales": int(len(df)), "columnas_originales": int(df.shape[1])}

    # --- Diagnostico previo ---
    reporte["duplicados_exactos"] = int(df.duplicated().sum())
    reporte["nulos_por_columna"] = {c: int(n) for c, n in df.isna().sum().items() if n > 0}

    # --- Tratamiento de duplicados ---
    df = df.drop_duplicates().reset_index(drop=True)

    # --- TRANSFORMACION 1: normalizar texto (espacios y mayusculas) ---
    for col in ["sucursal", "categoria", "producto", "canal"]:
        df[col] = df[col].str.strip().str.lower()
    df["sucursal"] = df["sucursal"].str.title()
    df["categoria"] = df["categoria"].str.title()
    df["producto"] = df["producto"].str.capitalize()
    df["canal"] = df["canal"].replace({"en linea": "En linea", "tienda": "Tienda", "telefono": "Telefono"})

    # --- TRANSFORMACION 2: convertir tipos (precio con $ y comas, numeros, fechas) ---
    df["precio_unitario"] = df["precio_unitario"].map(_precio_a_numero)
    df["cantidad"] = pd.to_numeric(df["cantidad"], errors="coerce")
    df["descuento"] = pd.to_numeric(df["descuento"], errors="coerce")
    df["fecha"] = df["fecha"].map(_fecha)

    # --- Registros invalidos ---
    invalidos_cant = int(((df["cantidad"] <= 0)).sum())
    invalidos_desc = int(((df["descuento"] < 0) | (df["descuento"] > 0.5)).sum())
    reporte["cantidades_invalidas"] = invalidos_cant
    reporte["descuentos_invalidos"] = invalidos_desc
    df = df[~((df["cantidad"] <= 0) | (df["descuento"] < 0) | (df["descuento"] > 0.5))]

    # --- Nulos: se imputa el precio con la mediana del producto; el resto se elimina ---
    precios_nulos = int(df["precio_unitario"].isna().sum())
    mediana = df.groupby("producto")["precio_unitario"].transform("median")
    df["precio_unitario"] = df["precio_unitario"].fillna(mediana)
    reporte["precios_imputados_con_mediana"] = precios_nulos
    antes = len(df)
    df = df.dropna(subset=["cantidad", "sucursal", "fecha", "precio_unitario"])
    reporte["registros_eliminados_por_nulos"] = int(antes - len(df))
    df["cantidad"] = df["cantidad"].astype(int)

    # --- TRANSFORMACION 3: columnas derivadas de fecha ---
    df["mes"] = df["fecha"].dt.month
    df["nombre_mes"] = df["mes"].map(MESES)
    df["dia_semana"] = df["fecha"].dt.dayofweek
    df["trimestre"] = df["fecha"].dt.quarter

    # --- TRANSFORMACION 4: ingreso calculado ---
    df["ingreso"] = (df["cantidad"] * df["precio_unitario"] * (1 - df["descuento"])).round(2)

    # --- TRANSFORMACION 5: rango de precio (categorizacion) ---
    df["rango_precio"] = pd.cut(df["precio_unitario"], bins=[0, 50, 200, 1000],
                                labels=["Economico", "Medio", "Alto"])
    df["rango_precio"] = df["rango_precio"].astype(str)

    df = df.sort_values("fecha").reset_index(drop=True)
    df["fecha"] = df["fecha"].dt.strftime("%Y-%m-%d")

    reporte["registros_limpios"] = int(len(df))
    reporte["columnas_limpias"] = int(df.shape[1])
    reporte["transformaciones_aplicadas"] = [
        "Normalizar texto (espacios y mayusculas)",
        "Convertir tipos (precio con $ y comas a numero, fechas a formato unico)",
        "Columnas derivadas de la fecha (mes, nombre_mes, dia_semana, trimestre)",
        "Calcular ingreso = cantidad x precio x (1 - descuento)",
        "Categorizar el precio en rangos (Economico, Medio, Alto)",
    ]
    return df, reporte


def ejecutar(ruta_crudo, carpeta_salida):
    carpeta = Path(carpeta_salida)
    carpeta.mkdir(parents=True, exist_ok=True)
    crudo = importar(ruta_crudo)
    limpio, reporte = limpiar(crudo)
    limpio.to_csv(carpeta / "ventas_limpias.csv", index=False)
    (carpeta / "reporte_limpieza.json").write_text(json.dumps(reporte, indent=2, ensure_ascii=False), encoding="utf-8")
    return limpio, reporte


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    limpio, rep = ejecutar(base / "data" / "raw" / "ventas_raw.csv", base / "salida")
    print(json.dumps(rep, indent=2, ensure_ascii=False))