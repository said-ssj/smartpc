# Registro de Intervención — Fase 4C: Configurador Visual Angular

- **Fecha**: 2026-12-03
- **Alcance ejecutado**: Implementación completa del configurador visual Angular en `/configurador` según `docs/prompts/antigravity-fase-04c-configurador-angular.md`, conectado exclusivamente a FastAPI (`/api/v1/catalog/products` y `/api/v1/configurator/evaluate`). Sin usuarios, sin guardado en cuenta, sin compras/checkout/stock, sin recomendaciones automáticas, sin reglas de Canchero, sin cambios remotos de esquema ni commits.

---

## 1. Implementación realizada

1. **Ruta y navegación**:
   - Ruta `/configurador` registrada en `frontend/src/app/app.routes.ts`.
   - Enlace `Configurador` añadido a `MainLayoutComponent` (`frontend/src/app/layouts/main-layout/main-layout.component.ts`) y acceso directo en `HomeComponent` (`frontend/src/app/features/home/home.component.html`).
2. **Contratos TypeScript y servicio HTTP**:
   - `frontend/src/app/models/configurator.model.ts`: interfaces estrictas de solo lectura alineadas con el contrato REST de Fase 4B.
   - `frontend/src/app/services/configurator-api.service.ts`: `evaluate()` vía `HttpClient` hacia `POST ${API_BASE_URL}/api/v1/configurator/evaluate`, sin acceso directo a Supabase ni credenciales de BD.
3. **Componente `ConfiguratorPageComponent`** (`frontend/src/app/features/configurator/configurator-page/`):
   - **7 roles canónicos**: `CPU`, `PLACA`, `RAM` (hasta 4 kits), `ALMACENAMIENTO` (hasta 8 unidades), `GPU`, `FUENTE` y `GABINETE`.
   - **Selector conectado al catálogo real**: reutiliza `CatalogApiService.listProducts({ role, only_pc_components: true, q, sort, page, page_size: 8 })` con búsqueda, ordenamiento, paginación, estados de carga/vacío/error y respaldo honesto `"Imagen no disponible"` (con `origen_url`) ante imágenes rotas.
   - **Selección en memoria**: elegir, sustituir, quitar, ajustar cantidades según la cardinalidad de 4B y limpiar selección; aviso explícito `"Selección temporal en memoria · sin guardado en cuenta ni compras"`.
   - **Presupuesto opcional en `PEN`**: validación de formato exacto (`^\d+(?:\.\d{1,2})?$`) en cliente y cálculo exacto en servidor con `Decimal`.
   - **Protección contra respuestas antiguas y solicitudes duplicadas**:
     - Al mutar la selección o el presupuesto, cancela cualquier petición en vuelo (`Subscription.unsubscribe()`), incrementa secuencia (`latestEvaluateSeq`) y marca el resultado previo como pendiente de recalcular (`evaluationStale = true`).
     - Deduplica firmas de payload idénticas y nunca ejecuta reintentos automáticos infinitos en errores (ofrece botón manual `"Reintentar evaluación"`).
   - **Presentación explicable y accesible**:
     - Distingue con iconos textuales y tonos diferenciados (no solo color):
       - `INCOMPATIBLE` (`✕ Incompatibilidad detectada`)
       - `POR_VERIFICAR` (`? Por verificar (fichas comerciales)` — nunca muestra insignia verde de compatibilidad certificada)
       - `CONDICIONAL` (`! Compatible con condiciones`)
       - Errores de backend/motor (`role="alert"` separado con código exacto como `compatibility_engine_unavailable`, `compatibility_engine_timeout`, `database_unavailable`, `service_not_configured`).
     - Muestra completitud, roles faltantes, subtotal/total/desglose `PEN`, metadatos de kits RAM (`Total RAM: X GB en Y módulo(s)`), condiciones, datos faltantes, limitaciones y filtros por regla (`Todas`, `Conflictos`, `Condicionales`, `Por verificar`).
     - Diseño propio de SmartPC responsivo en escritorio y móvil (`<= 960px` y `<= 640px`).

---

## 2. Archivos creados y modificados

### Creados
- `frontend/src/app/models/configurator.model.ts`
- `frontend/src/app/services/configurator-api.service.ts`
- `frontend/src/app/features/configurator/configurator-page/configurator-page.component.ts`
- `frontend/src/app/features/configurator/configurator-page/configurator-page.component.html`
- `frontend/src/app/features/configurator/configurator-page/configurator-page.component.scss`
- `frontend/src/app/features/configurator/configurator.spec.ts`
- `docs/logs/fase-04c-configurador-angular.md`

### Modificados
- `frontend/src/app/app.routes.ts`
- `frontend/src/app/layouts/main-layout/main-layout.component.ts`
- `frontend/src/app/features/home/home.component.html`
- `frontend/src/styles.scss` (utilidades compartidas `.panel`, `.field`, `.alert`, `.state-box`, `.btn--ghost-danger`, `.sr-only` y foco visible en botones)
- `README.md`

