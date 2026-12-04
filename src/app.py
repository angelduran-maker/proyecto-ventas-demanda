"""Dashboard de ventas y prediccion de demanda (Streamlit + Pandas + Plotly)."""
import io
import json
import os
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))  # para que "import src" funcione con streamlit run

from src import modelo as ml  # noqa: E402
SALIDA = Path(os.environ.get("SALIDA_DIR", BASE / "salida"))

st.set_page_config(page_title="Ventas y demanda", page_icon=":bar_chart:", layout="wide")


@st.cache_data
def cargar_datos(ruta):
    df = pd.read_csv(ruta, parse_dates=["fecha"])
    return df


@st.cache_resource
def cargar_modelo(ruta):
    return ml.cargar_modelo(ruta)


if not (SALIDA / "ventas_limpias.csv").exists():
    st.error("Aun no hay datos procesados. Ejecuta primero: python -m src.pipeline "
             "(en Docker lo hace el servicio 'procesador').")
    st.stop()

df = cargar_datos(SALIDA / "ventas_limpias.csv")

st.title("Ventas y demanda de papeleria")
st.caption("Datos sinteticos de 2025. Los filtros de la izquierda actualizan KPIs, graficas y reporte.")

# ---------------- Filtros (3 interactivos) ----------------
st.sidebar.header("Filtros")
sucursales = st.sidebar.multiselect("Sucursal", sorted(df["sucursal"].unique()),
                                    default=sorted(df["sucursal"].unique()))
categorias = st.sidebar.multiselect("Categoria", sorted(df["categoria"].unique()),
                                    default=sorted(df["categoria"].unique()))
f_min, f_max = df["fecha"].min().date(), df["fecha"].max().date()
rango = st.sidebar.date_input("Rango de fechas", value=(f_min, f_max), min_value=f_min, max_value=f_max)
if isinstance(rango, tuple) and len(rango) == 2:
    desde, hasta = rango
else:
    desde, hasta = f_min, f_max

filtrado = df[df["sucursal"].isin(sucursales) & df["categoria"].isin(categorias)
              & (df["fecha"].dt.date >= desde) & (df["fecha"].dt.date <= hasta)]

tab_dash, tab_pred, tab_modelos = st.tabs(["Dashboard", "Prediccion de demanda", "Datos y modelos"])

