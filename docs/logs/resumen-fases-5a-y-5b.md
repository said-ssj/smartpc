# Informe Técnico Consolidado — SmartPC (Fases 5A y 5B)

- **Proyecto**: SmartPC (`C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc`)
- **Curso**: *Lenguajes de Programación* — UTP (Ingeniería de Sistemas e Informática)
- **Fecha de corte**: 2026-12-03 (America/Lima)
- **Destino Supabase**: `SmartPC` (`owigqwbyubyjctvikxga`, PostgreSQL `17.12`, esquema privado `smartpc`)
- **Proyecto origen RYA-Tech (`rasudbiaxwyoojxxdutz`)**: **0 escrituras** y **0 modificaciones**.
- **Estado general**: **Fases 5A (backend de recomendación + NumPy) y 5B (asesor por presupuesto, comparación y transferencia Angular) completadas y verificadas** dentro de su alcance estricto (sin usuarios, sin guardado en cuenta ni `localStorage`, sin compras, sin benchmarks ficticios, sin DDL remoto, `db push`, `create_all`, commits ni despliegues).

---

## 1. Arquitectura integrada de Fase 5 (5A + 5B)

```mermaid
flowchart LR
    AS["Angular /asesor\n(AdvisorPageComponent)"] -->|GET /api/v1/advisor/profiles\nPOST /api/v1/advisor/recommend| API["FastAPI\nAdvisorService + ConfiguratorService"]
    AS -.->|Solo IDs, roles, cantidades y budget\nConfiguratorDraftTransferService en memoria| CFG["Angular /configurador\n(ConfiguratorPageComponent)"]
    CFG -->|Reevaluación independiente\nPOST /api/v1/configurator/evaluate| API
    API -->|Lectura en lote bajo RLS| PG["PostgreSQL 17 (smartpc)\nPerfiles, reglas, 111 productos, matriz chipset"]
    API -->|Búsqueda acotada en céntimos enteros\nPlazo global + RLock acotado| PROLOG["SWI-Prolog 10.0.2\nrecommendation.pl + compatibility.pl"]
    API -->|Estadística descriptiva finita| NP["NumPy (recommendation_stats.py)\nCatálogo completo vs muestra propuestas"]
```

---

## 2. Fase 5A — Recomendación declarativa por presupuesto y análisis NumPy en backend

**ADR de decisiones**: `docs/decisions/0004-phase5a-budget-recommendation-and-analytics.md`
**Registro individual**: `docs/logs/fase-05a-recomendacion-backend.md`
**Documentación de contratos**: `docs/api/README.md` y `prolog/README.md`

### 2.1. Auditoría real de perfiles y descarte de heurísticas RYA-Tech Java

- **Perfiles activos verificados** en el lote real y en `owigqwbyubyjctvikxga` (SQL de lectura MCP):
  - `EDICIÓN-DE-VIDEO` (`38c7f35e-3200-4e41-b8ed-b4b9f535dd60`): `ram_minima_gb = 16`, `requiere_gpu_dedicada = true`, `prioridad_cpu = 5`, `prioridad_gpu = 7`, 6 reglas (`ALMACENAMIENTO` ausente).
  - `GAMING-CASUAL` (`a60cfd64-aaa9-47f3-9876-d3bb4d24f595`): `ram_minima_gb = 16`, `requiere_gpu_dedicada = true`, `prioridad_cpu = 5`, `prioridad_gpu = 5`, 6 reglas (`ALMACENAMIENTO` ausente).
  - `PROGRAMACIÓN` (`caabe06c-c6fc-4fca-b05d-f872138b14b5`): `ram_minima_gb = 16`, `requiere_gpu_dedicada = false`, `prioridad_cpu = 10`, `prioridad_gpu = 5`, 6 reglas con `GPU` `obligatorio = false` (`ALMACENAMIENTO` ausente).
- **Semántica formalizada en ADR 0004**:
  - **Restricciones duras**: presupuesto exacto `total <= presupuesto` en céntimos enteros / `Decimal`; 6 roles base obligatorios incluyendo `ALMACENAMIENTO` (sin inventar fila en BD); `GPU` obligatoria si lo exige el perfil/regla u opcional solo si la CPU satisface `VIDEO_OUTPUT` (`igpu = true`) en Prolog; RAM total conocida `>= ram_minima_gb` respetando semántica de kits (sin multiplicar capacidad por módulos); cero conflictos (`INCOMPATIBLE`/`CONFLICTO`) en `compatibility.pl`.
  - **Orientación explicable**: los rangos `porcentaje_min`/`porcentaje_max` (cuyos máximos suman `130%–145%`) y las prioridades de BD guían el ordenamiento determinista y se reportan con desviación exacta en puntos porcentuales, sin anunciarse como benchmarks ni garantías de óptimo global bajo truncamiento.
  - Se descartaron las heurísticas de `PcBuilderServiceImpl.java` (forzar GPU desde `2800 PEN`, inventar wattages `65W`/`150W`/`70W`, exceder presupuesto y aceptar piezas incompatibles).

