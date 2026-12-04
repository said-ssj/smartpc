# Plan de Migración desde RYA-Tech hacia SmartPC

## 1. Estado actual por hito (actualizado en Fase 3 — 2026-12-03)

| Hito | Estado | Evidencia / Artefacto |
| :--- | :--- | :--- |
| **1. Revisión de fuentes (SQL + Java)** | **Completada** | `docs/migration/revision-rya-2026-12-03.md` y `database/source/rya-review-2026-12-03.json` (solo metadatos y conteos agregados del proyecto `rasudbiaxwyoojxxdutz` y commit Java `f762bb4c9bac0cb362b38f1a3c2c74a8fa6594e0`). |
| **2. Contrato de esquema reducido y normalización** | **Completado** | ADR `docs/decisions/0002-phase2b-reduced-schema-and-migration-contract.md`, módulos puros en `backend/app/functional/` (`component_roles.py`, `technical_dictionary.py`, `provenance.py`). |
| **3. Esquema local e importador idempotente** | **Probado con fixtures y datos reales** | Migración e importador existentes verificados en PostgreSQL 17 local independiente; ver `docs/logs/fase-02c-extraccion-real.md`. |
| **4. Extracción real de filas desde RYA (`rasudbiaxwyoojxxdutz`)** | **Completada mediante el conector de Codex** | Instantánea única `REPEATABLE READ READ ONLY`, 12 tablas permitidas; `database/backups/rya-lot1-real-20261203.json` validado con el contrato existente, incluyendo 111 productos, 179 imágenes y 938 valores EAV. No se necesitó una DSN del origen. |
| **5. Carga real en destino local independiente** | **Verificada; clúster de prueba detenido** | Dry-run con cero filas persistidas; primera y segunda carga con conteos idénticos al manifiesto e igualdad de todas las columnas. La base de verificación no está configurada como base activa de la aplicación. |
| **6. Proyecto Supabase remoto y migración remota** | **Completado con autorización explícita** | SmartPC `owigqwbyubyjctvikxga`: 12 tablas privadas con RLS, lote real cargado y todas las filas/columnas comparadas. MCP de Antigravity conectado a `owigqwbyubyjctvikxga`. Falta provisionar login backend (`smartpc_catalog_reader`) y `DATABASE_URL` en `backend/.env`. |
| **7. Modelos SQLAlchemy, API de catálogo y catálogo Angular** | **Completado y verificado localmente con el lote real** | `backend/app/models/catalog.py`, `/api/v1/catalog/*`, UI Angular (`/catalogo` y `/catalogo/:identifier`) probados contra PostgreSQL 17.11 + RLS + `smartpc_catalog_reader` sobre los 111 productos reales; conexión runtime remota pendiente de `DATABASE_URL`. Ver `docs/logs/fase-03-catalogo.md`. |
| **8. Motor Prolog, NumPy avanzado, autenticación y configurador** | **Pendiente** | Se abordarán en fases posteriores. |

---

## 2. Principios obligatorios

- **No inventar estructura ni datos de RYA-Tech**: toda decisión se apoya en `database/source/rya-review-2026-12-03.json` y el commit Java inspeccionado (`f762bb4c9bac0cb362b38f1a3c2c74a8fa6594e0`).
- **No modificar el proyecto RYA original (`rasudbiaxwyoojxxdutz`)**: estrictamente de solo lectura (`REPEATABLE READ READ ONLY`); el importador bloquea automáticamente cualquier DSN que contenga el ref de RYA.
- **No mezclar `public` en el primer lote**: el backend vigente opera sobre `rya`; `public` queda como referencia histórica separada.
- **Separar datos comerciales de evidencia técnica verificada**: las 68 fichas comerciales `CATALOG_TECH_` activas permanecen en estado `POR_VERIFICAR`. Las tablas normalizadas históricas (`especificaciones_cpu`, `revisiones_placa`, `evidencias_dato_producto`, etc.) permanecen en cuarentena porque solo cubren productos eliminados.
- **Respetar el alcance funcional**: excluir comercio electrónico (carrito, pedidos, pagos, facturación, envíos, inventario operativo) y todos los datos personales o identidades de clientes.

---

## 3. Procedimiento de ejecución (Fases 2B → 3+)

> **Actualización Fase 2C:** la extracción y prueba local con datos reales ya se ejecutaron. El procedimiento anterior de DSN permanece como alternativa para futuras extracciones, no como un bloqueo vigente. Consultar `docs/logs/fase-02c-extraccion-real.md`. En una base vacía, `-ApplySchema` no prepara tablas si falta `-Execute`: preparar el esquema explícitamente antes del dry-run de datos.

