# Registro de Intervención — Fase 5A: Recomendación Declarativa por Presupuesto y Análisis Descriptivo NumPy en Backend

- **Fecha**: 2026-12-03 (America/Lima)
- **Alcance ejecutado**: Exclusivamente backend de Fase 5A según `docs/prompts/antigravity-fase-05a-recomendacion-backend.md`. Sin Angular nuevo (pendiente Fase 5B), sin autenticación/guardado, sin benchmarks ficticios, sin escrituras sobre RYA (`rasudbiaxwyoojxxdutz`), sin DDL remoto, `db push`, `create_all`, commits ni despliegues.

---

## 1. Auditoría de perfiles reales, reglas y referencia Java RYA-Tech

- **Perfiles activos verificados en `smartpc.perfiles_asesoria` (paquete real y lectura SQL directa en `owigqwbyubyjctvikxga`)**:
  1. `EDICIÓN-DE-VIDEO` (`38c7f35e-3200-4e41-b8ed-b4b9f535dd60`, `ram_minima_gb = 16`, `requiere_gpu_dedicada = true`, `prioridad_cpu = 5`, `prioridad_gpu = 7`, 6 reglas, `ALMACENAMIENTO` ausente).
  2. `GAMING-CASUAL` (`a60cfd64-aaa9-47f3-9876-d3bb4d24f595`, `ram_minima_gb = 16`, `requiere_gpu_dedicada = true`, `prioridad_cpu = 5`, `prioridad_gpu = 5`, 6 reglas, `ALMACENAMIENTO` ausente).
  3. `PROGRAMACIÓN` (`caabe06c-c6fc-4fca-b05d-f872138b14b5`, `ram_minima_gb = 16`, `requiere_gpu_dedicada = false`, `prioridad_cpu = 10`, `prioridad_gpu = 5`, 6 reglas con `GPU` `obligatorio = false`, `ALMACENAMIENTO` ausente).
- **Auditoría de `PcBuilderServiceImpl.java` (RYA-Tech)**: se descartaron explícitamente sus heurísticas de forzar GPU desde `2800 PEN`, inventar wattages (`65W`/`150W`/`70W`), permitir exceder presupuesto, caer a componentes incompatibles y usar producto cartesiano imperativo. Todas las decisiones quedaron formalizadas en **ADR 0004** (`docs/decisions/0004-phase5a-budget-recommendation-and-analytics.md`).

---

## 2. Implementación realizada

1. **Contrato funcional puro en céntimos enteros (`backend/app/functional/recommendation_contract.py`)**:
   - `decimal_pen_to_cents`, `percent_to_basis_points`, `cap_candidates_by_role` (ordenamiento determinista sin mutar listas originales) y `serialize_recommendation_payload`.
   - Dinero y límites porcentuales transportados a Prolog exclusivamente como enteros exactos (`price_cents`, `budget_cents`, `porcentaje_min_bp`, `porcentaje_max_bp`).
2. **Búsqueda declarativa acotada en SWI-Prolog (`prolog/rules/recommendation.pl`, `prolog/main.pl`)**:
   - 100 % pura y sin estado global (cero `assertz`/`retract`, cero `nb_setval`): estado enhebrado `st(NodesExplored, ValidFound, Truncated, StopReason, BestPool)`.
   - Poda por cota inferior exacta en céntimos enteros, validación incremental por rol (socket, tipo/ranuras/capacidad RAM por kits sin multiplicar por módulos, iGPU vs GPU obligatoria, formato/longitud gabinete, PSU, bus M.2/SATA) y validación completa de hoja reutilizando `smartpc_compat:evaluate_configuration/2` y la regla `VIDEO_OUTPUT`.
   - Deduplicación por firma canónica, selección determinista con diversidad de núcleo (`CPU`/`PLACA`/`GPU`) y tope explícito de nodos (`max_nodes = 15000`) y tiempo.
