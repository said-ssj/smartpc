# Registro de Intervención — Fase 4A: Motor Explicable de Compatibilidad (SWI-Prolog + Contrato Funcional)

- **Fecha**: 2026-12-03
- **Alcance ejecutado**: Exclusivamente Fase 4A según `docs/prompts/antigravity-fase-04a-motor-compatibilidad.md`. No se crearon endpoints HTTP del configurador (Fase 4B), pantallas Angular (Fase 4C), recomendación por presupuesto (Fases 5A/5B), migraciones remotas, `db push`, `create_all`, commits ni despliegues.

---

## 1. Auditoría de atributos reales del lote 1 y lógica heredada de RYA-Tech

Se auditó el paquete real validado `database/backups/rya-lot1-real-20261203.json` (65 componentes de PC activos + 46 periféricos + 100 filas de `compatibilidad_cpu_chipset`) y la referencia Java de RYA-Tech (`PcBuilderServiceImpl.java`, commit `f762bb4c9bac0cb362b38f1a3c2c74a8fa6594e0`):

### Cobertura real por rol de configurador (65 componentes)

| Rol | Cantidad | Atributos comerciales presentes (`CATALOG_TECH_*`) | Vacíos / limitaciones confirmadas |
| :--- | :---: | :--- | :--- |
| `CPU` | 14 | 14/14: `socket` (`AM4`/`AM5`/`LGA1700`), `generacion` (`Intel 12th Gen`, `Intel 13th Gen`, `Intel 14`, `Intel 14th Gen`, `Ryzen 5000`, `Ryzen 7000`), `memory_type` (`DDR4`, `DDR5`, `DDR4 / DDR5`, `DDR5 / DDR4`), `base_w`, `max_w`, `tdp_w`, `igpu`, `cooler_included`, `cores`, `threads`, `base_mhz`, `boost_mhz`, `l3_mb` | 100 % fichas comerciales (`POR_VERIFICAR`); sin evidencia oficial certificada |
| `PLACA` | 11 | 11/11: `socket`, `chipset` (`AMD B550`, `AMD B650`, `Intel B760`, `Intel Z790`), `form_factor` (`ATX`, `Micro-ATX`), `memory_type` (`DDR4`, `DDR5`), `memory_max_gb`, `memory_slots`, `m2_slots`, `sata_ports`, `storage_interfaces` | Parciales: `estimated_w` (5/11), `memory_oc_mts` (5/11), `revision` (8/11), `pcie` (5/11), `m2_pcie_version` (5/11). Sin registros certificados de BIOS mínima / QVL |
| `RAM` | 5 | 5/5: `memory_type`, `capacity_gb`, `modules`, `speed_mts`, `spd_mts`, `cas`, `voltage_v`, `height_mm`, `power_w`, `form_factor`, `profiles` | 100 % fichas comerciales (`POR_VERIFICAR`) |
| `ALMACENAMIENTO` | 20 | 20/20: `drive_type`, `capacity_gb`, `form_factor` (`M.2 2280`, `2.5 pulgadas`, `3.5 pulgadas`), `interface`, `m2_key`, `power_w`, `read_mbs`, `write_mbs` | 100 % fichas comerciales (`POR_VERIFICAR`) |
| `GPU` | 5 | 5/5: `length_mm`, `height_mm`, `thickness_mm`, `slots`, `board_w`, `recommended_psu_w`, `power_connectors` (texto libre), `interface`, `vram_gb`, `memory_type` | Conectores de energía solo en texto libre no estructurado |
| `FUENTE` | 5 | 5/5: `continuous_w` (`650`/`750`/`850`), `form_factor` (`ATX`), `length_mm` (`140`/`160`), `atx_version`, `efficiency`, `modularity`, `connectors` (texto libre) | Conectores solo en texto libre no estructurado |
| `GABINETE` | 5 | 5/5: `form_factor` (lista múltiple p. ej. `E-ATX (hasta 280mm), ATX, Micro-ATX, Mini-ITX`), `gpu_max_length_mm`, `psu_max_length_mm`, `cooler_max_height_mm`, dimensiones | **0/5** tienen `psu_form_factor`; tampoco existen coolers dedicados en el lote 1 |

