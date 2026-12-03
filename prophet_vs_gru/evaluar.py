"""Compara Prophet (reentrenado en cada origen) con la GRU A y el baseline, en exactamente los mismos pares.

Lee entradas/filas_A.parquet y salidas/predicciones_prophet.parquet; escribe salidas/comparacion.csv y
salidas/resultados.md. Solo hechos; la interpretación es del grupo.

  python evaluar.py [--prueba]
"""
import sys
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
METODOS = {"pred": "GRU final (A)", "yhat": "Prophet (reentrenado cada día)", "base_dow": "Mismo día de la semana"}


def wape(d, col):
    return 100 * (d[col] - d["y"]).abs().sum() / d["y"].sum()


def sesgo(d, col):
    return 100 * (d[col] - d["y"]).sum() / d["y"].sum()


def tabla_md(df):
    """Tabla markdown sin tabulate (la versión instalada es antigua)."""
    cols = [df.index.name or ""] + [str(c) for c in df.columns]
    filas = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for i, r in df.iterrows():
        filas.append("| " + " | ".join([str(i)] + [f"{v:.2f}".replace(".", ",") if isinstance(v, float) else str(v) for v in r]) + " |")
    return "\n".join(filas)


def main(prueba=False):
    sal = AQUI / "salidas" / ("prueba" if prueba else "")
    a = pd.read_parquet(AQUI / "entradas" / "filas_A.parquet")
    p = pd.read_parquet(sal / "predicciones_prophet.parquet")
    p["origen"] = pd.to_datetime(p["origen"])
    a["origen"] = pd.to_datetime(a["origen"])
    d = a.merge(p[["origen", "h", "IdEstablecimiento", "yhat"]], on=["origen", "h", "IdEstablecimiento"],
                how="inner", validate="1:1")
    n_todo = len(d)
    d = d.dropna(subset=["y", "pred", "yhat", "base_dow"])
    print(f"pares con Prophet: {n_todo:,}; con los 3 métodos y dato real: {len(d):,}; "
          f"Prophet negativo: {(d['yhat'] < 0).sum()} pares")

    tramos = {"Todos los días": d, "Días peak (> P90)": d[d["peak"]],
              "Horizonte +1 a +7": d[d["h"] <= 7], "Horizonte +8 a +14": d[d["h"] >= 8]}
    for tp in ["Hospital", "SAR", "SAPU"]:
        tramos[f"Tipo: {tp}"] = d[d["tipo"] == tp]
    red = d.groupby(["origen", "h"])[["y", *METODOS]].sum().reset_index()
    filas = []
    for nombre, t in tramos.items():
        for col, met in METODOS.items():
            filas.append({"tramo": nombre, "metodo": met, "n": len(t), "WAPE_%": round(wape(t, col), 2),
                          "sesgo_%": round(sesgo(t, col), 2)})
    for col, met in METODOS.items():
        filas.append({"tramo": "Gran Concepción sumado", "metodo": met, "n": len(red),
                      "WAPE_%": round(wape(red, col), 2), "sesgo_%": round(sesgo(red, col), 2)})
    comp = pd.DataFrame(filas)
    comp.to_csv(sal / "comparacion.csv", index=False)

    por_centro = d.groupby("IdEstablecimiento").apply(
        lambda g: pd.Series({"GRU": wape(g, "pred"), "Prophet": wape(g, "yhat")}), include_groups=False)
    gana_gru = int((por_centro["GRU"] < por_centro["Prophet"]).sum())
    por_mes = d.groupby(d["fecha"].dt.to_period("M")).apply(
        lambda g: pd.Series({"GRU": wape(g, "pred"), "Prophet": wape(g, "yhat")}), include_groups=False).round(1)

    tabla = comp.pivot(index="tramo", columns="metodo", values="WAPE_%").reindex(
        [*tramos, "Gran Concepción sumado"])[list(METODOS.values())]
    md = ["# Prophet vs GRU: validación 01-01-2025 → 05-07-2026", "",
          "Generado por `evaluar.py`. Solo hechos; la interpretación es del grupo.", "",
          "## Cómo se comparó", "",
          "- **GRU final (modelo A):** aprende hasta el 31-12-2024 y queda fija; en cada origen lee los 112 días anteriores "
          "(predicciones del tablero, `predicciones_capa1.parquet`, etiqueta A).",
          "- **Prophet:** el del anexo F (multiplicativo, estacionalidad anual de orden 10 y semanal, un efecto por feriado, "
          "la señal de régimen como regresor, `changepoint_range` 0,95), **uno por centro y reentrenado en cada origen** con "
          "todos los días desde 2017 hasta el origen. En los 14 días futuros, la señal de régimen vale lo último conocido.",
          "- **Mismos pares:** origen × centro × día +1…+14 donde hay dato real y los 3 métodos tienen pronóstico "
          f"({len(d):,} pares). El test reservado no se usa.",
          "- **WAPE** = Σ|pronóstico − real| / Σ real. **Sesgo** = Σ(pronóstico − real) / Σ real.", "",
          "## WAPE (%)", "", tabla_md(tabla), "",
          f"- La GRU tiene menos error que Prophet en **{gana_gru} de {len(por_centro)} centros**.",
          f"- Prophet dio pronósticos negativos en {(d['yhat'] < 0).sum()} pares (no se recortaron).", "",
          "## Sesgo (%)", "",
          comp.pivot(index="tramo", columns="metodo", values="sesgo_%").reindex(
              [*tramos, "Gran Concepción sumado"])[list(METODOS.values())].pipe(tabla_md), "",
          "## WAPE por mes (%)", "", tabla_md(por_mes), "",
          "**Interpretación (grupo):** _pendiente_", ""]
    (sal / "resultados.md").write_text("\n".join(md), encoding="utf-8")
    print(tabla.to_string())
    print(f"GRU gana en {gana_gru} de {len(por_centro)} centros")


if __name__ == "__main__":
    main(prueba="--prueba" in sys.argv)