### 2.2. Implementación de backend (5A)

1. **Contrato funcional puro (`backend/app/functional/recommendation_contract.py`)**:
   - Conversión exacta `decimal_pen_to_cents` y `percent_to_basis_points` (cero `float` en factibilidad monetaria).
   - `cap_candidates_by_role`: ordenamiento determinista y recorte sin mutar listas originales.
2. **Motor declarativo puro en SWI-Prolog (`prolog/rules/recommendation.pl`, `prolog/main.pl`)**:
   - Cero estado mutable (`assertz`/`retract`, `nb_setval`); estado enhebrado `st(NodesExplored, ValidFound, Truncated, StopReason, BestPool)`.
   - Poda por cota inferior exacta en céntimos enteros, validación incremental por rol, revalidación de hoja con `smartpc_compat:evaluate_configuration/2` y `VIDEO_OUTPUT`, deduplicación por firma canónica, diversidad de núcleo (`CPU`/`PLACA`/`GPU`) y límites explícitos de nodos (`max_nodes = 15000`) y tiempo.
3. **Plazo global y adquisición acotada de `RLock` en Janus (`backend/app/logic/engine.py`)**:
   - `JanusPrologEngine._acquire_lock_with_deadline(deadline)` usa `self._lock.acquire(timeout=remaining)` y pasa solo el tiempo restante a `call_with_time_limit/2`, atendiendo el límite señalado en `revision-3b-4c-y-preparacion-5.md`.
   - Paridad semántica verificada entre `JanusPrologEngine` y `SubprocessPrologEngine` (`stdin`/`stdout` JSON).
4. **Estadísticas descriptivas NumPy (`backend/app/analytics/recommendation_stats.py`)**:
   - `summarize_numeric_sample` en `float64` finito (sin `NaN`/`Infinity`, sin mutar entrada), clasificando `MUESTRA_VACIA`, `MUESTRA_SINGULAR`, `MUESTRA_CONSTANTE` y `OK`, separando `catalog_price_stats_by_role` (población completa activa) de `proposals_price_stats` (muestra de propuestas devueltas).
5. **API REST sin persistencia (`GET /api/v1/advisor/profiles` y `POST /api/v1/advisor/recommend`)**:
   - `backend/app/schemas/advisor.py`, `repositories/advisor_repository.py`, `services/advisor_service.py`, `api/v1/routers/advisor.py` y `api/v1/router.py`.
   - Cada propuesta devuelta por Prolog se reevalúa obligatoriamente con `ConfiguratorService.evaluate(..., timeout_seconds=remaining)` dentro del plazo global (`6.0s`), garantizando totales `Decimal` en `PEN`, etiqueta `"Propuesta por verificar #N"`, inclusión de `ALMACENAMIENTO` (`SIN_REGLA_CONFIGURADA`) y aviso `cooler_cost_note` cuando la CPU no incluye disipador.

### 2.3. Resultados medidos sobre el lote real 1 (65 componentes PC + 100 filas chipset + SWI-Prolog `janus`)

| Perfil | Presupuesto (`PEN`) | Tiempo Prolog | Nodos | Válidas | Parada / Truncamiento | Resultado |
| :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `PROGRAMACIÓN` | `3500.00` | `750 ms` | `11 332` | `4 130` | `EXHAUSTED` / `false` | 3 propuestas (`PEN 3443.00`, `3463.00`, `3483.00`), AM5 `Ryzen 5 7600` (iGPU, sin forzar GPU) + 2 kits DDR5 (64 GB) + SSD + PSU + Gabinete. |
| `GAMING-CASUAL` | `4500.00` | `1 718 ms` | `15 000` | `8 834` | `MAX_NODES_REACHED` / `true` | 3 propuestas parciales por límite (`PEN 4003.00`, `4002.00`, `4023.00`), `Core i5-13400F` + `B760M` + `RTX 4060 8G` + 32 GB DDR4 + SSD + PSU + Gabinete. |
| `EDICIÓN-DE-VIDEO` | `5000.00` | `2 014 ms` | `15 000` | `10 256` | `MAX_NODES_REACHED` / `true` | 3 propuestas parciales por límite (`PEN 3603.00`, `3602.00`, `3803.00`), con `RTX 4060 8G` + 32 GB DDR4 + SSD + PSU + Gabinete. |
| `GAMING-CASUAL` | `1500.00` | `16 ms` | `14` | `0` | `EXHAUSTED` / `false` | `SIN_PROPUESTAS_EN_DOMINIO_EVALUADO` demostrado en 16 ms por poda exacta. |