3. **Plazo global y adquisición acotada de `RLock` en Janus (`backend/app/logic/engine.py`)**:
   - Atendido el hallazgo de `docs/logs/revision-3b-4c-y-preparacion-5.md`: `JanusPrologEngine._acquire_lock_with_deadline(deadline)` adquiere `self._lock.acquire(timeout=remaining)` y pasa únicamente el tiempo restante a `call_with_time_limit/2`.
   - Paridad semántica completa entre `JanusPrologEngine.recommend_configurations` y `SubprocessPrologEngine.recommend_configurations` (`stdin`/`stdout` JSON).
4. **Estadísticas descriptivas NumPy (`backend/app/analytics/recommendation_stats.py`)**:
   - `summarize_numeric_sample` en `float64` finito (cero `NaN`/`Infinity`, sin mutar entrada), diferenciando explícitamente `MUESTRA_VACIA`, `MUESTRA_SINGULAR`, `MUESTRA_CONSTANTE` y `OK`, con `population_scope`, `unit`, `total_count`, `valid_count`, `missing_count`, `min`, `max`, `mean`, `median`, `std_dev`, `p25`, `p75`.
   - Separa estrictamente `catalog_price_stats_by_role` (población completa de productos activos por rol) de `proposals_price_stats` (muestra de propuestas devueltas).
5. **API REST sin persistencia (`GET /api/v1/advisor/profiles` y `POST /api/v1/advisor/recommend`)**:
   - `backend/app/schemas/advisor.py`, `backend/app/repositories/advisor_repository.py`, `backend/app/services/advisor_service.py`, `backend/app/api/v1/routers/advisor.py` y registro en `backend/app/api/v1/router.py`.
   - Reevaluación obligatoria de cada propuesta con `ConfiguratorService.evaluate(..., timeout_seconds=remaining)` dentro del plazo global (`6.0s`), asegurando precios exactos `Decimal` en `PEN`, ausencia de conflictos, inclusión de `ALMACENAMIENTO` (`SIN_REGLA_CONFIGURADA`), aviso `cooler_cost_note` cuando la CPU no trae disipador y etiqueta `"Propuesta por verificar #N"` sobre fichas comerciales.

---

## 3. Ejemplos medidos reales sobre el lote 1 (65 componentes PC + 100 filas de chipset + SWI-Prolog `janus`)

Límites configurados: `max_candidates_per_role = 20` (cubre el 100 % de los 65 componentes activos del lote 1 sin truncamiento de candidatos), `max_search_nodes = 15000`, `total_timeout_seconds = 6.0s`.

| Perfil | Presupuesto (`PEN`) | Tiempo Prolog (`ms`) | Nodos | Válidas | Stop / Truncamiento | Resultado medido |
| :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `PROGRAMACIÓN` | `3500.00` | `750` | `11 332` | `4 130` | `EXHAUSTED` / `false` | 3 propuestas por verificar (`PEN 3443.00`, `3463.00`, `3483.00`), AM5 `Ryzen 5 7600` (iGPU, sin forzar GPU) + `ASRock B650M Pro RS` + 2× kits DDR5 (64 GB) + SSD + PSU 650W + Gabinete, 0 condiciones. |
| `GAMING-CASUAL` | `4500.00` | `1 718` | `15 000` | `8 834` | `MAX_NODES_REACHED` / `true` | 3 propuestas parciales por límite (`PEN 4003.00`, `4002.00`, `4023.00`), `Core i5-13400F` + `ASUS PRIME B760M-A WIFI D4` + `RTX 4060 8G` + 32 GB DDR4 + SSD + PSU 650W + Gabinete, 0 condiciones. |
| `EDICIÓN-DE-VIDEO` | `5000.00` | `2 014` | `15 000` | `10 256` | `MAX_NODES_REACHED` / `true` | 3 propuestas parciales por límite (`PEN 3603.00`, `3602.00`, `3803.00`), `RTX 4060 8G` + 32 GB DDR4 + SSD + PSU + Gabinete, 0 condiciones. |
| `GAMING-CASUAL` | `1500.00` | `16` | `14` | `0` | `EXHAUSTED` / `false` | `SIN_PROPUESTAS_EN_DOMINIO_EVALUADO` demostrado en 16 ms mediante poda por cota inferior exacta. |

---

## 4. Verificaciones ejecutadas y límites reales