### Fase 2B — Ya implementada y verificada localmente con fixtures
1. Definir el esquema privado `smartpc` reducido a 12 tablas (ADR 0002) sin `costo_referencia`, columnas de actores ni tablas comerciales.
2. Implementar diccionario de atributos técnicos, roles canónicos de SmartPC (`CPU`, `PLACA`, `RAM`, `ALMACENAMIENTO`, `GPU`, `FUENTE`, `GABINETE`) y reglas puras de procedencia en `backend/app/functional/`.
3. Implementar exportador solo lectura (`backend/app/migration/exporter.py` / `scripts/export-rya-lot1.ps1`) con transacción `REPEATABLE READ READ ONLY`, cierre de dependencias por IDs, lista blanca de columnas y manifiesto con hashes SHA-256.
4. Implementar importador seguro e idempotente (`backend/app/migration/importer.py` / `scripts/import-local-lot1.ps1`) con bloqueo del ref RYA, modo `dry-run` con `ROLLBACK` y carga repetible `ON CONFLICT (id) DO UPDATE`.
5. Verificar DDL, triggers (`validar_categoria_parent`), checks EAV, precisión `Decimal` (`PEN`), rollback de `dry-run` e idempotencia en PostgreSQL 17.11 local independiente.

### Siguiente paso operativo pendiente (cuando exista acceso de solo lectura local a RYA)
1. Definir localmente en la sesión de PowerShell la variable `RYA_READONLY_DATABASE_URL` apuntando con usuario de solo lectura al proyecto `rasudbiaxwyoojxxdutz` (nunca guardar en Git).
2. Ejecutar primero en `dry-run` para revisar conteos y diferencias frente a la línea base 2026-12-03:
   ```powershell
   .\scripts\export-rya-lot1.ps1
   ```
3. Persistir el paquete en `database/backups/` (excluido de Git):
   ```powershell
   .\scripts\export-rya-lot1.ps1 -Execute
   ```
4. Ejecutar primero `dry-run` y luego importación real contra un PostgreSQL local propio (por ejemplo, una base local `smartpc_dev` distinta de RYA):
   ```powershell
   .\scripts\import-local-lot1.ps1 -BundlePath .\database\backups\<archivo>.json -TargetDsn "postgresql://..." -ApplySchema
   .\scripts\import-local-lot1.ps1 -BundlePath .\database\backups\<archivo>.json -TargetDsn "postgresql://..." -ApplySchema -Execute
   ```
5. Verificar que los conteos destino coinciden exactamente con `manifest.counts_by_table` y repetir una segunda carga para confirmar idempotencia real.

### Fases posteriores (pendientes)
- Aprobación explícita de proyecto Supabase remoto independiente y revisión de seguridad/advisors.
- Modelos SQLAlchemy mapeados al esquema `smartpc` (sin `create_all`) y endpoints `/api/v1/` del catálogo de lectura.
- Integración del motor de compatibilidad en SWI-Prolog (respetando la precedencia `INCOMPATIBLE > POR_VERIFICAR > CONDICIONAL > VERIFICADA` y evitando los defectos documentados de `PcBuilderServiceImpl`).
- Análisis cuantitativo con NumPy sobre datos realmente disponibles (sin inventar benchmarks) y pantallas Angular.

---

## 4. Equivalencia arquitectónica prevista (RYA-Tech → SmartPC)

| RYA-Tech (Java / Spring Boot) | SmartPC (Python / FastAPI) | Ubicación en SmartPC |
| :--- | :--- | :--- |
| Spring Boot Controllers | FastAPI Routers | `backend/app/api/v1/routers/` |
| Java Services | Python Services | `backend/app/services/` |
| Java Repositories | Python Repositories | `backend/app/repositories/` |
| Java Entities | SQLAlchemy Models (futuro) | `backend/app/models/` |
| Java DTOs | Pydantic Schemas | `backend/app/schemas/` |
| `ProductTechnicalData` / `LegacyProductTechnicalReader` | Normalización funcional pura | `backend/app/functional/` |
| `application.properties` / YAML | Pydantic Settings y `.env` | `backend/app/core/config.py` |
| JUnit | Pytest (+ HTTPX / PostgreSQL local) | `backend/tests/` |
| Maven (`pom.xml`) | `pyproject.toml` y gestor `uv` (`uv.lock`) | `backend/pyproject.toml` |
