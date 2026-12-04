# Informe Técnico Consolidado — SmartPC (Fases 3B a 4C)

- **Proyecto**: SmartPC (`C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc`)
- **Curso**: *Lenguajes de Programación* — UTP (Ingeniería de Sistemas e Informática)
- **Fecha de corte**: 2026-12-03 (America/Lima)
- **Destino Supabase**: `SmartPC` (`owigqwbyubyjctvikxga`, PostgreSQL `17.12`, esquema privado `smartpc`, región `us-west-2`)
- **Proyecto origen RYA-Tech (`rasudbiaxwyoojxxdutz`)**: **0 escrituras** y **0 accesos de modificación** en todas las fases.
- **Estado general**: **Fases 3B, 4A, 4B y 4C completadas, probadas y verificadas de extremo a extremo** (Angular → FastAPI → `smartpc_fastapi_reader` → Supabase `owigqwbyubyjctvikxga` + SWI-Prolog real).

---

## 1. Arquitectura resultante (3B → 4C)

```mermaid
flowchart LR
    UI["Angular 22 Standalone\n/catalogo y /configurador"] -->|HTTP REST JSON| API["FastAPI (Python 3.12)\n/api/v1/catalog/*\n/api/v1/configurator/evaluate"]
    API -->|SQLAlchemy + Psycopg 3\nTLS sslmode=require| PG["Supabase PostgreSQL 17.12\nEsquema privado smartpc + RLS\nLogin: smartpc_fastapi_reader"]
    API -->|Contrato funcional puro\nNormalizedComponent| PROLOG["SWI-Prolog 10.0.2\nprolog/rules/compatibility.pl\nJanus primario / Subproceso stdin"]
```

### Principios arquitectónicos respetados en todas las fases

- **Cero acceso directo del navegador a PostgreSQL/Supabase**: Angular se comunica exclusivamente con FastAPI (`API_BASE_URL`).
- **Aislamiento de datos privados**: ninguna respuesta pública de catálogo o configurador expone `costo_referencia`, columnas de actores ni códigos privados (`CATALOG_TECH_TYPE`, `CATALOG_TECH_STATUS`, `CATALOG_TECH_SOURCE`, `*_INTERNAL_NOTES`, `*_POWER_NOTES`, `*_VARIANT_NOTES`).
- **Honestidad de evidencia**: las fichas del lote 1 provienen del catálogo comercial (`CATALOG_TECH_*`) y la tabla `compatibilidad_cpu_chipset` es una matriz genérica; ninguna coincidencia comercial se eleva jamás a `VERIFICADA` (permanece en `POR_VERIFICAR`).
- **Dinero exacto**: todos los precios, subtotales, totales y comparaciones de presupuesto se calculan en servidor con `Decimal` en `PEN` (nunca `float` ni precios enviados por el cliente).
- **Alcance estricto**: sin carrito, compras, pagos, stock, usuarios, guardado persistente en cuenta, recomendaciones automáticas, `db push`, `create_all`, `git commit`/`push` ni despliegues.

---

## 2. Fase 3B — Conexión runtime del catálogo

**Registro individual**: `docs/logs/fase-03b-conexion-runtime.md`

### 2.1. Aprovisionamiento de acceso mínimo en `owigqwbyubyjctvikxga`

- Se creó el login dedicado **`smartpc_fastapi_reader`** directamente en PostgreSQL (sin escribir credenciales en migraciones versionadas ni en el historial `supabase_migrations`):
  - Atributos: `LOGIN`, `INHERIT`, `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOBYPASSRLS`, `CONNECTION LIMIT 10`.
  - Membresía exclusiva: `smartpc_catalog_reader` (`USAGE` y `SELECT` en el esquema `smartpc` bajo políticas RLS).
  - Parámetros de sesión (`rolconfig`): `statement_timeout = 10s`, `idle_in_transaction_session_timeout = 15s`, `default_transaction_read_only = on`.
  - Se revocó `CREATE ON SCHEMA public` para `smartpc_fastapi_reader` y no se ampliaron permisos a `anon`, `authenticated` ni `service_role`.