### A. Pruebas automatizadas locales (`.\scripts\test.ps1`)
- **Ruff (`check` + `format --check`)**: `All checks passed!`, `63 files already formatted`.
- **Pytest (`backend/tests`)**: **52/52 passed** (1 warning conocido de `StarletteDeprecationWarning`), incluyendo:
  - `backend/tests/unit/test_advisor_engine_and_analytics.py` (`5/5`): NumPy (`MUESTRA_VACIA`, `MUESTRA_SINGULAR`, `MUESTRA_CONSTANTE`, exclusión de faltantes sin mutación), céntimos exactos, paridad `Janus` vs `Subprocess`, presupuesto exacto vs `0.01 PEN` insuficiente, timeout de adquisición de `RLock` en Janus, concurrencia intercalada con `/configurator/evaluate` y diferenciación de errores (`503`/`504`/`502`/`422`).
  - `backend/tests/integration/test_advisor_api_real_lot.py` (`1/1`): PostgreSQL 17 aislado + RLS + login no superusuario `smartpc_advisor_reader` + SWI-Prolog real sobre el lote real 1 (perfiles, `PROGRAMACIÓN`, `GAMING-CASUAL`, reevaluación contra `/api/v1/configurator/evaluate`, presupuesto inviable `500.00 PEN`, truncamiento forzado `max_search_nodes=3`, `404`/`400` y cero fuga de notas privadas).
- **SWI-Prolog PLUnit (`prolog/tests`)**: **18/18 passed** (`recommendation_test.pl` `6/6`, `compatibility_test.pl` `9/9`, `smoke_test.pl` `3/3`, 0 warnings).
- **Angular Vitest (`frontend`)**: **9/9 passed** (`3/3` archivos, sin regresiones).

### B. Comprobación del destino remoto Supabase (`owigqwbyubyjctvikxga`)
- **Estado del proyecto y datos en `owigqwbyubyjctvikxga` (vía MCP Supabase solo lectura)**: proyecto `ACTIVE_HEALTHY` (`PostgreSQL 17.12`); confirmados los 3 perfiles activos (`EDICIÓN-DE-VIDEO`, `GAMING-CASUAL`, `PROGRAMACIÓN`), 6 reglas cada uno y `tiene_regla_almacenamiento = false` en todos.
- **Conexión TCP directa IPv6 desde FastAPI local al momento de cierre (22:07)**: `Resolve-DnsName db.owigqwbyubyjctvikxga.supabase.co` devolvió `AAAA 2600:1f14:90b:6002:0:f67d:e123:f345`, pero `Test-NetConnection :5432` devolvió `TcpTestSucceeded: False` y Psycopg reportó `getaddrinfo failed` por ausencia temporal de conectividad IPv6 saliente en la interfaz de red local.
  - FastAPI respondió de forma controlada con `HTTP 503` (`{"error":{"code":"database_unavailable","message":"Database is temporarily unavailable."}}`) sin exponer SQL ni credenciales.
  - No se inventó ningún pooler ni se modificó `backend/.env`; la prueba HTTP en vivo contra el destino remoto deberá repetirse cuando el enlace IPv6 esté activo o al configurar un pooler IPv4 oficial desde el Dashboard de Supabase.

---

## 5. Archivos creados y modificados

### Creados
- `docs/decisions/0004-phase5a-budget-recommendation-and-analytics.md`
- `prolog/rules/recommendation.pl`
- `prolog/tests/recommendation_test.pl`
- `backend/app/functional/recommendation_contract.py`
- `backend/app/analytics/recommendation_stats.py`
- `backend/app/schemas/advisor.py`
- `backend/app/repositories/advisor_repository.py`
- `backend/app/services/advisor_service.py`
- `backend/app/api/v1/routers/advisor.py`
- `backend/tests/unit/test_advisor_engine_and_analytics.py`
- `backend/tests/integration/test_advisor_api_real_lot.py`
- `docs/logs/fase-05a-recomendacion-backend.md`

### Modificados
- `prolog/main.pl`
- `backend/app/logic/engine.py`
- `backend/app/services/configurator_service.py`
- `backend/app/api/v1/router.py`
- `backend/tests/unit/test_configurator_validation.py`
- `prolog/README.md`, `docs/api/README.md`, `README.md`
