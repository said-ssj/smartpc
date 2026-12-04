# Registro Detallado — Fase 2B: Preparación de Migración Reducida y Verificación Local

- **Fecha**: 2026-12-03 (America/Lima)
- **Proyecto**: SmartPC (`C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc`)
- **Fuentes revisadas**:
  - `docs/migration/revision-rya-2026-12-03.md`
  - `database/source/rya-review-2026-12-03.json` (metadatos y conteos exactos de `rasudbiaxwyoojxxdutz`)
  - `ProductTechnicalData.java` y `LegacyProductTechnicalReader.java` en `C:\Users\alvar\Documents\Codex\2026-12-03\new-chat\work\rya-tech-source` (commit `f762bb4c9bac0cb362b38f1a3c2c74a8fa6594e0`)
  - Habilidades locales `supabase` y `supabase-postgres-best-practices`, más ayuda real de `supabase migration --help` (`Supabase CLI 2.120.0`).
- **Estado**: Artefactos de Fase 2B completos y verificados en PostgreSQL 17.11 local independiente con fixtures sintéticos. **No** se ha ejecutado exportación real contra `rasudbiaxwyoojxxdutz` ni migración remota a Supabase.

---

## 1. Decisiones arquitectónicas principales (ADR 0002)

Documentadas formalmente en `docs/decisions/0002-phase2b-reduced-schema-and-migration-contract.md`:

1. **Esquema destino privado `smartpc`**:
   - Separado de `public` y sin reutilizar el nombre `rya`.
   - Servido mediante FastAPI + SQLAlchemy/Psycopg; autenticación e identidad diferidas a una fase posterior.
   - Funciones SQL definidas con `SECURITY INVOKER` y `SET search_path = ''`.
2. **Primer lote reducido a 12 tablas** (frente a 112 tablas de `rya`):
   - `categorias`, `marcas`, `tipos_producto`, `productos`, `imagenes_producto`, `atributos_tecnicos`, `atributos_categoria`, `valores_atributo_producto`, `familias_perfil_asesoria`, `perfiles_asesoria`, `reglas_presupuesto_perfil` y `compatibilidad_cpu_chipset`.
3. **Reglas de contrato y trazabilidad**:
   - Filtro de publicación: `activo AND vendible AND NOT is_deleted` en productos y `NOT is_deleted` en dependencias y EAV.
   - Cierre de dependencias por IDs incluyendo ancestros recursivos de categorías (`parent_id`) ordenados topológicamente de raíz a hoja.
   - Conservación de UUID originales y timestamps `created_at`/`updated_at`; exclusión estricta por lista blanca de `costo_referencia`, `created_by`, `updated_by`, `deleted_by`, `deleted_at`, `is_deleted`, `vendible`, `requiere_serie`, `requiere_envio` y todas las tablas comerciales/personales.
   - Precio contractual en `NUMERIC(12, 2)` y `decimal.Decimal` (nunca `float`); `moneda_referencia = 'PEN'` documentada como convención del backend Java (sin atribuirla a una columna inexistente en `rya.productos`).
   - Imágenes preservadas por URL HTTPS con clasificación automática de procedencia (`SUPABASE_ORIGEN_RYA`, `UNSPLASH_REQUIERE_REVISION`, `GOOGLE_THUMBNAIL_REQUIERE_REVISION`, `EXTERNA_REQUIERE_REVISION`) sin descargar binarios remotos.
   - Matriz `compatibilidad_cpu_chipset` etiquetada explícitamente con `alcance_referencia = 'MATRIZ_GENERICA_CHIPSET'` y `origen_esquema = 'rya'`.
   - Catálogo conserva los 111 elegibles (incluidos periféricos), mientras el configurador mapea únicamente los 65 componentes principales a 7 roles propios de SmartPC (`CPU`, `PLACA`, `RAM`, `ALMACENAMIENTO`, `GPU`, `FUENTE`, `GABINETE`), sin inventar productos de refrigeración.
   - Preservación en ADR 0002 de los 8 defectos de `PcBuilderServiceImpl` (Java) a evitar en fases posteriores (incluyendo precedencia `INCOMPATIBLE > POR_VERIFICAR > CONDICIONAL > VERIFICADA`).

---

## 2. Archivos creados y modificados

