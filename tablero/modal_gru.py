"""Entrena la GRU final en Modal (GPU en la nube). Ver GRU_final.md para qué se entrena y por qué.

45 entrenamientos (cada uno = un corte con una semilla), hasta 10 GPU L4 a la vez:
  1. verificar      V1 × 5 semillas: debe dar lo mismo que el notebook (si no, se detiene).
  2. practica_y_A   P2019…P2024 y A × 5 semillas (parada temprana; se guarda la mejor época).
  3. final          B × 5 semillas, con épocas fijas = mediana de la mejor época de A, con el 100 % de los datos.
Aparte (opción 1, «qué pacientes vienen»):
  respiratorio     A y B × 5 semillas para el respiratorio 0–4, el de 65+ y «de riesgo» (0–4 + 65+) (misma GRU,
                   mismos ajustes; 30 tareas; las ya guardadas en el volumen se saltan).
                   Quedan en el volumen en gru_resp_0_4/, gru_resp_65/ y gru_resp_riesgo/.
  respiratorio_practica  P2019…P2024 × 5 semillas para las 3 series respiratorias (90 tareas, parada temprana).
                   Solo sirven para la banda P10–P90 del respiratorio en los cortes de validación del dashboard.
Test reservado (decisión del 2026-12-03, se mira UNA sola vez):
  test             T × 5 semillas: el mismo modelo B (mismas semillas y épocas fijas) con los datos hasta el
                   27-09-2026 cargados; pronostica cada día del 05-07 al 13-09 (+1..+14) sin reentrenar.
                   Queda en gru/T/. Verificar luego que su origen 05-07 da lo mismo que B (capa1_pronostico.py --test).

Todo queda en el volumen «tablero-jefatura-gru» (carpeta gru/) y se descarga a salidas/gru/.
Si algo se corta, al volver a correr se saltan las tareas ya guardadas.

Comandos (desde esta carpeta, Git Bash, con PYTHONIOENCODING=utf-8):
  modal run modal_gru.py --prueba                  # P2024, 1 semilla, 2 épocas (~3 min, centavos)
  modal run --detach modal_gru.py                  # todo; sigue en la nube aunque se cierre el PC
  modal run modal_gru.py --etapa descargar         # baja lo que haya en el volumen a salidas/gru/
  modal run modal_gru.py --etapa verificar         # (o practica_y_A, final) una etapa sola
  modal run --detach modal_gru.py --etapa respiratorio   # opción 1 (~10 min)
  modal run --detach modal_gru.py --etapa respiratorio_practica   # banda respiratoria en validación (~15 min)
  modal run modal_gru.py --etapa test             # test reservado, una sola vez (~5 min)
"""
import json
import statistics
from pathlib import Path

import modal

VOLUMEN = "tablero-jefatura-gru"
SEMILLAS = [42, 43, 44, 45, 46]  # = comun.SEMILLAS (se repiten aquí para no importar comun en el PC al lanzar)
CORTES_PRACTICA_Y_A = [f"P{a}" for a in range(2019, 2025)] + ["A"]
OBJETIVOS_RESP = ["resp_0_4", "resp_65", "resp_riesgo"]
CARPETAS = ["gru"] + [f"gru_{o}" for o in OBJETIVOS_RESP]

if modal.is_local():
    AQUI = Path(__file__).resolve().parent
    REPO = AQUI.parent if (AQUI.parent / "data/processed").exists() else AQUI.parents[1] / "Repo GH"
    LOCAL_DIARIO = REPO / "data/processed/urgencias_gc_diario_2017_2026.parquet"
    LOCAL_PARAMS = REPO / "resultados/modelos/gru_parametros.json"
    LOCAL_PRED_NB = REPO / "resultados/modelos/predicciones_gru_final.parquet"
    LOCAL_SALIDAS = AQUI / "salidas"
else:
    LOCAL_DIARIO = LOCAL_PARAMS = LOCAL_PRED_NB = LOCAL_SALIDAS = Path("/no-usado")

imagen = (
    modal.Image.debian_slim(python_version="3.12")
    # mismas versiones que en el PC (torch de PyPI en Linux ya trae CUDA)
    .pip_install("torch==2.13.0", "pandas==3.0.2", "numpy==2.4.4", "pyarrow==25.0.1", "holidays==0.109")
    .env({"TABLERO_RUTA_DIARIO": "/datos/urgencias_gc_diario_2017_2026.parquet",
          "TABLERO_PARAMS_GRU": "/datos/gru_parametros.json",
          "TABLERO_PRED_NOTEBOOK": "/datos/predicciones_gru_final.parquet",
          "TABLERO_SALIDAS": "/salidas",
          "CUBLAS_WORKSPACE_CONFIG": ":4096:8", "PYTHONIOENCODING": "utf-8"})
    # los archivos locales van al final de la imagen
    .add_local_file(LOCAL_DIARIO, "/datos/urgencias_gc_diario_2017_2026.parquet")
    .add_local_file(LOCAL_PARAMS, "/datos/gru_parametros.json")
    .add_local_file(LOCAL_PRED_NB, "/datos/predicciones_gru_final.parquet")
    .add_local_python_source("comun", "gru")
)
app = modal.App("tablero-jefatura-gru", image=imagen)
vol = modal.Volume.from_name(VOLUMEN, create_if_missing=True)


