"""Arma las entradas de Prophet (entradas/*.parquet) con el código del tablero, sin cambiarlo.

- y.parquet: atenciones diarias por centro (causa 1), hasta el 05-07-2026; nada del test.
- regresores.parquet: señal de régimen en log (0 = normal; vacío -> 0), como el anexo F.
- feriados.parquet: un efecto por feriado (comun.calendario_feriados, holidays 0.109).
- filas_A.parquet: las filas de validación de la GRU A (origen, h, centro, y, pred, base_dow, peak), para comparar
  exactamente en los mismos pares.

  python preparar.py        (desde notas/prophet_vs_gru/, ~30 s)
"""
import sys

sys.dont_write_bytecode = True                          # no deja __pycache__ en tablero_jefatura
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
# En notas/ el tablero está en ../tablero_jefatura; en el repo (Repo GH/prophet_vs_gru/), en ../tablero
TABLERO = AQUI.parent / "tablero_jefatura" if (AQUI.parent / "tablero_jefatura").exists() else AQUI.parent / "tablero"
sys.path.insert(0, str(TABLERO))
import comun as C  # noqa: E402
import gru  # noqa: E402

ENTRADAS = AQUI / "entradas"


def main():
    assert not C.incluir_test(), "no se usa el test"
    ENTRADAS.mkdir(exist_ok=True)
    info, Y_total, Y_resp, senal, cal = gru.cargar_todo()
    assert Y_total.index.max() <= pd.Timestamp("2026-07-05")
    Y_total.columns = Y_total.columns.astype(str)
    Y_total.to_parquet(ENTRADAS / "y.parquet")
    reg = pd.DataFrame({"log_nivel28": np.log(senal["nivel28"]), "log_resp28": np.log(senal["resp28"])}).fillna(0.0)
    reg.index.name = "ds"
    reg.to_parquet(ENTRADAS / "regresores.parquet")
    fer = (cal.loc[cal["feriado"] == 1, ["nombre_feriado"]].rename_axis("ds").reset_index()
           .rename(columns={"nombre_feriado": "holiday"}))
    fer.to_parquet(ENTRADAS / "feriados.parquet")
    p = pd.read_parquet(TABLERO / "salidas/predicciones_capa1.parquet")
    a = p[(p["etiqueta"] == "A") & (p["serie"] == "total")][
        ["origen", "h", "fecha", "IdEstablecimiento", "tipo", "y", "nivel", "pred", "base_dow", "peak"]].copy()
    a["IdEstablecimiento"] = a["IdEstablecimiento"].astype(str)
    a.to_parquet(ENTRADAS / "filas_A.parquet", index=False)
    print(f"y: {Y_total.shape} hasta {Y_total.index.max().date()} · regresores {reg.shape} · feriados {len(fer)} · "
          f"filas A {len(a):,} ({a['origen'].nunique()} orígenes, {a['IdEstablecimiento'].nunique()} centros)")


if __name__ == "__main__":
    main()
