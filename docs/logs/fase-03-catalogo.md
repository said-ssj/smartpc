# Registro Detallado — Fase 3: Catálogo SmartPC (FastAPI + SQLAlchemy + Angular)

- **Fecha**: 2026-12-03 (America/Lima)
- **Proyecto**: SmartPC (`C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc`)
- **Proyecto Supabase verificado por MCP (solo lectura)**: `SmartPC` (`owigqwbyubyjctvikxga`, `ACTIVE_HEALTHY`, PostgreSQL `17.12`, organización `alejandro's Org`).
- **Estado de conexión runtime**:
  - **Antigravity MCP**: conectado y verificado contra `owigqwbyubyjctvikxga` (esquema `smartpc`, 12 tablas con RLS y conteos exactos confirmados por `list_tables`).
  - **Runtime FastAPI (`DATABASE_URL`)**: **pendiente**. No existe `backend/.env` ni un login PostgreSQL provisionado miembro de `smartpc_catalog_reader`. No se utilizó `postgres`, no se expuso `smartpc` a `anon`/`authenticated` y no se solicitaron secretos por chat.
- **Límites respetados**:
  - No se escribió sobre RYA (`rasudbiaxwyoojxxdutz`), no se ejecutó `db push`, no se modificaron migraciones ni tablas remotas, no se implementó carrito/pagos/pedidos/inventario, no se usó `create_all`, no se copiaron binarios de imágenes y no se realizó `git commit` ni `git push`.

---

## 1. Archivos creados y modificados

### Backend (FastAPI + SQLAlchemy + Pydantic v2)
- **`backend/app/core/database.py`** (actualizado): normalización `postgresql://` / `postgres://` → `postgresql+psycopg://`, helper `reset_engine()` para pruebas aisladas e inyección de `Settings` en `get_db_session()`. Mantiene inicialización perezosa sin DDL ni `create_all` y responde `503 service_not_configured` cuando falta `DATABASE_URL`.
- **`backend/app/functional/technical_dictionary.py`** (actualizado): añadida función pura `is_private_attribute_code()` que excluye de **todos** los DTOs públicos los metadatos privados (`CATALOG_TECH_TYPE`, `CATALOG_TECH_STATUS`, `CATALOG_TECH_SOURCE`), notas internas (`*_INTERNAL_NOTES`), notas de potencia (`*_POWER_NOTES`) y notas de variante (`*_VARIANT_NOTES`), preservando atributos públicos legítimos (`*_MEMORY_TYPE`, `*_DRIVE_TYPE`, etc.).
- **`backend/app/models/catalog.py` y `backend/app/models/__init__.py`** (creado/actualizado): 12 modelos SQLAlchemy 2.0 mapeados explícitamente con `__table_args__ = {"schema": "smartpc"}` reflejando exactamente las columnas, tipos (`UUID`, `Numeric(12, 2)`, `Numeric(18, 4)`, `CHAR(3)`, `DateTime(timezone=True)`) y relaciones del esquema remoto `owigqwbyubyjctvikxga`.
- **`backend/app/schemas/catalog.py`** (creado): DTOs públicos Pydantic v2 (`CategoryListResponse`, `BrandListResponse`, `TechnicalFiltersResponse`, `ProductListResponse`, `ProductDetailResponse`, `TechnicalSheetDto`, `PublicTechnicalAttributeDto`, `ProductImageDto`) con serialización exacta de `Decimal` (`PEN` con 2 decimales).
- **`backend/app/repositories/catalog_repository.py`** (creado): consultas SQLAlchemy en lote sin N+1 (`GROUP BY`, `joinedload`, `selectinload`, `EXISTS` parametrizados y comprobación en lote de fichas públicas por página), ordenamiento determinista mediante lista blanca estática (`_SORT_CLAUSES` con desempate `Producto.id ASC`) sin interpolar columnas ni ordenamientos libres en SQL.
- **`backend/app/services/catalog_service.py`** (creado): validación estricta de rangos `Decimal` y filtros técnicos tipados (`attr_text`, `attr_bool`, `attr_min`, `attr_max`), rechazo explícito `400` ante filtros sobre atributos privados o rangos invertidos, reutilización de `classify_category()` y `normalize_eav_row()`, preservación de `POR_VERIFICAR` (nunca `VERIFICADA`) en fichas comerciales y `SIN_FICHA` en productos sin EAV público, y avisos de procedencia de URLs en galería.
- **`backend/app/api/v1/routers/catalog.py` y `backend/app/api/v1/router.py`** (creado/actualizado): endpoints públicos de lectura:
  - `GET /api/v1/catalog/categories`
  - `GET /api/v1/catalog/brands`
  - `GET /api/v1/catalog/filters`
  - `GET /api/v1/catalog/products`
  - `GET /api/v1/catalog/products/{identifier}` (UUID o slug)

