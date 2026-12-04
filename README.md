# Ventas y demanda de papeleria

## Datos

Datos sinteticos de ventas 2025 (358 registros, 9 columnas) generados con src/generar_datos.py.
La limpieza (src/limpieza.py) elimina duplicados, corrige formatos, trata nulos y registros invalidos,
aplica 5 transformaciones y deja 308 registros limpios.

## Dashboard

Streamlit con 6 KPIs, 6 graficas de 5 tipos, 3 filtros (sucursal, categoria y fechas),
descarga de reporte CSV y Excel, y una pestana para predecir la demanda con el modelo entrenado.
Ejecucion: streamlit run src/app.py

## Docker

docker compose up -d --build levanta 3 servicios (procesador, app, balanceador) en http://localhost:8080.
Escalado: docker compose up -d --scale app=2. Recuperacion: restart unless-stopped.
## Modelo

Regresion para predecir la demanda (cantidad). Se comparan Regresion lineal, Random Forest y Gradient Boosting
con MAE, RMSE y R2 y se guarda automaticamente el de menor RMSE en salida/modelo_demanda.joblib.