---

## 3. Verificación ejecutada

### A. Build y pruebas automatizadas
1. **`npm run build` (`frontend/`)**: exitoso (código `0`, bundle inicial `406.20 kB` raw / `101.03 kB` transfer).
   - **Advertencias registradas (no bloqueantes)**: `catalog-list.component.scss` (`4.18 kB` vs aviso `4.00 kB`) y `configurator-page.component.scss` (`6.12 kB` vs aviso `4.00 kB`; por debajo del límite de error `8.00 kB`).
2. **`.\scripts\test.ps1` (suite integral del monorepo)**:
   - **Ruff (`check` + `format --check`)**: `All checks passed!`, `55 files already formatted`.
   - **Pytest (`backend/tests`)**: **46/46 passed** (1 warning conocido de `StarletteDeprecationWarning` en `TestClient`).
   - **SWI-Prolog PLUnit**: `compatibility_test.pl` (**9/9 passed**, 0 warnings) y `smoke_test.pl` (**3/3 passed**).
   - **Angular Vitest**: **9/9 passed** (`3/3` archivos, incluyendo 4/4 tests nuevos en `configurator.spec.ts`: selección/sustitución/eliminación sin certificación falsa, tope de 4 kits RAM + metadatos del servidor, cancelación de respuesta lenta/antigua y diferenciación de fallo del motor 503/504 sin reintentos infinitos).

### B. Verificación en navegador de extremo a extremo (Angular → FastAPI → `smartpc_fastapi_reader` → Supabase `owigqwbyubyjctvikxga` + SWI-Prolog real)
Servidores temporales ejecutados durante la prueba (`uvicorn 127.0.0.1:8000` y `ng serve localhost:4201`, detenidos al finalizar):
- **Carga inicial (`/configurador`)**: 7 roles visibles, 14 CPUs activos cargados desde FastAPI (`HTTP 200`), sin botones de carrito/compra/guardado.
- **Selección parcial + conflicto real**:
  - CPU `AMD Ryzen 5 7600` (`PEN 899.00`) → `POR_VERIFICAR`, `Motor: janus`, `Completitud: Parcial / incompleta`, `Total referencial: PEN 899.00`.
  - + Placa `ASUS PRIME B760M-A WIFI D4` (`LGA1700`, `PEN 639.00`) → `✕ Incompatibilidad detectada` (`INCOMPATIBLE`), `Total referencial: PEN 1538.00`; pestaña `Conflictos (1)` mostró `CPU_BOARD_SOCKET` explicando el cruce `AM5` vs `LGA1700` sobre datos comerciales.
- **Sustitución + armado completo de 7 roles + presupuesto (`5000.00 PEN`)**:
  - Sustituida placa por `ASRock B650M Pro RS` (`AM5`, `PEN 689.00`) → conflicto resuelto (`Conflictos (0)`).
  - `TeamGroup T-Force Delta RGB DDR5 32GB (2x16GB)` ajustada a **2 kits** → desglose exacto `Total RAM: 64 GB en 4 módulo(s) (32 GB / 2 mód. por kit)` (`PEN 1058.00`).
  - Completados `Kingston NV2 1TB` (`PEN 239.00`), `MSI GeForce RTX 4060 VENTUS 2X BLACK 8G OC` (`PEN 1399.00`), `MSI MAG A650BN 650W` (`PEN 249.00`) y `Corsair 4000D Airflow` (`PEN 399.00`).
  - Resultado final: `? Por verificar (fichas comerciales)` (insignia informativa, nunca verde certificada), `Motor: janus`, `Completitud: Completa`, `Subtotal (8 unid.) PEN 4932.00`, `✓ Dentro del presupuesto (margen restante: PEN 68.00)`, y las 19 reglas evaluadas incluyendo las 3 no evaluables (`CPU_BOARD_EXACT_BIOS`, `CASE_PSU_FORM_FACTOR`, `PSU_GPU_POWER_CONNECTORS`).
- **Responsividad y consola**: verificado en móvil `390x844` (sin desbordamiento horizontal) y escritorio `1280x800`; **0 errores de consola** y **0 errores `4xx`/`5xx`** en FastAPI (peticiones obsoletas canceladas limpiamente en cliente al cambiar selección rápidamente).

---

## 4. Límites vigentes antes de decidir Fase 5A

- El configurador conserva la selección únicamente en memoria (el guardado persistente y la autenticación pertenecen a Fase 6A–6B).
- No existe aún motor de recomendación automática por presupuesto ni panel estadístico NumPy en la UI (Fases 5A–5B).
- Los 65 componentes activos del lote 1 siguen con fichas comerciales (`POR_VERIFICAR`) y sin coolers dedicados ni registros certificados de BIOS/QVL.