- Se configuró `backend/.env` localmente (ignorado por Git: `git check-ignore -v backend/.env` → `.gitignore:4:.env`) con `DATABASE_URL` (`sslmode=require`, `ssl_in_use=True`) y `CORS_ORIGINS=["http://localhost:4200","http://localhost:4201"]`.
- **Nota TLS**: `sslmode=verify-full` contra el almacén estándar de Windows/`certifi` falló porque el host directo `db.owigqwbyubyjctvikxga.supabase.co:5432` emplea la CA raíz propia de Supabase; se dejó documentado en `docs/integrations/supabase-smartpc.md` cómo elevar a `verify-full` añadiendo `sslrootcert`.

### 2.2. Verificación ejecutada en 3B

1. **SQL directo con `smartpc_fastapi_reader` (RLS + TLS)**:
   - Conteos exactos confirmados en las 12 tablas del esquema `smartpc`: `14` categorías, `38` marcas, `1` tipo de producto, `111` productos, `179` imágenes, `111` atributos técnicos, `21` atributos por categoría, `938` valores EAV, `2` familias de perfil, `3` perfiles, `18` reglas de presupuesto y `100` filas de `compatibilidad_cpu_chipset`.
   - **6/6 pruebas negativas de escritura bloqueadas** (0 filas alteradas): `INSERT`, `UPDATE`, `DELETE` (tanto en modo por defecto como forzando `SET TRANSACTION READ WRITE`) y `CREATE TABLE` en `smartpc` y `public`.
2. **HTTP en vivo contra FastAPI (`http://127.0.0.1:8000`)**:
   - `GET /api/v1/health` → `200 OK`, `database = ready`.
   - `GET /api/v1/catalog/categories` (`14`), `brands` (`38`), `products` (`total_items = 111`, paginación sin solapamiento entre páginas 1 y 2), `filters` (`76` facetas públicas, `0` privadas), detalle por slug/UUID (`POR_VERIFICAR` y `SIN_FICHA`, `0` notas internas).
3. **Navegador real (`http://localhost:4201/catalogo`)**:
   - Se respetó el puerto `4200` (ocupado por un proceso externo no relacionado) usando `-Port 4201`.
   - Verificados listado (`12 de 111`), paginación (`Página 2 de 10`), filtro por categoría (`Procesadores (14)` + `13` filtros técnicos), búsqueda (`"Ryzen"` → `7`), detalle con ficha `Por verificar`, aviso honesto de imagen bloqueada (`Imagen no disponible · EXTERNA_REQUIERE_REVISION`), `0` errores de consola y `0` llamadas directas a Supabase PostgREST.

---

## 3. Fase 4A — Motor explicable de compatibilidad (SWI-Prolog + contrato funcional)

**Registro individual**: `docs/logs/fase-04a-motor-compatibilidad.md`
**Documentación técnica**: `prolog/README.md` y `docs/architecture/compatibility-engine.md`

### 3.1. Auditoría real de los 65 componentes PC del lote 1

Se inspeccionó `database/backups/rya-lot1-real-20261203.json` (14 CPU, 11 PLACA, 5 RAM, 20 ALMACENAMIENTO, 5 GPU, 5 FUENTE, 5 GABINETE + 100 filas de `compatibilidad_cpu_chipset`) y la referencia Java de RYA-Tech (`PcBuilderServiceImpl.java`):

- El 100 % de las fichas activas son comerciales (`CATALOG_TECH_*` → `POR_VERIFICAR`), sin evidencia oficial certificada de revisión exacta de placa ni BIOS mínima/QVL.
- Atributos parciales en `PLACA`: `estimated_w` (5/11), `memory_oc_mts` (5/11), `revision` (8/11).
- Ausencias estructurales confirmadas en el lote 1: **0/5 gabinetes** registran `psu_form_factor`; los conectores PSU/GPU solo aparecen como texto libre no estructurado; **0 coolers dedicados** en catálogo.

### 3.2. Diseño e implementación de 4A