# ---------------- Dashboard ----------------
with tab_dash:
    if filtrado.empty:
        st.warning("No hay registros con esos filtros.")
    else:
        # KPIs (6)
        ingreso_total = filtrado["ingreso"].sum()
        unidades = int(filtrado["cantidad"].sum())
        n_ventas = len(filtrado)
        ticket = ingreso_total / n_ventas
        mejor_prod = filtrado.groupby("producto")["ingreso"].sum().idxmax()
        mejor_suc = filtrado.groupby("sucursal")["ingreso"].sum().idxmax()
        c = st.columns(6)
        c[0].metric("Ingreso total", f"${ingreso_total:,.0f}")
        c[1].metric("Unidades vendidas", f"{unidades:,}")
        c[2].metric("Numero de ventas", f"{n_ventas:,}")
        c[3].metric("Ticket promedio", f"${ticket:,.2f}")
        c[4].metric("Producto estrella", mejor_prod)
        c[5].metric("Mejor sucursal", mejor_suc)

        # Graficas (6, de 5 tipos: linea, barras, circular, histograma, dispersion, caja)
        orden_meses = list(range(1, 13))
        por_mes = filtrado.groupby(["mes", "nombre_mes"], as_index=False)["ingreso"].sum().sort_values("mes")
        g1 = px.line(por_mes, x="nombre_mes", y="ingreso", markers=True, title="Ingreso por mes (linea)",
                     labels={"nombre_mes": "Mes", "ingreso": "Ingreso (MXN)"})
        por_cat = filtrado.groupby("categoria", as_index=False)["ingreso"].sum()
        g2 = px.bar(por_cat, x="categoria", y="ingreso", color="categoria", title="Ingreso por categoria (barras)",
                    labels={"categoria": "Categoria", "ingreso": "Ingreso (MXN)"})
        por_canal = filtrado.groupby("canal", as_index=False)["ingreso"].sum()
        g3 = px.pie(por_canal, names="canal", values="ingreso", hole=0.4, title="Ingreso por canal (circular)")
        g4 = px.histogram(filtrado, x="cantidad", nbins=25, title="Distribucion de unidades por venta (histograma)",
                          labels={"cantidad": "Unidades por venta"})
        g5 = px.scatter(filtrado, x="precio_unitario", y="cantidad", color="categoria",
                        title="Precio vs unidades (dispersion)",
                        labels={"precio_unitario": "Precio unitario", "cantidad": "Unidades"})
        g6 = px.box(filtrado, x="sucursal", y="ingreso", color="sucursal", title="Ingreso por venta y sucursal (caja)",
                    labels={"sucursal": "Sucursal", "ingreso": "Ingreso (MXN)"})
        a, b = st.columns(2)
        a.plotly_chart(g1, use_container_width=True)
        b.plotly_chart(g2, use_container_width=True)
        a, b = st.columns(2)
        a.plotly_chart(g3, use_container_width=True)
        b.plotly_chart(g4, use_container_width=True)
        a, b = st.columns(2)
        a.plotly_chart(g5, use_container_width=True)
        b.plotly_chart(g6, use_container_width=True)

        # Reporte descargable (CSV y Excel)
        st.subheader("Reporte")
        resumen = filtrado.groupby(["sucursal", "categoria"], as_index=False).agg(
            ventas=("id_venta", "count"), unidades=("cantidad", "sum"), ingreso=("ingreso", "sum")).round(2)
        st.dataframe(resumen, use_container_width=True, hide_index=True)
        d1, d2 = st.columns(2)
        d1.download_button("Descargar reporte CSV", resumen.to_csv(index=False).encode("utf-8"),
                           file_name="reporte_ventas.csv", mime="text/csv")
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as w:
            resumen.to_excel(w, sheet_name="Resumen", index=False)
            filtrado.to_excel(w, sheet_name="Detalle", index=False)
        d2.download_button("Descargar reporte Excel", buf.getvalue(), file_name="reporte_ventas.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ---------------- Prediccion ----------------
with tab_pred:
    st.subheader("Predice las unidades que se venderan")
    st.write("Captura los datos de una venta futura. El modelo entrenado calcula la demanda esperada.")
    if not (SALIDA / "modelo_demanda.joblib").exists():
        st.error("Falta el modelo entrenado. Ejecuta python -m src.pipeline")
    else:
        modelo_cargado = cargar_modelo(SALIDA)
        info = json.loads((SALIDA / "modelo_info.json").read_text(encoding="utf-8"))
        st.caption(f"Modelo en uso: {info['mejor_modelo']}")
        cols = st.columns(3)
        mes = cols[0].selectbox("Mes", list(range(1, 13)), index=7)
        dias = ["Lunes", "Martes", "Miercoles", "Jueves", "Viernes", "Sabado", "Domingo"]
        dia = cols[1].selectbox("Dia de la semana", dias)
        sucursal = cols[2].selectbox("Sucursal ", sorted(df["sucursal"].unique()))
        cols = st.columns(3)
        categoria = cols[0].selectbox("Categoria ", sorted(df["categoria"].unique()))
        canal = cols[1].selectbox("Canal", sorted(df["canal"].unique()))
        precio_ref = float(df[df["categoria"] == categoria]["precio_unitario"].median())
        precio = cols[2].number_input("Precio unitario", min_value=1.0, value=round(precio_ref, 2), step=1.0)
        descuento = st.slider("Descuento", 0.0, 0.30, 0.0, 0.05)
        if st.button("Predecir demanda", type="primary"):
            pred = ml.predecir(modelo_cargado, mes, dias.index(dia), sucursal, categoria, canal, precio, descuento)
            st.success(f"Demanda estimada: {pred:.1f} unidades (aprox. {round(pred)}).")

# ---------------- Datos y modelos ----------------
with tab_modelos:
    st.subheader("Comparacion de datos originales y procesados")
    rep_path = SALIDA / "reporte_limpieza.json"
    if rep_path.exists():
        rep = json.loads(rep_path.read_text(encoding="utf-8"))
        x = st.columns(4)
        x[0].metric("Registros originales", rep["registros_originales"])
        x[1].metric("Registros limpios", rep["registros_limpios"])
        x[2].metric("Duplicados eliminados", rep["duplicados_exactos"])
        x[3].metric("Columnas (antes / despues)", f"{rep['columnas_originales']} / {rep['columnas_limpias']}")
        st.json(rep, expanded=False)
    st.subheader("Tabla comparativa de modelos")
    comp = SALIDA / "comparacion_modelos.csv"
    if comp.exists():
        st.dataframe(pd.read_csv(comp), use_container_width=True, hide_index=True)
        st.caption("Menor RMSE y MAE es mejor; R2 mas cercano a 1 es mejor. Se guarda el de menor RMSE.")
    st.subheader("Datos procesados")
    st.dataframe(filtrado.head(200), use_container_width=True)