### Documentación y ADR
- `docs/decisions/0002-phase2b-reduced-schema-and-migration-contract.md` (creado)
- `docs/migration/ryatech-migration-plan.md` (actualizado con tabla de estado real por hito y procedimiento operativo)
- `README.md` (actualizado únicamente en estado actual, referencias ADR y pendientes)
- `docs/logs/fase-02b-preparacion-migracion.md` (este registro)

### SQL versionado y políticas (`database/`)
- `database/schema/001_smartpc_catalog_schema.sql` (esquema declarativo de referencia de las 12 tablas + índices + checks + trigger `validar_categoria_parent`)
- `database/migrations/20261203020000_create_smartpc_catalog_lot1.sql` (migración aditiva versionada con formato `YYYYMMDDHHMMSS_<nombre>.sql`, sin `DROP` ni `TRUNCATE`)
- `database/functions/validar_categoria_parent.sql` (función adaptada con `SECURITY INVOKER` y `SET search_path = ''`)
- `database/policies/README.md` (política de esquema privado y guía RLS para fases futuras)

### Normalización funcional, roles y procedencia (`backend/app/functional/`)
- `backend/app/functional/component_roles.py`: `ComponentRole`, `CategoryClassification` y `classify_category()` (mapeo puro por slug/nombre de las 14 categorías reales).
- `backend/app/functional/technical_dictionary.py`: diccionario completo de familias/campos desde `ProductTechnicalData.java` y equivalencias legacy desde `LegacyProductTechnicalReader.java` (`cache_l3_kb -> l3_mb`, `potencia_base_w`, unidades `MHz`, `MT/s`, `GB`, `W`, `mm`), separación explícita de `PowerMetricKind` y filtros de notas internas (`is_internal_attribute_code`, `is_public_filter_code`).
- `backend/app/functional/provenance.py`: `VerificationStatus`, `combine_verification_statuses()`, `resolve_commercial_review_status()` (nunca eleva `CATALOG_TECH_` a `VERIFICADA`), `classify_image_url()`, `to_exact_decimal()`, `extract_single_eav_value()` y `normalize_eav_row()`.

### Exportador solo lectura e importador seguro (`backend/app/migration/` y `scripts/`)
- `backend/app/migration/contract.py`: listas blancas `ALLOWED_SOURCE_COLUMNS` / `TARGET_COLUMNS`, columnas prohibidas `FORBIDDEN_COLUMNS`, guardas `assert_safe_target_dsn()` (bloqueo incondicional de `rasudbiaxwyoojxxdutz` y hosts remotos en Fase 2B) y `assert_expected_source_dsn()`, orden topológico de categorías, hashing SHA-256 canónico y validación completa `validate_lot_bundle()`.
- `backend/app/migration/exporter.py`: consultas `SELECT` estáticas parametrizadas dentro de una única transacción `REPEATABLE READ READ ONLY`, cierre de dependencias por IDs, conteo de omisiones, manifiesto con diferencias respecto a la línea base 2026-12-03, modo `dry-run` por defecto y equivalente en memoria para pruebas.
- `backend/app/migration/importer.py`: aplicación opcional de la migración aditiva (bloqueando sentencias `DROP`/`TRUNCATE`), validación previa del paquete/manifiesto/hashes, modo `dry-run` real con `ROLLBACK`, carga atómica idempotente `ON CONFLICT (id) DO UPDATE` en orden de dependencias y reporte de conteos post-carga.
- `scripts/export-rya-lot1.ps1` y `scripts/import-local-lot1.ps1`: envoltorios PowerShell basados en `$PSScriptRoot`, `dry-run` por defecto y sin impresión de secretos.

### Pruebas automatizadas (`backend/tests/`)
- `backend/tests/unit/test_functional_normalization.py` (8 pruebas)
- `backend/tests/unit/test_migration_contract_and_exporter.py` (3 pruebas)
- `backend/tests/integration/test_local_postgres_migration.py` (1 prueba integral contra PostgreSQL 17.11 efímero local)

---

## 3. Entorno verificado, comandos y resultados de pruebas