1. **Contrato funcional puro (`backend/app/functional/compatibility_contract.py`)**:
   - Estructuras inmutables: `NormalizedAttributeDatum`, `NormalizedComponent`, `ChipsetMatrixEntry`, `RuleEvaluation`, `CompatibilityEvaluationResult`.
   - Normalizadores puros sin efectos secundarios:
     - `normalize_socket_token`, `normalize_cpu_generation_token` (`Intel 12th Gen` → `INTEL 12`, `Ryzen 7000` → `RYZEN 7000`), `normalize_chipset_token` (`AMD B650` → `B650`).
     - `normalize_memory_type_tokens` (`DDR4 / DDR5` → `("DDR4", "DDR5")`).
     - `normalize_form_factor_tokens`: evita explícitamente colisión de subcadenas (`Micro-ATX` nunca coincide con `ATX`).
     - `classify_storage_bus`: clasifica `M2` / `SATA` exclusivamente desde `form_factor` e `interface` (nunca desde el nombre comercial).
   - Separación estricta de métricas de potencia (`psu_continuous_w`, `gpu_recommended_psu_w`, `cpu_max_w`, `gpu_board_w`, `board_estimated_w`, `component_power_w`): jamás sustituye datos faltantes ni mezcla `tdp_w` o `base_w` con `max_w`.
2. **Motor SWI-Prolog puro y sin estado global (`prolog/rules/compatibility.pl`, `prolog/main.pl`)**:
   - **Cero predicados dinámicos (`assertz`/`retract`)**: toda evaluación recibe un término inmutable (`evaluate_configuration/2`), eliminando contaminación entre consultas concurrentes o tras errores.
   - **19 reglas** + manejo explícito de configuración vacía (`CONFIGURATION_EMPTY`), configuraciones parciales (`missing_roles`, `omitted_rules`) y completitud (`is_complete = true` con los 7 roles o con 6 roles si falta solo `GPU` y la `CPU` declara `igpu = true`):
     - Evaluables (16): `CPU_BOARD_SOCKET`, `CPU_BOARD_CHIPSET_MATRIX`, `RAM_BOARD_TYPE`, `RAM_CPU_TYPE`, `RAM_BOARD_CAPACITY`, `RAM_BOARD_SLOTS`, `RAM_BOARD_OC_SPEED`, `STORAGE_BOARD_M2_SLOTS`, `STORAGE_BOARD_SATA_PORTS`, `CASE_BOARD_FORM_FACTOR`, `CASE_GPU_LENGTH`, `CASE_PSU_LENGTH`, `PSU_GPU_RECOMMENDED_W`, `PSU_POWER_HEADROOM`, `VIDEO_OUTPUT`, `CPU_COOLER_INCLUDED`.
     - Explicitadas como **`NO_EVALUABLE`** con el lote actual (3): `CPU_BOARD_EXACT_BIOS`, `CASE_PSU_FORM_FACTOR`, `PSU_GPU_POWER_CONNECTORS`.
   - **Precedencia estricta de 4 estados**: `INCOMPATIBLE (4) > POR_VERIFICAR (3) > CONDICIONAL (2) > VERIFICADA (1)`.
   - **Separación de ejes**: `logical_conclusion` (`COMPATIBLE`, `CONFLICTO`, `CONDICIONAL`, `INDETERMINADO`, `NO_EVALUABLE`) separado de `evidence_quality` (`COMERCIAL_POR_VERIFICAR`, `MATRIZ_GENERICA_CHIPSET`, `CERTIFICADA`, `INSUFICIENTE`). Las condiciones de reglas `CONDICIONAL` se preservan siempre aunque otra regla eleve el estado global.
3. **Puente desacoplado (`backend/app/logic/engine.py`)**:
   - `PrologEngine.evaluate_compatibility(components, chipset_matrix=(), *, timeout_seconds=3.0)` implementado con **paridad semántica exacta** entre:
     - `JanusPrologEngine`: `smartpc_main:evaluate_configuration_json/3` con `threading.RLock()` y enlace parametrizado.
     - `SubprocessPrologEngine`: `smartpc_main:evaluate_stdin_json/0` pasando JSON por `stdin` (cero interpolación en CLI).
   - Defensas: máximo `32` componentes, `500` filas de matriz, `256 KiB` UTF-8, timeout acotado `(0, 10]s`, y excepciones estructuradas (`PrologEvaluationError`, `PrologTimeoutError`, `PrologPayloadTooLargeError`).
   - Ajuste colateral de aislamiento en `backend/app/main.py`: `create_app(settings=...)` registra `dependency_overrides[get_settings]` para que pruebas con `DATABASE_URL=None` no hereden el `backend/.env` local.
   - Actualizado `scripts/test.ps1` para ejecutar automáticamente todos los archivos `prolog/tests/*_test.pl`.

