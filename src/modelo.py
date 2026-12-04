import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

OBJETIVO = "cantidad"
NUMERICAS = ["mes", "dia_semana", "precio_unitario", "descuento"]
CATEGORICAS = ["sucursal", "categoria", "canal"]
CARACTERISTICAS = NUMERICAS + CATEGORICAS


def _preprocesador():
    return ColumnTransformer([
        ("num", StandardScaler(), NUMERICAS),
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAS),
    ])


def _algoritmos():
    return {
        "Regresion lineal": LinearRegression(),
        "Random Forest": RandomForestRegressor(n_estimators=200, random_state=42),
        "Gradient Boosting": GradientBoostingRegressor(random_state=42),
    }


def entrenar_y_comparar(df, carpeta_salida):
    """Entrena los 3 modelos, compara metricas y guarda el mejor (menor RMSE)."""
    X = df[CARACTERISTICAS]
    y = df[OBJETIVO]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42)

    filas, entrenados = [], {}
    for nombre, algoritmo in _algoritmos().items():
        pipe = Pipeline([("prep", _preprocesador()), ("modelo", algoritmo)])
        pipe.fit(X_train, y_train)
        pred = pipe.predict(X_test)
        cv = cross_val_score(pipe, X_train, y_train, cv=5, scoring="r2")
        filas.append({
            "Modelo": nombre,
            "MAE": round(mean_absolute_error(y_test, pred), 3),
            "RMSE": round(float(np.sqrt(mean_squared_error(y_test, pred))), 3),
            "R2": round(r2_score(y_test, pred), 3),
            "R2 validacion cruzada (5)": round(float(cv.mean()), 3),
        })
        entrenados[nombre] = pipe

    tabla = pd.DataFrame(filas).sort_values("RMSE").reset_index(drop=True)
    mejor = tabla.loc[0, "Modelo"]

    carpeta = Path(carpeta_salida)
    carpeta.mkdir(parents=True, exist_ok=True)
    joblib.dump(entrenados[mejor], carpeta / "modelo_demanda.joblib")
    tabla.to_csv(carpeta / "comparacion_modelos.csv", index=False)
    info = {"mejor_modelo": mejor, "objetivo": OBJETIVO, "caracteristicas": CARACTERISTICAS,
            "registros_entrenamiento": int(len(X_train)), "registros_prueba": int(len(X_test))}
    (carpeta / "modelo_info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    return tabla, mejor


def cargar_modelo(carpeta):
    return joblib.load(Path(carpeta) / "modelo_demanda.joblib")


def predecir(modelo, mes, dia_semana, sucursal, categoria, canal, precio_unitario, descuento):
    """Prediccion REAL con el modelo entrenado (no hay valores fijos ni aleatorios)."""
    fila = pd.DataFrame([{
        "mes": mes, "dia_semana": dia_semana, "sucursal": sucursal, "categoria": categoria,
        "canal": canal, "precio_unitario": precio_unitario, "descuento": descuento}])
    return float(max(0, modelo.predict(fila)[0]))


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    df = pd.read_csv(base / "salida" / "ventas_limpias.csv")
    tabla, mejor = entrenar_y_comparar(df, base / "salida")
    print(tabla.to_string(index=False))
    print("Mejor modelo:", mejor)