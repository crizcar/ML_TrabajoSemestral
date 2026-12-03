# Guion de la demo (~2 min, después de la lámina 13)

## Antes de presentar

1. Abrir una terminal en `Repo GH/dashboard/` y correr `streamlit run app.py`.
2. Dejar la pestaña abierta en «La red hoy», con el corte **Vigente** cargado.
3. Si la red o el PC fallan, la lámina 13 tiene las mismas 4 vistas en capturas.

**Escenario:** el corte de validación del **03-03-2025**, el lunes antes del alza de marzo. Ese día el modelo A
no había visto nada de 2025.

Cifras verificadas en `notas/tablero_jefatura/dashboard/datos/` el 03-12-2026. Volver a mirarlas en el ensayo,
porque así las muestra el dashboard.

| Paso | Dónde | Qué hacer | Qué decir (hechos) |
|---|---|---|---|
| 1 | Barra lateral | «Día de corte» → **Validación** → fecha **03-03-2025** | «Volvemos al 3 de marzo de 2025: el modelo no ha visto nada de ese año.» |
| 2 | La red hoy | Mostrar la cifra «Próximos 7 días en la red» y el mapa | Esperaba **20.653** pacientes en 7 días, **+9 %** sobre el nivel de las 4 semanas anteriores (18.913). Llegaron 19.796. |
| 3 | Un centro | Elegir **Hospital Clínico Regional** | Los 14 días con su banda P10–P90: lo real cayó **dentro de la banda los 14 días**. |
| 4 | Alerta de red | Mirar el semáforo del total | La semana del 24-02 está **verde**. Según los datos, la alerta OMS recién se pone **amarilla la semana del 17-03**, dos semanas después de este corte. |
| 5 | Calendario | Señalar la semana 11 | Desde la semana 11 (mediados de marzo) el calendario marca semanas **de riesgo**. |

## Datos de respaldo

- **Validación, red sumada, 14 días desde el 03-03-2025:** error de la GRU 4,3 % contra 13,6 % del baseline
  «mismo día de la semana».
- La red subió 14 % frente a las dos semanas anteriores.