### Frontend (Angular 22 standalone, estilo SmartPC)
- **`frontend/src/app/models/catalog.model.ts`** (creado): contratos TypeScript estrictos alineados con la API v1.
- **`frontend/src/app/services/catalog-api.service.ts`** (creado): servicio `HttpClient` sobre `API_BASE_URL`.
- **`frontend/src/app/features/catalog/catalog-list/`** (creado): listado paginado con Reactive Forms (búsqueda, alcance PC/periféricos, rol canónico SmartPC, categoría, marca dinámica, rango de precios `PEN`, ordenamiento y filtros técnicos públicos tipados al elegir categoría), estados explícitos de carga, vacío, error y `503` (sin productos ficticios de respaldo) y manejo de imágenes no disponibles sin sustitución engañosa.
- **`frontend/src/app/features/catalog/product-detail/`** (creado): vista de detalle por slug o UUID con galería interactiva, aviso por origen de URL (incluidas las referencias al Storage de RYA), manejo honesto de enlaces rotos y tabla de ficha técnica pública EAV con estado `Por verificar` o `Sin ficha técnica` (sin inventar atributos ni incluir carrito/compra).
- **`frontend/src/app/layouts/main-layout/`**, **`frontend/src/app/features/home/`**, **`frontend/src/app/app.routes.ts`** y **`frontend/src/styles.scss`** (actualizados): navegación `Inicio` / `Catálogo`, rutas `/catalogo` y `/catalogo/:identifier`, y estilos compartidos `.pill` / `.btn` respetando la estética técnica propia de SmartPC.

### Pruebas y documentación
- **`backend/tests/unit/test_catalog_service_validation.py`** (creado): 3 pruebas unitarias de aislamiento de códigos privados, validación de filtros/rangos inválidos y respuesta `503 service_not_configured`.
- **`backend/tests/integration/test_catalog_api_real_lot.py`** (creado): 3 pruebas de integración contra un clúster PostgreSQL 17.11 local efímero con ambas migraciones aplicadas (`create_smartpc_catalog_lot1` + `secure_smartpc_catalog_access`), RLS habilitado, login restringido `smartpc_app_test` miembro de `smartpc_catalog_reader` (sin superusuario ni `BYPASSRLS`) y cargado con el paquete real validado `database/backups/rya-lot1-real-20261203.json` (111 productos, 14 categorías, 38 marcas, 179 imágenes, 938 EAV).
- **`frontend/src/app/features/catalog/catalog.spec.ts`** y **`frontend/src/app/app.spec.ts`** (creado/actualizado): 5 pruebas Vitest cubriendo shell, listado, precios `PEN`, estado `503` sin fallback ficticio, detalle `SIN_FICHA` e imagen rota (`SUPABASE_ORIGEN_RYA`).
- **`docs/api/README.md`**, **`docs/migration/ryatech-migration-plan.md`** y **`README.md`** (actualizados).

---

## 2. Verificaciones ejecutadas y distinción local vs. remoto

### Pruebas locales ejecutadas (con paquete real de 111 productos en PostgreSQL 17.11 + RLS)
- **Compilación Angular (`npm run build`)**: exitosa (`362.02 kB` inicial; aviso informativo menor de presupuesto de estilos de componente en `catalog-list.component.scss`: `4.18 kB` vs `4.00 kB`).
- **`.\scripts\test.ps1`**:
  - **Ruff (`check` + `format --check`)**: `All checks passed!`, `47 files already formatted`.
  - **Pytest**: **30/30 pruebas aprobadas** (12 Fase 1 + 12 Fase 2B + 6 Fase 3), verificando:
    - 14 categorías, 38 marcas, 111 productos activos (65 componentes PC + 46 periféricos).
    - Paginación estable en 6 páginas (`page_size=20`) sin duplicados ni omisiones.
    - Filtros por rol, categoría, rango `Decimal` de precios, ordenamiento y filtros técnicos tipados.
    - Aislamiento total de notas internas (`CATALOG_TECH_MOUSE_INTERNAL_NOTES`, `CATALOG_TECH_MOUSE_VARIANT_NOTES`, `CATALOG_TECH_BOARD_INTERNAL_NOTES`, `CATALOG_TECH_CPU_POWER_NOTES`, `CATALOG_TECH_GPU_POWER_NOTES`) y metadatos privados (`CATALOG_TECH_TYPE`, `CATALOG_TECH_STATUS`, `CATALOG_TECH_SOURCE`) tanto en `/filters` como en `/products/{identifier}`.
    - Fichas comerciales en `POR_VERIFICAR` y periféricos sin EAV (`teclados`) en `SIN_FICHA` con `atributos: []`.
    - Rechazo `400` de filtros privados/inválidos, `422` de ordenamientos no permitidos, `404` de slugs inexistentes y `503` cuando falta `DATABASE_URL`.
  - **SWI-Prolog PLUnit**: **3/3 aprobadas**.
  - **Angular Vitest**: **5/5 aprobadas**.

### Integración remota pendiente (Angular → FastAPI → Supabase `owigqwbyubyjctvikxga`)
- **No ejecutada todavía** porque falta provisionar el login PostgreSQL dedicado miembro de `smartpc_catalog_reader` y configurar su `DATABASE_URL` en `backend/.env` (excluido de Git).
- Una vez provisionado ese login y configurado `backend/.env`, bastará iniciar `.\scripts\start-backend.ps1` y `.\scripts\start-frontend.ps1` y navegar a `http://localhost:4200/catalogo` para validar el flujo completo contra Supabase remoto.
