"""Prophet reentrenado en cada origen de la validación de la GRU A, en paralelo en Modal (CPU).

App propia (`prophet-vs-gru`), sin volumen: cada tarea devuelve sus pronósticos y el PC los junta.
No toca el tablero ni el test: las entradas vienen de preparar.py (datos hasta el 05-07-2026).

  modal run modal_prophet.py --prueba      # 6 tareas, ~1 min: comprueba la imagen
  modal run modal_prophet.py               # todo: 551 orígenes × 26 centros (~14 300 ajustes)
"""
import io
import time
from pathlib import Path

import modal

AQUI = Path(__file__).resolve().parent

imagen = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("prophet==1.5.0", "cmdstanpy==1.3.2", "pandas==3.0.2", "numpy==2.4.4", "pyarrow==25.0.1")
    .add_local_dir(AQUI / "entradas", "/entradas")
    .add_local_file(AQUI / "prophet_core.py", "/app/prophet_core.py")
)
app = modal.App("prophet-vs-gru", image=imagen)


@app.function(cpu=1.0, memory=2048, timeout=3600, max_containers=100, retries=1)
def trabajar(centro: str, origenes: list) -> bytes:
    import sys

    sys.path.insert(0, "/app")
    import pandas as pd
    from prophet_core import ajustar_y_pronosticar

    y = pd.read_parquet("/entradas/y.parquet", columns=[centro])[centro]
    reg = pd.read_parquet("/entradas/regresores.parquet")
    fer = pd.read_parquet("/entradas/feriados.parquet")
    partes = [ajustar_y_pronosticar(y, reg, fer, o).assign(IdEstablecimiento=centro) for o in origenes]
    buf = io.BytesIO()
    pd.concat(partes, ignore_index=True).to_parquet(buf, index=False)
    return buf.getvalue()


@app.local_entrypoint()
def main(prueba: bool = False, trozo: int = 8):
    import pandas as pd

    filas = pd.read_parquet(AQUI / "entradas" / "filas_A.parquet")
    tareas = []
    for centro, g in filas.groupby("IdEstablecimiento"):
        origenes = [str(pd.Timestamp(o).date()) for o in sorted(g["origen"].unique())]
        for k in range(0, len(origenes), trozo):
            tareas.append((centro, origenes[k:k + trozo]))
    if prueba:
        tareas = [t for t in tareas if t[0] == "18-100"][:1] + tareas[::300][:5]
    destino = AQUI / "salidas" / ("prueba" if prueba else "")
    destino.mkdir(parents=True, exist_ok=True)
    print(f"{len(tareas)} tareas ({sum(len(t[1]) for t in tareas):,} ajustes)", flush=True)
    t0, partes = time.time(), []
    for b in trabajar.starmap(tareas, order_outputs=False):
        partes.append(pd.read_parquet(io.BytesIO(b)))
        if len(partes) % 100 == 0 or len(partes) == len(tareas):
            print(f"  {len(partes)}/{len(tareas)} tareas · {time.time() - t0:.0f} s", flush=True)
    out = (pd.concat(partes, ignore_index=True).drop_duplicates(["IdEstablecimiento", "origen", "h"])
           .sort_values(["IdEstablecimiento", "origen", "h"]))
    out.to_parquet(destino / "predicciones_prophet.parquet", index=False)
    print(f"Escrito {destino / 'predicciones_prophet.parquet'}: {len(out):,} filas en {time.time() - t0:.0f} s")