- **Matriz genérica `compatibilidad_cpu_chipset`**: 100 filas (`AM4`, `AM5`, `LGA1200`, `LGA1700`), generaciones `Intel 10`..`Intel 14` y `Ryzen 3000`..`Ryzen 9000`, chipsets sin prefijo de fabricante (`B550`, `B650`, `B760`, `Z790`, etc.).

---

## 2. Decisiones de diseño

1. **Normalización funcional pura separada de Prolog** (`backend/app/functional/compatibility_contract.py`):
   - Tipos inmutables (`NormalizedAttributeDatum`, `NormalizedComponent`, `ChipsetMatrixEntry`, `RuleEvaluation`, `CompatibilityEvaluationResult`).
   - Normalizadores puros sin efectos secundarios: `normalize_socket_token`, `normalize_cpu_generation_token`, `normalize_chipset_token`, `normalize_memory_type_tokens`, `normalize_form_factor_tokens` (evitando explícitamente que `Micro-ATX` coincida por subcadena con `ATX`), `classify_storage_bus` (solo desde `form_factor` e `interface`, nunca desde nombres comerciales).
   - Separación estricta de métricas de potencia (`psu_continuous_w`, `gpu_recommended_psu_w`, `cpu_max_w`, `gpu_board_w`, `board_estimated_w`, `component_power_w`): jamás sustituye valores ausentes ni mezcla `tdp_w`/`base_w` con `max_w`.
   - Eliminación automática de atributos privados/internos (`CATALOG_TECH_*_INTERNAL_NOTES`, `POWER_NOTES`, `VARIANT_NOTES`, `STATUS`, `SOURCE`).
2. **Motor SWI-Prolog puro y sin estado global** (`prolog/rules/compatibility.pl`, `prolog/main.pl`):
   - **Cero predicados dinámicos (`assertz`/`retract`)**: evita cualquier contaminación entre solicitudes concurrentes o tras excepciones.
   - **19 reglas declarativas** + manejo explícito de configuración vacía (`CONFIGURATION_EMPTY`), configuraciones parciales (`missing_roles`, `omitted_rules`) y completitud (`is_complete = true` cuando están los 7 roles o cuando falta solo `GPU` y la `CPU` declara `igpu = true`).
   - **3 reglas marcadas explícitamente como `NO_EVALUABLE`** con el lote actual:
     - `CPU_BOARD_EXACT_BIOS` (sin tablas certificadas activas de revisión/BIOS/QVL).
     - `CASE_PSU_FORM_FACTOR` (sin `case.supported_psu_form_factors` en los 5 gabinetes).
     - `PSU_GPU_POWER_CONNECTORS` (conectores solo en texto libre comercial).
   - **Separación explícita entre conclusión lógica y calidad de evidencia**:
     - Precedencia estricta: `INCOMPATIBLE (4) > POR_VERIFICAR (3) > CONDICIONAL (2) > VERIFICADA (1)`.
     - Toda coincidencia basada en fichas comerciales (`certified = false`) o en la matriz genérica de chipset queda acotada a `POR_VERIFICAR` (nunca `VERIFICADA`).
     - Las condiciones (`conditions`) de reglas `CONDICIONAL` se preservan siempre aunque el estado global sea `POR_VERIFICAR` o `INCOMPATIBLE`.
3. **Puente desacoplado con paridad semántica y defensas** (`backend/app/logic/engine.py`):
   - `PrologEngine.evaluate_compatibility(components, chipset_matrix=(), *, timeout_seconds=3.0)`.
   - `JanusPrologEngine` invoca `smartpc_main:evaluate_configuration_json/3` con `threading.RLock()` y enlace parametrizado.
   - `SubprocessPrologEngine` invoca `smartpc_main:evaluate_stdin_json/0` pasando JSON vía `stdin` (cero interpolación en argumentos CLI).
   - Límites defensivos: máximo 32 componentes, 500 filas de matriz, 256 KiB UTF-8 y timeout en `(0, 10]` segundos, con excepciones estructuradas (`PrologEvaluationError`, `PrologTimeoutError`, `PrologPayloadTooLargeError`).
4. **Corrección colateral de aislamiento en `create_app`**:
   - En `backend/app/main.py`, cuando `create_app(settings=...)` recibe una instancia explícita de `Settings`, ahora registra `application.dependency_overrides[get_settings] = lambda: cfg` para evitar que pruebas aisladas con `DATABASE_URL=None` hereden accidentalmente el `backend/.env` local de Fase 3B.