@app.function(gpu="L4", volumes={"/salidas": vol}, timeout=2 * 3600, max_containers=10, retries=1, memory=8192)
def entrenar_tarea(etiqueta: str, semilla: int, epocas_fijas: int | None = None, max_epocas: int = 30,
                   carpeta: str | None = None, objetivo: str = "total", incluir_test: bool = False):
    """Un corte con una semilla para un objetivo. Si ya está en el volumen, lo devuelve sin entrenar."""
    import os

    if incluir_test:  # modo test: comun lo lee al cargar; gru separa su caché por modo
        os.environ["TABLERO_INCLUIR_TEST"] = "1"
    else:
        os.environ.pop("TABLERO_INCLUIR_TEST", None)
    import gru

    carpeta = carpeta or gru.carpeta_gru(objetivo)
    vol.reload()
    ruta = Path("/salidas") / carpeta / etiqueta / f"semilla_{semilla}.parquet"
    ruta_info = ruta.with_suffix(".json")
    if not (ruta.exists() and ruta_info.exists()):
        pred, info = gru.correr_tarea(etiqueta, semilla, epocas_fijas=epocas_fijas, max_epocas=max_epocas,
                                      dispositivo="cuda", objetivo=objetivo)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        pred.to_parquet(ruta, index=False)
        ruta_info.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
        vol.commit()
        print(f"{objetivo} {etiqueta} semilla {semilla}: mejor época {info['mejor_epoca']}, {info['segundos']} s, {info['gpu']}")
    return json.loads(ruta_info.read_text(encoding="utf-8"))


def _leer_corte(etiqueta, carpeta="gru"):
    import gru
    import pandas as pd

    partes = [pd.read_parquet(Path("/salidas") / carpeta / etiqueta / f"semilla_{s}.parquet") for s in SEMILLAS]
    return gru.promediar(partes)