### Estado de infraestructura local detectada
- **Docker Desktop**: demonio detenido (`npipe:////./pipe/dockerDesktopLinuxEngine` no disponible).
- **PostgreSQL 17.11 local**: instalado en `C:\Program Files\PostgreSQL\17\bin\` (`psql`, `initdb`, `pg_ctl`). Para no tocar el servicio local del puerto `5432` ni requerir credenciales o privilegios administrativos, la prueba de integración levanta un clúster PostgreSQL 17.11 completamente efímero en un puerto libre de `127.0.0.1` dentro de `pytest tmp_path`, crea dos bases independientes (`rya_fixture_source` y `smartpc_local_target`) y detiene el clúster en el `finally`.
- **Acceso remoto a RYA (`rasudbiaxwyoojxxdutz`)**: no disponible en las cuentas MCP conectadas (`supabase_mcp.list_projects` solo lista otro proyecto no relacionado, que no se tocó) ni en variables de entorno locales. Por tanto, la extracción real de las 111 filas queda documentada como paso operativo pendiente.

### Incidentes encontrados y resueltos durante las pruebas
1. `pg_ctl start` en Windows no acepta `-k ''` (sockets Unix) y hereda pipes de `stdout`/`stderr` si se usa `capture_output=True`; se ajustó a `-h 127.0.0.1 -p <puerto>` con `DEVNULL` (manteniendo el log en archivo con `-l`).
2. La guarda inicial `"DROP " in sql_text.upper()` detectó falsamente el comentario `-- Seguro y repetible (sin DROP CASCADE...)`; se refinó para ignorar comentarios `--` y validar `\b(DROP|TRUNCATE)\b` sobre SQL efectivo.
3. Ajustes menores de formato/lint de Ruff (`E501`, `SIM102`, `SIM117`).

### Resultado final de `.\scripts\test.ps1`
- **Ruff (`check` + `format --check`)**: `All checks passed!`, `40 files already formatted`.
- **Pytest**: **24/24 pruebas aprobadas** (12 de Fase 1 + 12 nuevas de Fase 2B):
  - Exclusión de productos eliminados, inactivos y no vendibles; conservación de periféricos en catálogo.
  - Conservación de ancestros de categorías, marcas, tipos y atributos referenciados.
  - Ausencia de `costo_referencia` y columnas de personas/actores (`created_by`, `updated_by`, `deleted_by`, `deleted_at`).
  - Integridad de EAV (exactamente 1 valor tipado en Python y en `CHECK` de PostgreSQL).
  - Precisión exacta `Decimal` (`1299.95` PEN) y conversión exacta `cache_l3_kb -> l3_mb` (`/ 1024`).
  - Rechazo de fichas comerciales como `VERIFICADA` y propagación correcta de `POR_VERIFICAR`.
  - Rechazo de RYA (`rasudbiaxwyoojxxdutz`) y hosts Supabase remotos como destino de escritura.
  - Rechazo de `rya-review-2026-12-03.json` como paquete de exportación (evitando confundir metadatos con datos).
  - En PostgreSQL 17.11 real: exportación `REPEATABLE READ READ ONLY`, aplicación de migración, `dry-run` con 0 filas persistidas (`ROLLBACK`), primera carga exacta contra manifiesto, segunda carga idempotente preservando filas ajenas no relacionadas y validación del trigger anticlilos `validar_categoria_parent`.
- **SWI-Prolog PLUnit**: **3/3 pruebas aprobadas**.
- **Angular Vitest**: **2/2 pruebas aprobadas**.
- **Nota**: persiste el aviso conocido de depreciación `StarletteDeprecationWarning` (`TestClient`/`httpx`); no se modificaron versiones de dependencias.

---

## 4. Exclusiones y limitaciones vigentes

- **Excluidos del primer lote**: esquema `public.*`, tablas en cuarentena (`especificaciones_cpu`, `cpu_soporte_memoria`, `revisiones_placa`, `versiones_bios`, `compatibilidad_cpu_placa`, `evidencias_dato_producto`, `fuentes_tecnicas`, `benchmarks_cpu`) y todo dominio comercial/privado (`usuarios`, `pedidos`, `pagos`, `carritos`, `envios`, `existencias`, `configuraciones_pc` existentes, etc.).
- **Limitaciones honestas**:
  1. No se han exportado filas reales desde `rasudbiaxwyoojxxdutz` porque no hay credenciales de lectura disponibles en esta sesión (no se solicitaron por chat).
  2. No se ha creado proyecto Supabase remoto ni aplicado migraciones remotas.
  3. No se han implementado todavía modelos SQLAlchemy, endpoints de catálogo, motor Prolog ni pantallas nuevas en Angular.
  4. No se realizó `git commit` ni `git push`, preservando el árbol de trabajo preexistente.