---

## 3. Archivos creados y modificados

### Creados
- `backend/app/functional/compatibility_contract.py`
- `prolog/rules/compatibility.pl`
- `prolog/tests/compatibility_test.pl`
- `backend/tests/unit/test_compatibility_engine.py`
- `docs/architecture/compatibility-engine.md`
- `docs/logs/fase-04a-motor-compatibilidad.md`

### Modificados
- `prolog/main.pl` (exporta `evaluate_configuration/2`, `evaluate_configuration_json/3` y `evaluate_stdin_json/0`)
- `backend/app/logic/engine.py` (añade `evaluate_compatibility`, validaciones de límites, parser JSON y excepciones estructuradas en Janus y subproceso)
- `backend/app/main.py` (propaga `dependency_overrides[get_settings]` cuando `create_app(settings=...)` recibe settings explícitos)
- `scripts/test.ps1` (ejecuta automáticamente todos los `prolog/tests/*_test.pl`)
- `prolog/README.md` y `README.md`

---

## 4. Resultados de verificación

Ejecución completa de `.\scripts\test.ps1`:

- **Ruff (`ruff check` + `ruff format --check`)**: `All checks passed!`, `49 files already formatted`.
- **Pytest (`backend/tests`)**: **40 passed**, 0 failed (1 warning conocido de `StarletteDeprecationWarning` en `TestClient`). Incluye los 10 tests nuevos de Fase 4A en `backend/tests/unit/test_compatibility_engine.py`:
  - Normalización pura y ausencia de colisión `Micro-ATX` vs `ATX`.
  - Conversión EAV sin fuga de notas internas ni mezcla de `tdp_w`/`base_w` con `cpu_max_w`.
  - Configuración vacía y parcial (`missing_roles`, `omitted_rules`).
  - Conflictos físicos y de capacidad (`CPU_BOARD_SOCKET`, `RAM_BOARD_TYPE`, `RAM_BOARD_CAPACITY`, `RAM_BOARD_SLOTS`, `STORAGE_BOARD_M2_SLOTS`, `STORAGE_BOARD_SATA_PORTS`, `CASE_BOARD_FORM_FACTOR`, `CASE_GPU_LENGTH`, `CASE_PSU_LENGTH`, `PSU_GPU_RECOMMENDED_W`, `PSU_POWER_HEADROOM`).
  - Configuración completa con iGPU sin GPU dedicada y reglas `CONDICIONAL` (`RAM_BOARD_OC_SPEED`, `PSU_POWER_HEADROOM`, `CPU_BOARD_CHIPSET_MATRIX`).
  - **Paridad semántica** exacta entre `JanusPrologEngine` y `SubprocessPrologEngine`.
  - **Aislamiento y cero contaminación** bajo ejecuciones intercaladas y concurrentes (`ThreadPoolExecutor`).
  - **Seguridad ante inyección Prolog**: cadenas con sintaxis Prolog maliciosa tratadas como datos inertes en ambos modos.
  - **Límites de payload y timeout real** (`PrologPayloadTooLargeError`, `PrologTimeoutError`, `PrologEvaluationError`, `ValueError`).
  - **Adaptación sobre el lote real 1** (`rya-lot1-real-20261203.json`, 65 componentes PC + 100 filas de chipset): armado real AM5 permanece en `POR_VERIFICAR` (ninguna regla en `VERIFICADA`), marca las 3 reglas no evaluables como `NO_EVALUABLE`, y un cruce real AM5 + placa LGA1700 produce `INCOMPATIBLE` citando catálogo comercial.
- **SWI-Prolog PLUnit**:
  - `prolog/tests/compatibility_test.pl`: **9/9 passed** (0 warnings, 0 choicepoints).
  - `prolog/tests/smoke_test.pl`: **3/3 passed**.
- **Angular Vitest**: **5/5 passed** (`2/2` archivos de prueba).

---

## 5. Pendiente fuera de alcance de 4A

- **Fase 4B**: API REST del configurador conectada a PostgreSQL/Supabase y a `PrologEngine.evaluate_compatibility`.
- **Fase 4C**: Interfaz Angular del configurador explicable.
- **Fases 5A–6B**: Recomendación por presupuesto, análisis NumPy aplicado al catálogo/builds, autenticación y persistencia de configuraciones.