@app.function(volumes={"/salidas": vol}, timeout=6 * 3600, memory=4096)
def orquestar(etapa: str = "todo", prueba: bool = False):
    """Corre en la nube (no en el PC): lanza las tareas en orden y deja un resumen en el volumen."""
    import comun as C
    import gru

    vol.reload()
    ruta_resumen = Path("/salidas/gru/resumen.json")
    resumen = json.loads(ruta_resumen.read_text(encoding="utf-8")) if ruta_resumen.exists() else {}

    def guardar():
        ruta_resumen.parent.mkdir(parents=True, exist_ok=True)
        ruta_resumen.write_text(json.dumps(resumen, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        vol.commit()

    if prueba:
        info = list(entrenar_tarea.starmap([("P2024", 42, None, 2, "prueba")]))[0]
        return {"prueba": {k: v for k, v in info.items() if k != "historial_L1"}}

    if etapa in ("todo", "verificar"):
        list(entrenar_tarea.starmap([("V1", s) for s in SEMILLAS]))
        vol.reload()
        resumen["verificacion_V1"] = gru.comparar_con_notebook(_leer_corte("V1"))
        guardar()
        print("Verificación V1:", resumen["verificacion_V1"])
        if not resumen["verificacion_V1"]["ok"]:
            raise RuntimeError("gru.py no reproduce la GRU final del notebook: se detiene antes de gastar más")

    if etapa in ("todo", "practica_y_A"):
        infos = list(entrenar_tarea.starmap([(e, s) for e in CORTES_PRACTICA_Y_A for s in SEMILLAS]))
        vol.reload()
        resumen["mejor_epoca"] = {e: [i["mejor_epoca"] for i in infos if i["etiqueta"] == e] for e in CORTES_PRACTICA_Y_A}
        resumen["WAPE_%"] = {}
        for e in CORTES_PRACTICA_Y_A:
            m = gru.con_real(_leer_corte(e)).dropna(subset=["y"])
            resumen["WAPE_%"][e] = round(C.wape(m["y"], m["pred"]), 3)
        guardar()
        print("WAPE por corte:", resumen["WAPE_%"], "| mejor época:", resumen["mejor_epoca"])

    if etapa == "respiratorio":
        tareas = [("A", s, None, 30, None, o) for o in OBJETIVOS_RESP for s in SEMILLAS]
        infos = list(entrenar_tarea.starmap(tareas))
        vol.reload()
        resumen_resp = {}
        tareas_b = []
        for o in OBJETIVOS_RESP:
            epocas_a = [i["mejor_epoca"] for i in infos if i.get("serie") == o]
            epocas_b = int(round(statistics.median(epocas_a)))
            m = gru.con_real(_leer_corte("A", gru.carpeta_gru(o)), o).dropna(subset=["y"])
            resumen_resp[o] = {"WAPE_A_%": round(C.wape(m["y"], m["pred"]), 3), "mejores_epocas_A": epocas_a,
                               "B_epocas_fijas": epocas_b}
            tareas_b += [("B", s, epocas_b, 30, None, o) for s in SEMILLAS]
        list(entrenar_tarea.starmap(tareas_b))
        resumen["respiratorio"] = resumen_resp
        guardar()
        print("Respiratorio:", resumen_resp)
        return resumen

    if etapa == "respiratorio_practica":
        practica = [e for e in CORTES_PRACTICA_Y_A if e != "A"]
        infos = list(entrenar_tarea.starmap([(e, s, None, 30, None, o) for o in OBJETIVOS_RESP
                                             for e in practica for s in SEMILLAS]))
        resumen["respiratorio_practica"] = {o: {e: [i["mejor_epoca"] for i in infos
                                                    if i.get("serie") == o and i["etiqueta"] == e] for e in practica}
                                            for o in OBJETIVOS_RESP}
        guardar()
        print("Respiratorio práctica, mejores épocas:", resumen["respiratorio_practica"])
        return resumen

    if etapa == "test":
        vol.reload()
        epocas_a = [json.loads((Path("/salidas/gru/A") / f"semilla_{s}.json").read_text(encoding="utf-8"))["mejor_epoca"]
                    for s in SEMILLAS]
        epocas_b = int(round(statistics.median(epocas_a)))
        epocas_guardadas = {json.loads((Path("/salidas/gru/B") / f"semilla_{s}.json").read_text(encoding="utf-8"))["mejor_epoca"]
                            for s in SEMILLAS}
        assert epocas_guardadas == {epocas_b}, f"B se entrenó con {epocas_guardadas} épocas, no {epocas_b}"
        infos = list(entrenar_tarea.starmap([("T", s, epocas_b, 30, None, "total", True) for s in SEMILLAS]))
        resumen["test"] = {"epocas_fijas": epocas_b, "segundos_por_semilla": [i["segundos"] for i in infos],
                           "muestras_ajuste": [i["muestras_ajuste"] for i in infos], "gpu": infos[0]["gpu"]}
        guardar()
        print("Test:", resumen["test"])
        return resumen

    if etapa in ("todo", "final"):
        vol.reload()
        epocas_a = [json.loads((Path("/salidas/gru/A") / f"semilla_{s}.json").read_text(encoding="utf-8"))["mejor_epoca"]
                    for s in SEMILLAS]
        epocas_b = int(round(statistics.median(epocas_a)))
        resumen["B_epocas_fijas"] = {"mejores_epocas_A": epocas_a, "mediana": epocas_b}
        list(entrenar_tarea.starmap([("B", s, epocas_b) for s in SEMILLAS]))
        guardar()
        print(f"Modelo B: {epocas_b} épocas fijas (mejores épocas de A: {epocas_a})")
    return resumen


def descargar():
    """Baja del volumen a salidas/ lo que falte en el PC."""
    nuevos = 0
    entradas = []
    for carpeta in CARPETAS:
        try:
            entradas += vol.listdir(carpeta, recursive=True)
        except Exception:  # la carpeta todavía no existe en el volumen
            pass
    for entrada in entradas:
        if entrada.type != modal.volume.FileEntryType.FILE:
            continue
        destino = LOCAL_SALIDAS / entrada.path
        if destino.exists() and not entrada.path.endswith("resumen.json"):
            continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        with open(destino, "wb") as f:
            for trozo in vol.read_file(entrada.path):
                f.write(trozo)
        nuevos += 1
    print(f"Descargados {nuevos} archivos a {LOCAL_SALIDAS} ({', '.join(CARPETAS)})")


@app.local_entrypoint()
def main(etapa: str = "todo", prueba: bool = False):
    etapas = ("todo", "verificar", "practica_y_A", "final", "respiratorio", "respiratorio_practica", "test", "descargar")
    if etapa not in etapas:
        raise SystemExit(f"--etapa debe ser una de {etapas}")
    if etapa != "descargar":
        resumen = orquestar.remote(etapa, prueba)
        print(json.dumps(resumen, indent=2, ensure_ascii=False, default=str))
    if not prueba:
        descargar()
