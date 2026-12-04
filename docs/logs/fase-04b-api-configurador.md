# Registro de Intervención — Fase 4B: API de Evaluación del Configurador

- **Fecha**: 2026-12-03
- **Alcance ejecutado**: Implementación completa de Fase 4B según `docs/prompts/antigravity-fase-04b-api-configurador.md` (router → service → repository → modelos + integración real con `PrologEngine` de Fase 4A, sin persistencia, sin recomendaciones, sin cambios remotos de esquema ni commits).

---

## 1. Diseño e implementación

1. **Endpoint sin persistencia**: `POST /api/v1/configurator/evaluate`
   - Registrado en `backend/app/api/v1/router.py` a través de `backend/app/api/v1/routers/configurator.py`.
   - Reutiliza `Depends(get_db_session)` y un proveedor cacheado thread-safe `get_prolog_engine` (sobre `create_prolog_engine`) con soporte de override en tests.
2. **Validación estricta y cardinalidad (`backend/app/schemas/configurator.py` + `backend/app/services/configurator_service.py`)**:
   - `ConfigDict(extra="forbid")` en `ConfiguratorItemRequest` y `ConfiguratorEvaluateRequest` (rechaza con `422` precios o veredictos manipulados por el cliente).
   - Validación de UUID, cantidades acotadas, `budget_pen` finito > 0 en `Decimal` (2 decimales), máximo 16 ítems y bloqueo de `product_id` duplicados (`400 duplicate_product_id`).
   - Cardinalidad por rol:
     - `CPU`, `PLACA`, `GPU`, `FUENTE`, `GABINETE`: máximo 1 producto y `quantity = 1`.
     - `RAM`: hasta 4 kits en total; `quantity` cuenta kits completos del producto seleccionado (nunca se multiplica `capacity_gb * modules`). Si faltan `capacity_gb` o `modules`, se informa la limitación en `ram_kit_metadata.limitation_note` y `limitations`.
     - `ALMACENAMIENTO`: hasta 8 unidades en total combinables entre distintos productos.
3. **Resolución en servidor en lote y dinero exacto (`backend/app/repositories/configurator_repository.py`)**:
   - `fetch_products_by_ids` carga en lote `Producto` + `categoria` + `marca` + `imagenes` + `valores_atributo` -> `atributo` (sin N+1).
   - `fetch_chipset_matrix` carga en lote `smartpc.compatibilidad_cpu_chipset`.
   - Rechaza UUIDs inexistentes (`404 configurator_product_not_found`), productos inactivos (`400 product_inactive`), periféricos (`400 peripheral_not_allowed`) y roles discordantes (`400 product_role_mismatch`).
   - Calcula subtotales, total PEN, `within_budget`, `budget_delta_pen` y `budget_excess_pen` exclusivamente con `Decimal` en el servidor (nunca `float`).
4. **Autoridad lógica en SWI-Prolog y errores diferenciados**:
   - Adapta los productos con `build_normalized_component_from_eav(..., certified_evidence=False)` y delega toda la evaluación de reglas a `PrologEngine.evaluate_compatibility(...)` (cero duplicación de reglas Prolog en Python).
   - Errores diferenciados y públicos (sin SQL, DSN, trazas ni notas internas):
     - `503 service_not_configured` (`DATABASE_URL` ausente).
     - `503 database_unavailable` (handler `SQLAlchemyError` en `backend/app/core/exceptions.py`).
     - `503 compatibility_engine_unavailable` (Prolog ausente).
     - `504 compatibility_engine_timeout` (`PrologTimeoutError`).
     - `502 compatibility_engine_error` (`PrologEvaluationError`).
   - Mejora adicional en `backend/app/core/exceptions.py`: `handle_validation_error` serializa `exc.errors()` con `jsonable_encoder(...)` para soportar restricciones Pydantic `Decimal` sin `TypeError`.

---

## 2. Archivos creados y modificados

### Creados
- `backend/app/schemas/configurator.py`
- `backend/app/repositories/configurator_repository.py`
- `backend/app/services/configurator_service.py`
- `backend/app/api/v1/routers/configurator.py`
- `backend/tests/unit/test_configurator_validation.py`
- `backend/tests/integration/test_configurator_api_real_lot.py`
- `docs/logs/fase-04b-api-configurador.md`

### Modificados
- `backend/app/api/v1/router.py`
- `backend/app/core/exceptions.py`
- `docs/api/README.md`

---

## 3. Verificación ejecutada

### A. Pruebas locales automatizadas (unitarias + PostgreSQL 17 local con RLS + Prolog real)
- **Ruff (`check` + `format --check`)**: `All checks passed!`, `55 files already formatted`.
- **`backend/tests/unit/test_configurator_validation.py` (5/5 passed)**:
  - `503 service_not_configured`, `503 database_unavailable` sin fuga SQL/DSN, `503 compatibility_engine_unavailable`, `504 compatibility_engine_timeout`, `502 compatibility_engine_error`.
  - Rechazo `422`/`400` ante campos manipulados (`unit_price_pen`), UUID inválido, presupuesto negativo, duplicados, cardinalidad y cantidades excedidas.
  - Precisión exacta `Decimal` (`0.10 + 0.20 == 0.30`, exceso de `0.01 PEN`) y metadatos de kit RAM (2 kits de 32 GB 2x16 = 64 GB y 4 módulos, nunca 128 GB; aviso si faltan metadatos).
- **`backend/tests/integration/test_configurator_api_real_lot.py` (1/1 passed)**:
  - Clúster PostgreSQL 17 aislado con migración del lote 1 + migración de seguridad RLS + login no superusuario `smartpc_config_reader` (miembro de `smartpc_catalog_reader`) + **SWI-Prolog real** (sin mocks) sobre los 111 productos reales y 1 producto inactivo de prueba.
  - Verificó: selección vacía, parcial AM5, completa de 7 roles con `RAM quantity=2` + presupuesto excedido en `10.00 PEN`, conflicto real AM5 + LGA1700, `404` inexistente, `400` inactivo, `400` periférico, `400` rol incorrecto y cero fuga de notas privadas/metadatos.

### B. Verificación HTTP en vivo contra el destino remoto Supabase (`owigqwbyubyjctvikxga`)
Ejecutada vía FastAPI contra `backend/.env` (`smartpc_fastapi_reader` + TLS `sslmode=require`, `health.database=ready`, `health.prolog=available`), claramente diferenciada de las pruebas locales:
- **Evaluación parcial real AM5** (`AMD Ryzen 5 7600` S/ 899.00 + `ASRock B650M Pro RS` S/ 689.00 + `Corsair Vengeance RGB DDR5 32GB (2x16GB)` S/ 549.00, `budget_pen = "3500.00"`):
  - HTTP `200`, `overall_status = POR_VERIFICAR`, `engine_mode = janus`, `is_complete = False`, `total_pen = "2137.00"`, `within_budget = True`, `budget_delta_pen = "1363.00"`, `0` reglas en estado `VERIFICADA`.
- **Evaluación de conflicto real** (`AMD Ryzen 5 7600` AM5 + placa LGA1700 real del proyecto remoto):
  - HTTP `200`, `overall_status = INCOMPATIBLE`, regla `CPU_BOARD_SOCKET` con `status = INCOMPATIBLE`, `logical_conclusion = CONFLICTO`, `evidence_quality = COMERCIAL_POR_VERIFICAR`.
