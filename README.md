# Ventas y demanda de papeleria

## Datos

Datos sinteticos de ventas 2025 (358 registros, 9 columnas) generados con src/generar_datos.py.
La limpieza (src/limpieza.py) elimina duplicados, corrige formatos, trata nulos y registros invalidos,
aplica 5 transformaciones y deja 308 registros limpios.

## Modelo

Regresion para predecir la demanda (cantidad). Se comparan Regresion lineal, Random Forest y Gradient Boosting
con MAE, RMSE y R2 y se guarda automaticamente el de menor RMSE en salida/modelo_demanda.joblib.
