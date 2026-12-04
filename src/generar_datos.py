import numpy as np
import pandas as pd
from pathlib import Path

SEMILLA = 42
N_VALIDOS = 340

SUCURSALES = ["Centro", "Norte", "Sur", "Poniente"]
CATEGORIAS = {
    "Escritura": [("Cuaderno", 38), ("Lapiz", 8), ("Pluma", 15)],
    "Mochilas": [("Mochila escolar", 450), ("Lonchera", 180)],
    "Tecnologia": [("Calculadora", 400), ("USB 64GB", 220)],
    "Arte": [("Acuarelas", 120), ("Block de dibujo", 65)],
}
CANALES = ["Tienda", "En linea", "Telefono"]
# Demanda base por categoria
BASE = {"Escritura": 14, "Mochilas": 4, "Tecnologia": 3, "Arte": 6}
# Temporada escolar: agosto y enero suben, diciembre baja
ESTACION = {1: 1.4, 2: 1.0, 3: 0.9, 4: 0.9, 5: 0.9, 6: 0.8, 7: 1.0, 8: 1.9, 9: 1.3, 10: 1.0, 11: 1.0, 12: 0.7}
EFECTO_SUCURSAL = {"Centro": 1.25, "Norte": 1.0, "Sur": 0.8, "Poniente": 0.95}
EFECTO_CANAL = {"Tienda": 1.0, "En linea": 1.15, "Telefono": 0.7}


def generar(ruta_salida):
    rng = np.random.default_rng(SEMILLA)
    filas = []
    fechas = pd.date_range("2025-01-01", "2025-12-31")
    for i in range(N_VALIDOS):
        fecha = fechas[rng.integers(0, len(fechas))]
        cat = rng.choice(list(CATEGORIAS))
        prod, precio_lista = CATEGORIAS[cat][rng.integers(0, len(CATEGORIAS[cat]))]
        sucursal = rng.choice(SUCURSALES)
        canal = rng.choice(CANALES)
        descuento = float(rng.choice([0, 0, 0, 0.05, 0.10, 0.15, 0.20]))
        precio = round(precio_lista * rng.uniform(0.95, 1.08), 2)
        media = (BASE[cat] * ESTACION[fecha.month] * EFECTO_SUCURSAL[sucursal]
                 * EFECTO_CANAL[canal] * (1 + 2.2 * descuento))
        cantidad = max(1, int(rng.poisson(media)))
        filas.append({
            "id_venta": 1000 + i,
            "fecha": fecha.strftime("%Y-%m-%d"),
            "sucursal": sucursal,
            "categoria": cat,
            "producto": prod,
            "canal": canal,
            "cantidad": cantidad,
            "precio_unitario": precio,
            "descuento": descuento,
        })
    df = pd.DataFrame(filas)

    # ---- Inyeccion de errores (a proposito) ----
    sucio = df.copy().astype({"cantidad": "object", "precio_unitario": "object"})
    idx = rng.permutation(len(sucio))
    # 1) Formatos de fecha mezclados
    for k in idx[:40]:
        f = pd.to_datetime(sucio.loc[k, "fecha"])
        sucio.loc[k, "fecha"] = f.strftime("%d/%m/%Y")
    # 2) Texto inconsistente en sucursal y canal
    for k in idx[40:80]:
        sucio.loc[k, "sucursal"] = rng.choice([" " + sucio.loc[k, "sucursal"].upper(), sucio.loc[k, "sucursal"].lower() + " "])
    for k in idx[80:110]:
        sucio.loc[k, "canal"] = rng.choice(["en linea", "EN LINEA", "tienda "]) if sucio.loc[k, "canal"] != "Telefono" else "telefono"
    # 3) Precio como texto con $ y comas
    for k in idx[110:150]:
        sucio.loc[k, "precio_unitario"] = "${:,.2f}".format(float(sucio.loc[k, "precio_unitario"]))
    # 4) Nulos
    for k in idx[150:162]:
        sucio.loc[k, "cantidad"] = np.nan
    for k in idx[162:174]:
        sucio.loc[k, "precio_unitario"] = np.nan
    for k in idx[174:180]:
        sucio.loc[k, "sucursal"] = np.nan
    # 5) Cantidades invalidas (negativas o cero)
    for k in idx[180:187]:
        sucio.loc[k, "cantidad"] = -int(rng.integers(1, 5))
    for k in idx[187:190]:
        sucio.loc[k, "cantidad"] = 0
    # 6) Descuento fuera de rango
    for k in idx[190:194]:
        sucio.loc[k, "descuento"] = 1.5
    # 7) Duplicados exactos
    dup = sucio.iloc[idx[200:218]]
    sucio = pd.concat([sucio, dup], ignore_index=True)
    sucio = sucio.sample(frac=1, random_state=SEMILLA).reset_index(drop=True)

    ruta = Path(ruta_salida)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    sucio.to_csv(ruta, index=False)
    return sucio


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "data" / "raw" / "ventas_raw.csv"
    d = generar(out)
    print(f"Generado {out} con {len(d)} filas y {d.shape[1]} columnas")