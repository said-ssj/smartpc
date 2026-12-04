# ADR 0004 — Semántica de Recomendación por Presupuesto, Restricciones Declarativas y Estadística Descriptiva (Fase 5A)

- **Estado**: Aceptado
- **Fecha**: 2026-12-03
- **Relacionado con**: ADR 0001, ADR 0002, ADR 0003, `docs/architecture/compatibility-engine.md`, `docs/logs/revision-3b-4c-y-preparacion-5.md`

---

## 1. Contexto

El esquema `smartpc` migrado en el lote 1 (Supabase `owigqwbyubyjctvikxga`) contiene 3 perfiles de asesoría activos (`EDICIÓN-DE-VIDEO`, `GAMING-CASUAL`, `PROGRAMACIÓN`) y 18 filas en `smartpc.reglas_presupuesto_perfil` (6 filas por perfil):

| Perfil (`codigo`) | `ram_minima_gb` | `requiere_gpu_dedicada` | `prioridad_cpu` / `prioridad_gpu` | Suma `porcentaje_min` | Suma `porcentaje_max` | Regla `ALMACENAMIENTO` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `EDICIÓN-DE-VIDEO` | `16` | `true` | `5` / `7` | `90.00%` | `130.00%` | **Ausente** |
| `GAMING-CASUAL` | `16` | `true` | `5` / `5` | `90.00%` | `130.00%` | **Ausente** |
| `PROGRAMACIÓN` | `16` | `false` | `10` / `5` | `100.00%` (`GPU` `obligatorio=false`) | `145.00%` | **Ausente** |

Al auditar además la referencia Java de RYA-Tech (`PcBuilderServiceImpl.recomendarConfiguracion`), se identificaron heurísticas incompatibles con los principios de SmartPC:
1. Forzaba GPU dedicada cuando el presupuesto era `>= 2800 PEN`, incluso en perfiles con `requiere_gpu_dedicada = false`.
2. Sustituía consumos faltantes con valores sintéticos (`65W` CPU, `150W` GPU, `70W` base) y seleccionaba componentes incompatibles cuando una lista filtrada quedaba vacía.
3. Permitía respuestas por encima del presupuesto del usuario y no leía `reglas_presupuesto_perfil`.
4. Ejecutaba un bucle cartesiano imperativo en Java en lugar de búsqueda declarativa con poda.

---

## 2. Decisiones adoptadas

### 2.1. Restricciones duras (factibilidad obligatoria)

Toda propuesta devuelta por `POST /api/v1/advisor/recommend` debe satisfacer estrictamente:

1. **Presupuesto exacto (`total <= presupuesto`)**:
   - No se admiten alternativas que excedan el presupuesto ni por `0.01 PEN`.
   - En Python el dinero se maneja exclusivamente con `Decimal` (2 decimales). Para el puente hacia SWI-Prolog se transportan importes exactos en **céntimos enteros** (`price_cents`, `budget_cents`), prohibiendo `float` para factibilidad o límites monetarios.
   - Toda propuesta seleccionada por Prolog es reevaluada con el servicio/motor real y sus precios se recalculan en servidor con `Decimal` antes de responder.
2. **Roles mínimos obligatorios**:
   - Los 6 roles `CPU`, `PLACA`, `RAM`, `ALMACENAMIENTO`, `FUENTE` y `GABINETE` son siempre obligatorios.
   - La ausencia de fila para `ALMACENAMIENTO` en `reglas_presupuesto_perfil` **nunca** autoriza omitir almacenamiento ni insertar una regla ficticia en base de datos.
3. **Regla de `GPU` y salida de vídeo**:
   - `GPU` es obligatoria si `perfil.requiere_gpu_dedicada = true` o si la fila `GPU` en `reglas_presupuesto_perfil` tiene `obligatorio = true`.
   - Cuando `perfil.requiere_gpu_dedicada = false` y la fila `GPU` tiene `obligatorio = false` (caso `PROGRAMACIÓN`), se permiten tanto configuraciones **sin GPU dedicada** (únicamente si la `CPU` declara explícitamente `igpu = true`, validado por la regla `VIDEO_OUTPUT` en SWI-Prolog) como configuraciones **con GPU dedicada** dentro del presupuesto. Nunca se fuerza GPU por cruzar un umbral arbitrario de presupuesto.
4. **RAM mínima conocida por kits**:
   - Debe cumplirse `ram_total_gb_known >= perfil.ram_minima_gb` respetando la semántica de kits de Fase 4B (`total_gb = kit_capacity_gb * quantity`, sin multiplicar por módulos).
   - Un producto RAM sin `capacity_gb` registrado **no** demuestra cumplimiento y no es elegible para satisfacer `ram_minima_gb`.