---

## 3. Fase 5B — Asesor por presupuesto, comparación y transferencia en Angular

**Registro individual**: `docs/logs/fase-05b-asesor-angular.md`

### 3.1. Implementación en Frontend (5B)

1. **Navegación y contratos**:
   - Ruta `/asesor` en `frontend/src/app/app.routes.ts`, enlace `Asesor` en `MainLayoutComponent` y acceso en `HomeComponent`.
   - Contratos estrictos en `frontend/src/app/models/advisor.model.ts` y cliente HTTP en `frontend/src/app/services/advisor-api.service.ts`.
   - Estado temporal compartido en memoria `frontend/src/app/services/configurator-draft-transfer.service.ts` (`stage`/`peek`/`consume` de un solo uso; solo IDs, roles, cantidades y presupuesto opcional; cero `localStorage` y cero persistencia en BD).
2. **Pantalla `AdvisorPageComponent`** (`frontend/src/app/features/advisor/advisor-page/{.ts,.html,.scss}`):
   - Carga perfiles y reglas orientativas exclusivamente desde `GET /api/v1/advisor/profiles`; muestra `ALMACENAMIENTO` como rol sin rango en BD sin inventar porcentajes.
   - Validación monetaria exacta en `PEN` (`^\d+(?:\.\d{1,2})?$` en `(0, 999999.99]`), selector de 1 a 3 alternativas y deduplicación de solicitudes repetidas.
   - Cancelación de peticiones en vuelo y marcado `Resultados anteriores` (`resultStale = true`) ante cambios de parámetros, bloqueando la transferencia de resultados obsoletos.
   - Diferenciación explícita de los 5 `outcome` (`PROPUESTAS_ENCONTRADAS`, `PROPUESTAS_PARCIALES_POR_LIMITE`, `SIN_PROPUESTAS_EN_DOMINIO_EVALUADO`, `SIN_PROPUESTAS_POR_LIMITE_BUSQUEDA`, `CATALOGO_INSUFICIENTE`), perfiles vacíos y errores de backend/BD/motor (`role="alert"` separado).
   - Tarjetas `"Propuesta por verificar #N"` (nunca certificación verde sobre fichas comerciales ni rendimiento desde precio), condiciones, `cooler_cost_note`, tabla de reparto con `ALMACENAMIENTO` (`Sin regla configurada en BD`) y respaldo honesto `"Sin imagen"`.
   - **Comparación directa (hasta 3 propuestas)**: magnitudes homogéneas con unidades (`PEN`, `GB` por kits, estado, condiciones, disipador, roles con indicador `Difiere`), ausentes como `"Dato ausente"`, sin score global ni barras ficticias.
   - **Tablas separadas de estadísticas descriptivas NumPy**: `MUESTRA_PROPUESTAS_RETORNADAS` vs `Población del catálogo activo completo por rol (PEN)` con válidos/totales/faltantes, estado y limitaciones.
   - Corrección aplicada durante verificación en vivo: señal reactiva `selectedProfileId` para actualizar el resumen del perfil inmediatamente al cambiar `<select>`, cubierta por prueba de regresión en `advisor.spec.ts`.
3. **Recepción en `ConfiguratorPageComponent`**:
   - Consume `ConfiguratorDraftTransferService` al entrar a `/configurador`, muestra el aviso de transferencia y dispara un `POST /api/v1/configurator/evaluate` independiente para hidratar los 7 roles con precios y veredicto autoritativos del servidor.

### 3.2. Verificación en navegador (5B)

