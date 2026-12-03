# La GRU final, explicada simple

Decisiones del 2026-12-02. El modelo del tablero es la **GRU final** de `Repo GH/Modelado_Diario.ipynb` (sección 10b), **solo para el total de atenciones**. El ensamble 0,75 GRU + 0,25 XGBoost queda como opción en un anexo.

## 1. Qué es una GRU

Imagina a una asistente que lee el libro de registro de la urgencia, **un día a la vez**, de los últimos **112 días**.

```
  últimos 112 días                         libreta              próximos 14 días
 ┌───┬───┬───┬─────┬───┐   LECTORA     ┌──────────────┐   ESCRITORA   ┌───┬───┬─────┬───┐
 │d1 │d2 │d3 │ ... │t  │ ─────────────▶ │ 128 notas ×2 │ ─────────────▶ │+1 │+2 │ ... │+14│
 └───┴───┴───┴─────┴───┘  (GRU 2 capas)  └──────────────┘  (2ª GRU)     └───┴───┴─────┴───┘
   8 datos por día                       + tipo de centro    + calendario y año pasado
                                         + huella del centro   de cada día futuro
```

- **La lectora (codificador)** es una GRU de 2 capas con 128 unidades. Cada día anota lo importante en su libreta. Tiene dos **compuertas**:
  - la **de actualización** decide cuánto de lo anotado se guarda y cuánto se borra;
  - la **de reinicio** decide cuánto del pasado se mira al leer el día nuevo.
  
  Gracias a ellas puede recordar, por ejemplo, que lo respiratorio viene subiendo hace 3 semanas.
- **La escritora (decodificador)** es una segunda GRU que recorre los 14 días que vienen. Para cada día junta la libreta con lo que ya se sabe de ese día (calendario y el año pasado) y entrega un número.
- **Qué entrega:** para cada día, cuánto se aleja del nivel normal del centro, en la escala `log((y+1)/(nivel+1))`. Después se pasa a pacientes con `(nivel+1)·e^pred − 1`.

**Qué lee de cada día del pasado (8 datos):**
- atenciones ÷ nivel de 28 días del centro;
- si ese día no hubo reporte;
- cuota respiratoria de 7 días;
- las 2 señales de régimen (nivel y respiratorio del Gran Concepción);
- día de la semana (2 números);
- feriado.

**Qué sabe de cada día futuro (12 datos):**
- día de la semana;
- época del año (4 números);
- feriado, víspera de feriado y día después;
- ese mismo día el año pasado;
- la media de 7 días de hace 1 y 2 años.

**Quién es el centro:**
- tipo (Hospital, SAR o SAPU);
- una **huella** de 8 números que la red aprende sola.

**Cómo aprende:**
- **Pérdida:** Huber con δ = 0,1, que se comporta como el error absoluto.
- **Optimizador:** AdamW, con lr 0,00042 y weight decay 0,000016.
- **Dropout y lotes:** dropout 0,058, lotes de 512 muestras.
- **De dónde salió:** Optuna eligió estos ajustes en 28 ensayos sobre los bloques 1–6 del notebook. Ninguno de los 5 insumos extra (edades, respiratorio diario, Prophet, calendario escolar, embedding solo) mejoró la versión base.

## 2. Por qué 5 semillas

Antes de aprender, la red parte **adivinando al azar** y ve los ejemplos en un orden al azar. Según cómo salga ese azar, termina como un alumno un poco distinto.

- La **semilla** es el número del dado: con la misma semilla sale el mismo alumno, así que los resultados se pueden repetir.
- Se entrenan **5 alumnos** (semillas 42 a 46) y se **promedia** lo que dicen. Es como pedirle a 5 personas que adivinen cuántos dulces hay en un frasco: el promedio le pega más que una sola persona.

## 3. Qué se entrena y entre qué fechas

| Modelo | Aprende con | Pronostica (sin haberlo visto) | Para qué |
|---|---|---|---|
| **Práctica P2019 … P2024** | 01-02-2018 → 31-12 del año anterior | ese año completo | Calibrar la alerta con muchos años (sección 5) |
| **A** | 01-02-2018 → 31-12-2024 | 01-01-2025 → 05-07-2026 (**validación**) | Saber, sin trampa, cuánto se equivoca la receta |
| **B** | 01-02-2018 → 05-07-2026 (**todo**) | 06-07 → 19-07-2026 (pronóstico vigente) | **Es el modelo del dashboard** |
| V1 | 01-02-2018 → 07-07-2024 | 08-07 → 06-10-2024 | Solo comprobar que el código copiado da lo mismo que el notebook |

**Test reservado: 06-07-2026 → 27-09-2026.** Se usa una sola vez, al final, para medir el modelo B. Nada de este trabajo mira esos valores reales.

- Cada modelo × 5 semillas da **45 entrenamientos**.
- **Origen** es el último día conocido. Cada día del tramo es un origen que pronostica +1 … +14.
- Ningún modelo se reentrena dentro de su tramo, pero cada día lee los últimos 112 días. Equivale a **reentrenar una vez al año**.