### 3.3. Pruebas de 4A

- **PLUnit**: `prolog/tests/compatibility_test.pl` (**9/9 passed**, 0 warnings, 0 choicepoints) + `prolog/tests/smoke_test.pl` (**3/3 passed**).
- **Pytest**: `backend/tests/unit/test_compatibility_engine.py` (**10/10 passed**): normalizadores, separación EAV/potencia, configuraciones vacía/parcial/conflictos/iGPU/condicionales, paridad Janus vs subproceso, cero contaminación bajo concurrencia (`ThreadPoolExecutor`), seguridad ante entradas con sintaxis Prolog maliciosa tratadas como datos inertes, límites de payload y timeout real, y adaptación completa sobre los 65 componentes + 100 filas de chipset reales del lote 1.

---

## 4. Fase 4B — API de evaluación del configurador

**Registro individual**: `docs/logs/fase-04b-api-configurador.md`
**Documentación de contratos**: `docs/api/README.md`

### 4.1. Diseño e implementación de 4B

- **Endpoint sin persistencia**: `POST /api/v1/configurator/evaluate` (registrado en `backend/app/api/v1/router.py` vía `backend/app/api/v1/routers/configurator.py`).
- **Esquemas y cardinalidad (`backend/app/schemas/configurator.py`)**:
  - `ConfigDict(extra="forbid")` rechaza con `422` cualquier campo manipulado por el cliente (ej. `unit_price_pen`, `compatible`).
  - Límite de `16` ítems por solicitud; `budget_pen` opcional en `Decimal` finito `(0, 999999.99]` con hasta 2 decimales.
  - Roles de ranura única (`CPU`, `PLACA`, `GPU`, `FUENTE`, `GABINETE`): máximo `1` componente y `quantity = 1`.
  - `RAM`: hasta `4` kits en total; `quantity` cuenta **kits publicados del catálogo**, nunca se multiplica `capacity_gb * modules`. Si faltan metadatos del kit, se informa explícitamente en `ram_kit_metadata.limitation_note` y `limitations`.
  - `ALMACENAMIENTO`: hasta `8` unidades en total combinables entre distintos discos.
  - Rechazo de `product_id` duplicados (`400 duplicate_product_id`).
- **Resolución en servidor (`backend/app/repositories/configurator_repository.py` + `backend/app/services/configurator_service.py`)**:
  - Consultas en lote (sin N+1) sobre `smartpc.productos`, categorías, marcas, imágenes, EAV y `compatibilidad_cpu_chipset`.
  - Rechazos públicos estables: `404 configurator_product_not_found`, `400 product_inactive`, `400 peripheral_not_allowed`, `400 product_role_mismatch`.
  - Subtotales, total `PEN`, `within_budget`, `budget_delta_pen` y `budget_excess_pen` calculados estrictamente en servidor con `Decimal`.
  - Toda evaluación lógica delegada a `PrologEngine` (sin duplicar reglas Prolog en Python), conservando `POR_VERIFICAR` y `limitations` comerciales.
- **Errores diferenciados (`backend/app/core/exceptions.py`)**:
  - `503 service_not_configured` (`DATABASE_URL` ausente).
  - `503 database_unavailable` (handler `SQLAlchemyError`, sin exponer SQL, DSN ni trazas).
  - `503 compatibility_engine_unavailable` (Prolog no disponible).
  - `504 compatibility_engine_timeout` (timeout de evaluación).
  - `502 compatibility_engine_error` (fallo técnico del motor; jamás se maquilla como compatible o lista vacía exitosa).
  - Corrección en `handle_validation_error`: usa `jsonable_encoder(exc.errors())` para serializar restricciones Pydantic `Decimal` sin errores.

### 4.2. Verificación ejecutada en 4B