- **Escenarios verificados en `http://localhost:4201/asesor` y `/configurador`**:
  - Carga de los 3 perfiles reales desde FastAPI (`HTTP 200`), aviso de `ALMACENAMIENTO` y ausencia de controles de compra/guardado.
  - `Programación @ 3500.00 PEN`: `Propuestas por verificar encontradas` (`11 332` nodos, `EXHAUSTED`, `1311 ms`), 3 propuestas (`PEN 3443.00`, `3463.00`, `3483.00`), comparación directa con diferencias en `PLACA` y `ALMACENAMIENTO`, y 2 tablas NumPy separadas.
  - Cambio de parámetros: aviso `Resultados anteriores` y botones `Abrir en configurador` deshabilitados.
  - `Gaming casual @ 1500.00 PEN`: `✕ Sin propuestas en el dominio evaluado` (`14` nodos, `63 ms`, `Muestra vacía` en propuestas manteniendo catálogo completo).
  - `Gaming casual @ 4500.00 PEN`: `! Propuestas parciales por límite de búsqueda` (`MAX_NODES_REACHED`, `15 000` nodos, `2436 ms`), 3 propuestas (`PEN 4003.00`, `4002.00`, `4023.00`).
  - Transferencia de `#1` a `/configurador`: navegación a `/configurador`, banner `Transferencia desde el asesor`, `POST /api/v1/configurator/evaluate` nuevo (`HTTP 200`), 7 roles hidratados, `PEN 4003.00` (margen `PEN 497.00`), `POR_VERIFICAR`, `Completitud: Completa`, `19` reglas.
  - Caída real del backend (FastAPI detenido): `Error al cargar perfiles (network_error)` con botón `Reintentar carga de perfiles`, sin perfiles ficticios ni falso «sin propuestas».
  - Móvil (`390x844`): `0` desbordamiento horizontal (`body/main = 375.2px`, tablas con scroll interno en `.table-wrap`), navegación por `Tab` verificada, `0` errores de consola y `0` llamadas directas a Supabase.

---

## 4. Suite integral final (`npm run build` + `.\scripts\test.ps1`)

| Verificación | Resultado final | Detalle |
| :--- | :---: | :--- |
| **Angular `npm run build`** | **OK (`exit 0`)** | Bundle inicial `440.80 kB` raw / `107.83 kB` transfer. `advisor-page.component.scss` con **0 avisos** (`< 4 kB`); persisten solo los 2 avisos previos de `catalog-list` (`4.18 kB`) y `configurator-page` (`6.12 kB`) sin modificar presupuestos. |
| **Ruff (`check` + `format --check`)** | **OK** | `All checks passed!`, `63 files already formatted`. |
| **Pytest (`backend/tests`)** | **52/52 passed** | Incluye unitarias 5A (`5/5`), timeout de `RLock` Janus, concurrencia y PG 17 + RLS + Prolog real (`test_advisor_api_real_lot.py`). 1 warning conocido de `StarletteDeprecationWarning`. |
| **SWI-Prolog PLUnit (`prolog/tests`)** | **18/18 passed** | `compatibility_test.pl` (`9/9`), `recommendation_test.pl` (`6/6`), `smoke_test.pl` (`3/3`), 0 warnings. |
| **Angular Vitest (`frontend`)** | **13/13 passed** | `app.spec.ts` (`2/2`), `catalog.spec.ts` (`3/3`), `configurator.spec.ts` (`4/4`), `advisor.spec.ts` (`4/4`). |

---

## 5. Límites honestos registrados antes de Fase 6A

- **Conectividad IPv6 temporal hacia Supabase remoto**: durante la sesión de cierre de 5A–5B, el proyecto `owigqwbyubyjctvikxga` estuvo `ACTIVE_HEALTHY` (perfiles y reglas confirmados vía SQL de lectura MCP), pero la interfaz de red local carecía temporalmente de salida IPv6 hacia `db.owigqwbyubyjctvikxga.supabase.co:5432` (`TcpTestSucceeded: False`). Por ello:
  - Las pruebas de integración y de navegador en vivo se ejecutaron contra PostgreSQL 17 local aislado cargado con el paquete real validado de 111 productos + migración RLS + login lector restringido + SWI-Prolog real (`janus`).
  - FastAPI frente a la BD remota inalcanzable verificó el retorno limpio `HTTP 503 database_unavailable` sin filtrar SQL ni credenciales.
  - No se inventó ningún pooler ni se modificó `backend/.env`; la prueba HTTP remota directa sobre `/api/v1/advisor/*` podrá repetirse al restablecerse IPv6 o al configurar el pooler IPv4 oficial desde el Dashboard de Supabase.
- **Estado temporal en memoria**: no existen usuarios, autenticación ni guardado persistente de configuraciones (pendientes para **Fases 6A–6B**).
- **Higiene operativa**: todos los procesos temporales (PostgreSQL 17 temporal, Uvicorn `8000` y Angular `4201`) fueron detenidos y el directorio temporal de PG fue eliminado.