5. **Cero conflictos explícitos en SWI-Prolog**:
   - Cada propuesta candidata debe pasar `smartpc_compat:evaluate_configuration/2` sin ninguna regla en estado `INCOMPATIBLE` ni conclusión `CONFLICTO`.
   - Las propuestas basadas en el lote comercial actual permanecen en estado `POR_VERIFICAR` (o `CONDICIONAL` si aplican advertencias como actualización de BIOS o CPU sin disipador) y se etiquetan explícitamente como **propuesta por verificar**. Nunca se devuelven como `VERIFICADA` ni se ocultan condiciones como `CPU_COOLER_INCLUDED` (indicando expresamente que el costo de refrigeración adicional no está incluido).

### 2.2. Semántica de `obligatorio`, porcentajes y prioridades

- **`obligatorio` en `reglas_presupuesto_perfil`**: refuerza obligatoriedad de rol para los roles presentes en la tabla (en particular `GPU`); la ausencia de `ALMACENAMIENTO` se complementa con la regla estructural de completitud de PC y se reporta con estado `SIN_REGLA_CONFIGURADA`.
- **`porcentaje_min` / `porcentaje_max`**: se interpretan como **orientación explicable de reparto presupuestario**, no como filtro duro de descarte, dado que los máximos superan `100%` (`130%–145%`), los mínimos no suman `100%` en todos los perfiles y `ALMACENAMIENTO` carece de rango configurado. Para cada rol se informa el porcentaje real sobre el total y sobre el presupuesto, el estado (`DENTRO_DE_RANGO`, `POR_DEBAJO_DEL_MINIMO`, `POR_ENCIMA_DEL_MAXIMO`, `SIN_REGLA_CONFIGURADA`) y la desviación exacta en puntos porcentuales (`Decimal`).
- **`prioridad_cpu`, `prioridad_gpu` y `prioridad` por regla**: se usan únicamente como pesos de orientación del perfil para el criterio de ordenamiento determinista. **No representan benchmarks, FPS ni rendimiento medido.**

### 2.3. Búsqueda declarativa acotada y plazo global en Janus

- La búsqueda por restricciones con poda de cota inferior en céntimos enteros, compatibilidad incremental y límite explícito de nodos vive en **SWI-Prolog** (`prolog/rules/recommendation.pl`), sin predicados dinámicos (`assertz`/`retract`), reutilizando directamente `prolog/rules/compatibility.pl`.
- Se deduplican combinaciones por firma canónica `(product_id, role, quantity)` y se ordenan de forma determinista por:
  1. Menor número de reglas `CONDICIONAL` (menos salvedades técnicas pendientes).
  2. Menor penalización ponderada de desviación respecto a los rangos orientativos de `reglas_presupuesto_perfil` (calculada en puntos básicos enteros; `ALMACENAMIENTO` no penaliza al no tener regla).
  3. Menor presupuesto sin utilizar (`budget_cents - total_cents`, mayor aprovechamiento dentro del presupuesto sin excederlo).
  4. Desempate léxico estable por IDs canónicos.
- Este ordenamiento es un criterio transparente de alineación al perfil y al presupuesto; **no promete rendimiento superior ni óptimo global cuando existe truncamiento**.
- **Plazo global y bloqueo acotado en Janus**: `JanusPrologEngine` adquiere su `RLock` con `timeout=remaining` derivado de un reloj monotónico global (`time.monotonic()`), pasando únicamente el tiempo restante a `call_with_time_limit/2` y a cada reevaluación posterior. Si se agota el tiempo esperando el lock o ejecutando Prolog, responde con `PrologTimeoutError` (`504`).
- **Cobertura honesta**: toda respuesta reporta candidatos originales vs considerados, nodos explorados, truncamiento y motivo de parada (`EXHAUSTED`, `MAX_NODES_REACHED`, `TIME_LIMIT_REACHED`, `INSUFFICIENT_CATALOG`). Solo se afirma ausencia de solución en el dominio evaluado cuando `candidates_truncated = false` y `search_truncated = false`.

### 2.4. Estadísticas descriptivas con NumPy

- NumPy calcula únicamente estadísticas descriptivas reales (en `float64` finito, sin `NaN`/`Infinity`) sobre muestras claramente separadas:
  1. `catalog_price_stats_by_role`: población completa de productos activos por rol en `PEN`.
  2. `proposals_price_stats`: muestra de totales `PEN` de las propuestas devueltas.
- Se manejan explícitamente muestras vacías (`MUESTRA_VACIA`), singulares (`MUESTRA_SINGULAR`) y constantes (`MUESTRA_CONSTANTE`), reportando tamaño total, valores válidos, faltantes, unidad (`PEN`) y alcance. Las decisiones contractuales de dinero permanecen fuera de `float64`.

---

## 3. Consecuencias

- **Ventajas**: separación limpia entre preparación funcional (Python), búsqueda declarativa y compatibilidad (Prolog), persistencia/integridad de lectura (PostgreSQL + RLS) y análisis descriptivo (NumPy); respuestas reproducibles, explicables y sin falsas promesas de rendimiento o certificación.
- **Límites asumidos**: sin componentes fijados manualmente en 5A, sin guardado de propuestas ni usuarios (Fase 6), y sin coolers dedicados en el lote 1.