1. **Unitarias (`backend/tests/unit/test_configurator_validation.py` — 5/5 passed)**: errores diferenciados (`503`/`504`/`502`), campos manipulados (`422`), duplicados/cardinalidad (`400`), aritmética `Decimal` exacta (`0.10 + 0.20 == 0.30`, exceso de `0.01 PEN`) y metadatos de kits RAM.
2. **Integración local PostgreSQL 17 + RLS + Prolog real (`backend/tests/integration/test_configurator_api_real_lot.py` — 1/1 passed)**: clúster aislado con migración del lote 1 + RLS + login no superusuario `smartpc_config_reader` (miembro de `smartpc_catalog_reader`) + SWI-Prolog real sobre los 111 productos + 1 producto inactivo insertado para la prueba (vacía, parcial, completa de 7 roles con `RAM quantity=2` + presupuesto excedido, conflicto AM5/LGA1700, 404/400 y cero fuga de notas privadas).
3. **Verificación HTTP en vivo contra Supabase remoto (`owigqwbyubyjctvikxga`)**:
   - Parcial real AM5 (`AMD Ryzen 5 7600` + `ASRock B650M Pro RS` + `Corsair Vengeance RGB DDR5 32GB`, `budget_pen = "3500.00"`) → `200 OK`, `POR_VERIFICAR`, `engine_mode = janus`, `total_pen = "2137.00"`, `within_budget = True`, `budget_delta_pen = "1363.00"`, `0` reglas `VERIFICADA`.
   - Conflicto real AM5 + placa LGA1700 → `200 OK`, `INCOMPATIBLE`, `CPU_BOARD_SOCKET` con `CONFLICTO` y `COMERCIAL_POR_VERIFICAR`.

---

## 5. Fase 4C — Configurador visual Angular (`/configurador`)

**Registro individual**: `docs/logs/fase-04c-configurador-angular.md`

### 5.1. Diseño e implementación de 4C

- **Navegación y rutas**: ruta `/configurador` registrada en `frontend/src/app/app.routes.ts`, enlace `Configurador` en `MainLayoutComponent` y acceso directo en `HomeComponent`.
- **Contratos y servicio HTTP**:
  - `frontend/src/app/models/configurator.model.ts`
  - `frontend/src/app/services/configurator-api.service.ts` (`POST /api/v1/configurator/evaluate`, sin acceso directo a Supabase).
- **Componente `ConfiguratorPageComponent`** (`frontend/src/app/features/configurator/configurator-page/{.ts,.html,.scss}`):
  - Presenta los 7 roles canónicos (`CPU`, `PLACA`, `RAM`, `ALMACENAMIENTO`, `GPU`, `FUENTE`, `GABINETE`) consumiendo únicamente productos activos vía `CatalogApiService.listProducts(...)` con búsqueda, ordenamiento, paginación y respaldo honesto `"Imagen no disponible"` ante imágenes rotas.
  - Selección temporal en memoria (aviso explícito sin guardado en cuenta ni compras/carrito/stock): elegir, sustituir, quitar, limpiar y ajustar cantidades respetando la cardinalidad real de 4B (`RAM` máx. 4 kits, `ALMACENAMIENTO` máx. 8 unidades).
  - Presupuesto opcional exacto en `PEN` con validación de formato (`^\d+(?:\.\d{1,2})?$`) y cálculo exacto en el servidor.
  - **Cancelación de respuestas obsoletas y anti-duplicados**: cada cambio en selección/presupuesto cancela la petición en vuelo (`Subscription.unsubscribe()`), incrementa secuencia (`latestEvaluateSeq`), marca el resultado previo como pendiente de recalcular (`evaluationStale = true`), deduplica firmas idénticas y evita reintentos infinitos en errores (botón manual `"Reintentar evaluación"`).
  - **Explicabilidad y accesibilidad**: iconos textuales + tonos diferenciados (no depende solo del color) distinguiendo `INCOMPATIBLE` (`✕`), `POR_VERIFICAR` (`?`, nunca insignia verde certificada), `CONDICIONAL` (`!`) y fallos técnicos del servidor/motor (`role="alert"` separado); pestañas de filtro por regla (`Todas`, `Conflictos`, `Condicionales`, `Por verificar`), desglose `PEN` con totales de kits RAM, condiciones, datos faltantes y diseño responsivo en escritorio y móvil (sin reglas visuales de Canchero).

