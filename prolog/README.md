# Módulo Prolog — SmartPC

Este directorio concentra la base de conocimiento declarativa y las reglas de programación lógica en **SWI-Prolog** (`10.0.2`).

## Estructura

- `main.pl`: Punto de entrada único del módulo lógico (`smartpc_main`). Expone los predicados de smoke test (`smartpc_engine_status/1`, `smartpc_smoke_add/3`), compatibilidad (`evaluate_configuration/2`, `evaluate_configuration_json/3`, `evaluate_stdin_json/0`) y recomendación declarativa acotada (`recommend_configurations/2`, `recommend_configurations_json/3`, `recommend_stdin_json/0`).
- `rules/compatibility.pl`: Motor explicable de compatibilidad puro y sin estado global (`smartpc_compat`, 19 reglas evaluables/no evaluables + manejo de configuración vacía).
- `rules/recommendation.pl`: Motor declarativo puro de recomendación por presupuesto (`smartpc_recommend`) con poda por cota inferior en céntimos enteros, reutilización directa de `evaluate_configuration/2`, deduplicación y límite explícito de nodos y tiempo (Fase 5A).
- `facts/`: Reservado para hechos estáticos futuros si una fase posterior los requiere (en Fases 4A–5A **no** se usa estado global mutable ni `assertz`/`retract`).
- `queries/`: Reservado para consultas parametrizadas auxiliares.
- `tests/`: Pruebas unitarias en PLUnit con fixtures sintéticos completamente aislados:
  - `smoke_test.pl`: Verificación técnica mínima del runtime.
  - `compatibility_test.pl`: Reglas de compatibilidad, precedencia de 4 estados, separación de evidencia y protocolo JSON.
  - `recommendation_test.pl`: Requisitos de perfil, iGPU frente a GPU obligatoria, RAM por kits, presupuesto exacto y exceso de 0.01 PEN, truncamiento por nodos y catálogo insuficiente.

## Diseño puro y sin estado global (Fase 4A)

- **Cero predicados dinámicos (`assertz`/`retract`)**: toda evaluación recibe los componentes normalizados y la matriz genérica de chipset como términos inmutables (`dict`/listas) mediante `evaluate_configuration(Payload, Result)`. Esto elimina de raíz la contaminación entre solicitudes concurrentes o tras excepciones.
- **Mismo motor para Janus y subproceso**:
  - `JanusPrologEngine` invoca `smartpc_main:evaluate_configuration_json(InputJson, Timeout, OutputJson)` con enlace parametrizado y `call_with_time_limit/2`.
  - `SubprocessPrologEngine` invoca `smartpc_main:evaluate_stdin_json` pasando el JSON por `stdin` y leyendo el resultado por `stdout`, sin concatenar nunca datos externos en argumentos CLI ni en código Prolog.
- **Separación estricta entre conclusión lógica y calidad de evidencia**:
  - `logical_conclusion`: `COMPATIBLE | CONFLICTO | CONDICIONAL | INDETERMINADO | NO_EVALUABLE`.
  - `evidence_quality`: `COMERCIAL_POR_VERIFICAR | MATRIZ_GENERICA_CHIPSET | CERTIFICADA | INSUFICIENTE`.
  - `status` (y `overall_status`): `INCOMPATIBLE > POR_VERIFICAR > CONDICIONAL > VERIFICADA`.
  - Las fichas comerciales (`CATALOG_TECH_*`, `certified = false`) y la matriz genérica `compatibilidad_cpu_chipset` **nunca** producen `VERIFICADA`.

## Reglas implementadas (19 reglas)

| Código | Roles | Clasificación con el lote real 1 |
| :--- | :--- | :--- |
| `CPU_BOARD_SOCKET` | `CPU`, `PLACA` | Evaluable (evidencia comercial -> tope `POR_VERIFICAR`; conflicto -> `INCOMPATIBLE`) |
| `CPU_BOARD_CHIPSET_MATRIX` | `CPU`, `PLACA` | Evaluable contra `compatibilidad_cpu_chipset` (`CONDICIONAL` si `requiere_actualizacion=true`, si no `POR_VERIFICAR`) |
| `CPU_BOARD_EXACT_BIOS` | `CPU`, `PLACA` | `NO_EVALUABLE` sin tablas certificadas activas de revisión/BIOS/QVL |
| `RAM_BOARD_TYPE` | `RAM`, `PLACA` | Evaluable |
| `RAM_CPU_TYPE` | `RAM`, `CPU` | Evaluable (soporta CPUs duales `DDR4 / DDR5`) |
| `RAM_BOARD_CAPACITY` | `RAM`, `PLACA` | Evaluable (suma `capacity_gb * quantity`) |
| `RAM_BOARD_SLOTS` | `RAM`, `PLACA` | Evaluable (suma `modules * quantity`) |
| `RAM_BOARD_OC_SPEED` | `RAM`, `PLACA` | Evaluable si `memory_oc_mts` existe (5/11 placas); aviso `CONDICIONAL` si RAM supera OC |
| `STORAGE_BOARD_M2_SLOTS` | `ALMACENAMIENTO`, `PLACA` | Evaluable por bus normalizado (`M2`) |
| `STORAGE_BOARD_SATA_PORTS` | `ALMACENAMIENTO`, `PLACA` | Evaluable por bus normalizado (`SATA`) |
| `CASE_BOARD_FORM_FACTOR` | `GABINETE`, `PLACA` | Evaluable por tokens canónicos sin colisión `Micro-ATX` vs `ATX` |
| `CASE_GPU_LENGTH` | `GABINETE`, `GPU` | Evaluable (`length_mm <= gpu_max_length_mm`) |
| `CASE_PSU_LENGTH` | `GABINETE`, `FUENTE` | Evaluable (`length_mm <= psu_max_length_mm`) |
| `CASE_PSU_FORM_FACTOR` | `GABINETE`, `FUENTE` | `NO_EVALUABLE` en lote 1 (los 5 gabinetes carecen de `psu_form_factor`) |
| `PSU_GPU_RECOMMENDED_W` | `FUENTE`, `GPU` | Evaluable (`psu_continuous_w >= gpu_recommended_psu_w`) |
| `PSU_POWER_HEADROOM` | `FUENTE` + cargas | Evaluable solo con métricas completas y separadas (`cpu_max_w`, `gpu_board_w`, `board_estimated_w`, `component_power_w`); nunca sustituye faltantes ni mezcla TDP/base |
| `PSU_GPU_POWER_CONNECTORS` | `FUENTE`, `GPU` | `NO_EVALUABLE` en lote 1 (conectores solo en texto libre comercial) |
| `VIDEO_OUTPUT` | `CPU` (, `GPU`) | Evaluable (`CONDICIONAL` si `igpu=false` y sin GPU dedicada) |
| `CPU_COOLER_INCLUDED` | `CPU` | Evaluable (`CONDICIONAL` si `cooler_included=false`, indicando ausencia de coolers dedicados en catálogo) |

## Ejecución de pruebas PLUnit

Desde la raíz del repositorio:

```powershell
& "C:\Program Files\swipl\bin\swipl.exe" -q -s prolog\tests\smoke_test.pl -g "run_tests, halt"
& "C:\Program Files\swipl\bin\swipl.exe" -q -s prolog\tests\compatibility_test.pl -g "run_tests, halt"
```

O mediante el script integral del monorepo:

```powershell
.\scripts\test.ps1
```