### Por qué A y B, si en el dashboard va uno solo

Es como una **receta de torta**:
- **A prueba la receta:** aprende hasta 2024 y se le pregunta por 2025–2026, que no conoce. Así sale su error real.
- **B es la torta de verdad:** usa la misma receta, pero con **todos** los datos. Es el que se usa.

Si solo existiera B, su error en 2025–2026 saldría falso (muy chico), porque ya vio esos días. Sería como corregir una prueba cuando el alumno tenía las respuestas.

### Parada temprana y épocas

- Una **época** es una vuelta completa por los datos de estudio. Con pocas vueltas la red aprende poco; con demasiadas, se aprende los días de memoria.
- **Práctica, A y V1:** se apartan las últimas 8 semanas como «prueba de práctica». Si en 4 vueltas seguidas no mejora, para y se queda con su mejor vuelta. Máximo 30 vueltas.
- **B:** estudia todo, incluidas esas 8 semanas, durante un número fijo de vueltas: **la mediana de la mejor vuelta de las 5 semillas de A**.

## 4. Error esperado

- El notebook midió 10,71 % de WAPE reentrenando cada 3 meses.
- A no se reentrena en 18 meses, así que su error puede salir algo mayor. Los dos números se informan, con su esquema.

## 5. La alerta (capa 2): fórmulas

Se calcula para el total y con el pronóstico de 1 día antes (h = 1).

1. **Error de cada centro c el día d:**
   ```
   r(c,d) = ln( (real + 1) / (pronóstico + 1) )
   ```
   - `r = +0,10` significa que llegó alrededor de un 10 % más de lo esperado.
   - Se usa el logaritmo para que el error quede en proporción al tamaño del centro.
2. **Rango normal del año k para el tipo de centro T:**
   - Se toman los percentiles de los `r` de los **años anteriores a k**, de ese tipo y **solo de días normales** según la señal de régimen. Así la pandemia y ómicron quedan fuera.
   - Hay 3 anchos posibles: P80 (percentiles 10 y 90), P90 (5 y 95) y P95 (2,5 y 97,5).
   - En pacientes, el rango va de `(pronóstico+1)·e^q_bajo − 1` a `(pronóstico+1)·e^q_alto − 1`.
   - 2019 no tiene año anterior. La validación (2025–2026) usa 2019–2024.
3. **Marca de cada centro:** «sobre» si `r > q_alto`, «bajo» si `r < q_bajo`.
4. **Alerta de red el día d:** al menos **N centros** con la misma marca en **cada uno** de los últimos **D días**.
5. **Calibración con 2020–2024:**
   - Para cada día de origen d se mide el sesgo del pronóstico de los 7 días siguientes, sumando el Gran Concepción:
     ```
     S(d) = 100 · (Σ pronóstico − Σ real) / Σ real
     puntaje = [S̄ sin alerta − S̄ tras «sobre»] + [S̄ tras «bajo» − S̄ sin alerta]
     ```
   - Una buena alerta «sobre» avisa justo antes de que el pronóstico se quede corto. Una buena «bajo», antes de que se pase.
   - Se prueban N de 2 a 6, D de 1 a 3 y los 3 anchos: 45 combinaciones.
   - Gana el mayor puntaje entre las que suenan entre el 1 % y el 10 % de los días. Si hay empate, gana la que suena menos.
   - También se informa el puntaje solo con días normales, para ver si la pandemia decidió la elección.
6. **Confirmación con el modelo A (2025–2026)**, sin cambiar nada.

La alerta no busca «detectar el invierno»: el pronóstico ya lo espera en su fecha. Busca lo que el pronóstico **no esperaba**: un invierno adelantado o más fuerte, un brote o una caída brusca.

## 6. Cómo se corre

Desde `notas/tablero_jefatura/`, en Git Bash, con `export PYTHONIOENCODING=utf-8`.

**Opción Modal** (GPU en la nube, unos 15 min y unos 1–2 USD):
```
modal run modal_gru.py --prueba             # 1 entrenamiento corto, para probar (~3 min)
modal run --detach modal_gru.py             # verificar → práctica y A → B; sigue aunque se cierre el PC
modal run modal_gru.py --etapa descargar    # si se cerró el PC: baja los resultados a salidas/gru/
```

**Opción PC** (RTX 3050, unos 60–90 min):
```
python gru.py --todo
```

**Después, en los dos casos:**
```
python capa1_pronostico.py     # ~10 min la primera vez (XGBoost del anexo)
python capa2_alerta.py         # ~2 min
```

- Ambas opciones guardan en `salidas/gru/<modelo>/semilla_<s>.parquet`. Si algo se corta, al volver a correr se salta lo que ya existe.
- La etapa de verificación se detiene si V1 no reproduce el notebook: diferencia de WAPE mayor a 0,15 puntos, o diferencia mediana por fila mayor a 3 %. Con una GPU distinta los decimales pueden variar un poco; sobre 1 % por fila aparece un aviso.