### 5.2. Verificación ejecutada en 4C

1. **Pruebas unitarias Angular (`frontend/src/app/features/configurator/configurator.spec.ts` — 4/4 passed)**:
   - Selección/sustitución/eliminación con `POR_VERIFICAR` sin certificación verde falsa.
   - Tope de 4 kits RAM y visualización de metadatos de kit devueltos por servidor.
   - Cancelación de petición lenta/antigua al mutar la selección para evitar sobrescritura obsoleta.
   - Diferenciación de fallo del motor (`503 compatibility_engine_unavailable`) sin reintentos automáticos infinitos.
2. **Compilación de producción (`npm run build`)**: exitosa (`exit 0`, bundle inicial `406.20 kB` raw / `101.03 kB` transfer).
   - Advertencias no bloqueantes registradas: `catalog-list.component.scss` (`4.18 kB` > aviso `4.00 kB`) y `configurator-page.component.scss` (`6.12 kB` > aviso `4.00 kB`, bajo el límite de error `8.00 kB`).
3. **Flujo real en navegador (`http://localhost:4201/configurador` → FastAPI `127.0.0.1:8000` → `smartpc_fastapi_reader` → Supabase `owigqwbyubyjctvikxga` + SWI-Prolog `janus`)**:
   - **Carga inicial**: 7 roles visibles, 14 CPUs activos reales (`HTTP 200`), sin checkout/carrito/guardado.
   - **Selección parcial + conflicto real**: `AMD Ryzen 5 7600` (`PEN 899.00`) + `ASUS PRIME B760M-A WIFI D4` (`LGA1700`, `PEN 639.00`) → `✕ Incompatibilidad detectada` (`INCOMPATIBLE`), `Total referencial: PEN 1538.00`, pestaña `Conflictos (1)` mostrando `CPU_BOARD_SOCKET` (`AM5` vs `LGA1700`).
   - **Sustitución + armado completo de 7 roles + presupuesto (`5000.00 PEN`)**: reemplazo por `ASRock B650M Pro RS` (`AM5`, `PEN 689.00`) + `TeamGroup T-Force Delta RGB DDR5 32GB (2x16GB)` × **2 kits** (`Total RAM: 64 GB en 4 módulo(s)`, `PEN 1058.00`) + `Kingston NV2 1TB` (`PEN 239.00`) + `MSI GeForce RTX 4060 VENTUS 2X BLACK 8G OC` (`PEN 1399.00`) + `MSI MAG A650BN 650W` (`PEN 249.00`) + `Corsair 4000D Airflow` (`PEN 399.00`) → `? Por verificar (fichas comerciales)`, `Motor: janus`, `Completitud: Completa`, `Subtotal (8 unid.) PEN 4932.00`, `✓ Dentro del presupuesto (margen restante: PEN 68.00)` y 19 reglas evaluadas (confirmando `CPU_BOARD_EXACT_BIOS`, `CASE_PSU_FORM_FACTOR` y `PSU_GPU_POWER_CONNECTORS` como `No evaluable`).
   - **Responsividad y red**: móvil `390x844` sin desbordamiento horizontal, escritorio `1280x800` verificado, `0` errores de consola y `0` respuestas `4xx`/`5xx`. Los servidores temporales fueron detenidos al concluir.

---

## 6. Resumen global de la suite automatizada (`.\scripts\test.ps1`)

| Verificación | Resultado final | Detalle |
| :--- | :---: | :--- |
| **Ruff (`check` + `format --check`)** | **OK** | `All checks passed!`, `55 files already formatted` |
| **Pytest (`backend/tests`)** | **46/46 passed** | Unitarias (incl. 4A y 4B), integración PG 17 + RLS (catálogo, migración y configurador con Prolog real). 1 warning conocido de `StarletteDeprecationWarning` en `TestClient` |
| **SWI-Prolog PLUnit (`prolog/tests`)** | **12/12 passed** | `compatibility_test.pl` (`9/9`, 0 warnings) + `smoke_test.pl` (`3/3`) |
| **Angular Vitest (`frontend`)** | **9/9 passed** | `app.spec.ts` (`2/2`), `catalog.spec.ts` (`3/3`), `configurator.spec.ts` (`4/4`) |
| **Angular `npm run build`** | **OK (`exit 0`)** | 2 avisos no bloqueantes de tamaño SCSS > `4 kB` (ambos < `8 kB`) |

---

## 7. Inventario consolidado de archivos creados y modificados (3B–4C)

### Backend y Prolog
- `backend/.env` *(creado localmente en 3B, excluido de Git)*
- `backend/app/functional/compatibility_contract.py` *(creado en 4A)*
- `backend/app/logic/engine.py` *(extendido en 4A)*
- `backend/app/main.py` *(ajuste de `dependency_overrides[get_settings]` en 4A)*
- `backend/app/schemas/configurator.py` *(creado en 4B)*
- `backend/app/repositories/configurator_repository.py` *(creado en 4B)*
- `backend/app/services/configurator_service.py` *(creado en 4B)*
- `backend/app/api/v1/routers/configurator.py` *(creado en 4B)*
- `backend/app/api/v1/router.py` *(modificado en 4B)*
- `backend/app/core/exceptions.py` *(modificado en 4B: `SQLAlchemyError` → `503 database_unavailable` y `jsonable_encoder` en `422`)*
- `prolog/rules/compatibility.pl` *(creado en 4A)*
- `prolog/main.pl` *(modificado en 4A)*
- `prolog/tests/compatibility_test.pl` *(creado en 4A)*
- `backend/tests/unit/test_compatibility_engine.py` *(creado en 4A)*
- `backend/tests/unit/test_configurator_validation.py` *(creado en 4B)*
- `backend/tests/integration/test_configurator_api_real_lot.py` *(creado en 4B)*
- `scripts/test.ps1` *(modificado en 4A para descubrir y ejecutar todos los `*_test.pl`)*

### Frontend Angular
- `frontend/src/app/models/configurator.model.ts` *(creado en 4C)*
- `frontend/src/app/services/configurator-api.service.ts` *(creado en 4C)*
- `frontend/src/app/features/configurator/configurator-page/configurator-page.component.{ts,html,scss}` *(creados en 4C)*
- `frontend/src/app/features/configurator/configurator.spec.ts` *(creado en 4C)*
- `frontend/src/app/app.routes.ts` *(modificado en 4C)*
- `frontend/src/app/layouts/main-layout/main-layout.component.ts` *(modificado en 4C)*
- `frontend/src/app/features/home/home.component.html` *(modificado en 4C)*
- `frontend/src/styles.scss` *(modificado en 4C)*

### Documentación y registros
- `docs/integrations/supabase-smartpc.md` *(actualizado en 3B)*
- `prolog/README.md` *(actualizado en 4A)*
- `docs/architecture/compatibility-engine.md` *(creado en 4A)*
- `docs/api/README.md` *(actualizado en 4B)*
- `README.md` *(actualizado en 3B, 4A y 4C)*
- `docs/logs/fase-03b-conexion-runtime.md` *(creado en 3B)*
- `docs/logs/fase-04a-motor-compatibilidad.md` *(creado en 4A)*
- `docs/logs/fase-04b-api-configurador.md` *(creado en 4B)*
- `docs/logs/fase-04c-configurador-angular.md` *(creado en 4C)*
- `docs/logs/resumen-fases-3b-a-4c.md` *(este informe consolidado)*

---

## 8. Límites vigentes y siguiente paso recomendado

- **Sin persistencia de configuraciones ni usuarios**: la selección del configurador vive en memoria durante 4C; el modelo de usuarios y guardado en BD corresponde a las Fases **6A–6B**.
- **Sin recomendador por presupuesto ni panel cuantitativo**: las Fases **5A–5B** incorporarán recomendación declarativa por presupuesto en Prolog y análisis estadístico con NumPy sobre el catálogo real.
- **Datos del lote 1**: los 65 componentes activos mantienen fichas comerciales (`POR_VERIFICAR`), sin coolers dedicados ni registros certificados de revisión/BIOS/QVL.
- **Higiene operativa**: los servidores temporales utilizados en las comprobaciones en vivo quedaron detenidos y no se ejecutó ningún `git commit`, `git push`, `db push`, `create_all` ni despliegue remoto.
