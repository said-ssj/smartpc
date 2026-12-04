# Registro de Intervención — Fase 5B: Asesor por Presupuesto y Comparación Visual en Angular

- **Fecha**: 2026-12-03 (America/Lima)
- **Alcance ejecutado**: Implementación completa de Fase 5B según `docs/prompts/antigravity-fase-05b-asesor-angular.md`, sobre los contratos reales de Fase 5A y el configurador existente de Fase 4C. Sin usuarios, sin favoritos persistentes, sin guardado en cuenta ni `localStorage`, sin comercio, sin benchmarks ficticios, sin nuevas migraciones remotas, `db push`, `create_all`, commits ni despliegues.

---

## 1. Implementación realizada

1. **Ruta y navegación**:
   - Ruta `/asesor` añadida en `frontend/src/app/app.routes.ts`.
   - Enlace `Asesor` integrado en `MainLayoutComponent` (`frontend/src/app/layouts/main-layout/main-layout.component.ts`) y acceso directo en `HomeComponent` (`frontend/src/app/features/home/home.component.html`).
2. **Modelos estrictos y servicios HTTP / transferencia**:
   - `frontend/src/app/models/advisor.model.ts`: contratos TypeScript estrictos de solo lectura alineados con `GET /api/v1/advisor/profiles` y `POST /api/v1/advisor/recommend`.
   - `frontend/src/app/services/advisor-api.service.ts`: consumo exclusivo de FastAPI (`API_BASE_URL`), sin acceso directo a Supabase ni credenciales en el navegador.
   - `frontend/src/app/services/configurator-draft-transfer.service.ts`: estado temporal en memoria de un solo uso (`stage` / `peek` / `consume`) que transfiere únicamente `product_id`, `role`, `quantity` y `budgetPen` hacia `/configurador` (sin precios ni veredictos del asesor como autoridad, sin `localStorage` ni persistencia en BD).
3. **Pantalla `AdvisorPageComponent`** (`frontend/src/app/features/advisor/advisor-page/{.ts,.html,.scss}`):
   - Carga perfiles activos, rangos sugeridos y reglas orientativas exclusivamente desde `GET /api/v1/advisor/profiles`, informando los roles sin regla configurada (`ALMACENAMIENTO`) sin inventar porcentajes.
   - Validación monetaria exacta en `PEN` (`^\d+(?:\.\d{1,2})?$` en `(0, 999999.99]`), selector acotado de 1 a 3 alternativas y control de solicitudes repetidas.
   - Cancelación de peticiones en vuelo y marcado de resultados anteriores (`resultStale = true`) al cambiar perfil, presupuesto o cantidad de alternativas, deshabilitando `"Abrir en configurador"` sobre resultados vencidos.
   - Diferenciación explícita de todos los resultados y errores: `PROPUESTAS_ENCONTRADAS`, `PROPUESTAS_PARCIALES_POR_LIMITE`, `SIN_PROPUESTAS_EN_DOMINIO_EVALUADO`, `SIN_PROPUESTAS_POR_LIMITE_BUSQUEDA` (sin generalizar a inexistencia en todo el catálogo), `CATALOGO_INSUFICIENTE`, perfiles vacíos y errores técnicos del backend/BD/motor (`network_error`, `service_not_configured`, `database_unavailable`, `compatibility_engine_unavailable`, `compatibility_engine_timeout`, `compatibility_engine_error`).
   - Tarjetas `"Propuesta por verificar #N"` (nunca certificación verde sobre fichas comerciales ni promesas de rendimiento por precio), condiciones, datos faltantes, aviso de refrigeración no incluida (`cooler_cost_note`), reparto orientativo con `ALMACENAMIENTO` visible (`Sin regla configurada en BD`) y respaldo honesto `"Sin imagen"` ante enlaces rotos.
   - Tabla de **Comparación directa** (hasta 3 propuestas) comparando únicamente magnitudes homogéneas con unidades explícitas (`PEN`, `GB` por kits, estado, condiciones, disipador y diferencias por rol marcadas con `Difiere`; ausentes como `"Dato ausente"`, sin score global ni barras de rendimiento).
   - Tablas separadas de **Estadísticas descriptivas NumPy (`PEN`)**: `MUESTRA_PROPUESTAS_RETORNADAS` frente a `Población del catálogo activo completo por rol (PEN)`, con conteo de válidos/totales/faltantes, estado de muestra y limitaciones visibles.
4. **Recepción en `ConfiguratorPageComponent`** (`frontend/src/app/features/configurator/configurator-page/`):
   - Al inicializar `/configurador`, consume el estado de `ConfiguratorDraftTransferService`, muestra aviso explícito de transferencia y dispara una evaluación **nueva e independiente** contra `POST /api/v1/configurator/evaluate`, hidratando los 7 roles con los datos y precios autoritativos devueltos por el servidor.
   - **Incidente detectado y corregido durante verificación en vivo**: en la primera corrida en navegador se observó que el resumen del perfil bajo el formulario no se actualizaba al cambiar `<select>` porque `selectedProfile` leía `profileControl.value` (no reactivo a `computed()`). Se introdujo la señal reactiva `selectedProfileId`, se corrigió `onParamChanged()` y se añadió prueba de regresión en `advisor.spec.ts`.

---

## 2. Archivos creados y modificados

### Creados
- `frontend/src/app/models/advisor.model.ts`
- `frontend/src/app/services/advisor-api.service.ts`
- `frontend/src/app/services/configurator-draft-transfer.service.ts`
- `frontend/src/app/features/advisor/advisor-page/advisor-page.component.ts`
- `frontend/src/app/features/advisor/advisor-page/advisor-page.component.html`
- `frontend/src/app/features/advisor/advisor-page/advisor-page.component.scss`
- `frontend/src/app/features/advisor/advisor.spec.ts`
- `docs/logs/fase-05b-asesor-angular.md`

### Modificados
- `frontend/src/app/app.routes.ts`
- `frontend/src/app/layouts/main-layout/main-layout.component.ts`
- `frontend/src/app/features/home/home.component.html`
- `frontend/src/app/features/configurator/configurator-page/configurator-page.component.ts`
- `frontend/src/app/features/configurator/configurator-page/configurator-page.component.html`
- `README.md`

---

## 3. Verificación ejecutada

### A. Compilación y pruebas automatizadas
- **`npm run build` (`frontend/`)**: exitoso (`exit 0`, bundle inicial `440.69 kB` raw / `107.71 kB` transfer).
  - **Avisos conservados sin alterar presupuestos de `angular.json`**: `catalog-list.component.scss` (`4.18 kB` > `4.00 kB`) y `configurator-page.component.scss` (`6.12 kB` > `4.00 kB`, bajo límite de error `8.00 kB`). **`advisor-page.component.scss` no generó ningún aviso** (quedó por debajo de `4.00 kB`).
- **`.\scripts\test.ps1`**:
  - **Ruff (`check` + `format --check`)**: `All checks passed!`, `63 files already formatted`.
  - **Pytest (`backend/tests`)**: **52/52 passed** (1 warning conocido de `StarletteDeprecationWarning`).
  - **SWI-Prolog PLUnit**: **18/18 passed** (`compatibility_test.pl` `9/9`, `recommendation_test.pl` `6/6`, `smoke_test.pl` `3/3`).
  - **Angular Vitest (`frontend`)**: **13/13 passed** (`4/4` archivos, incluyendo `4/4` en `advisor.spec.ts`: carga de perfiles + reactividad al cambiar perfil + validación monetaria + comparación con faltantes + tablas NumPy separadas; diferenciación entre búsqueda truncada, cero propuestas y timeout `504`; cancelación de petición obsoleta y bloqueo de transferencia vencida; transferencia solo de IDs/cantidades a `/configurador` provocando `POST /evaluate` independiente con precios actualizados del servidor).

### B. Verificación real en navegador (`http://localhost:4201/asesor` y `/configurador`)
- **Entorno real usado en la sesión de navegador**: ante la indisponibilidad temporal de conectividad IPv6 saliente hacia `db.owigqwbyubyjctvikxga.supabase.co:5432` en la red local al momento de esta corrida (`TcpTestSucceeded: False`), la prueba de navegador se ejecutó contra una instancia temporal aislada de PostgreSQL 17 cargada con el **paquete real completo de 111 productos (`rya-lot1-real-20261203.json`) + migración de seguridad RLS + rol lector no superusuario `smartpc_e2e_reader` (miembro de `smartpc_catalog_reader`)**, servida por FastAPI (`127.0.0.1:8000`) y **SWI-Prolog real (`janus`)**, más Angular (`localhost:4201`). Todos los procesos temporales y el clúster aislado fueron detenidos y limpiados al finalizar.
- **Escenarios verificados en vivo**:
  1. **Carga de perfiles**: los 3 perfiles reales (`Edición de video`, `Gaming casual`, `Programación`) cargados desde FastAPI (`HTTP 200`), aviso explícito de `ALMACENAMIENTO` sin rango en BD, sin controles de compras ni guardado.
  2. **`Programación` @ `3500.00 PEN`**: `Propuestas por verificar encontradas` (`EXHAUSTED`, `Truncamiento: No`, `11 332` nodos, `4 130` válidas, `1311 ms`), 3 propuestas (`PEN 3443.00`, `3463.00`, `3483.00`), `ALMACENAMIENTO` en `Sin regla configurada en BD`, comparación directa con diferencias resaltadas (`PLACA` y `ALMACENAMIENTO`) y 2 tablas NumPy separadas (`MUESTRA_PROPUESTAS_RETORNADAS` vs `Población del catálogo activo completo por rol`).
  3. **Invalidación obsoleta + presupuesto inviable (`Gaming casual` @ `1500.00 PEN`)**: al editar parámetros se mostró `Resultados anteriores` y quedaron deshabilitados los botones `Abrir en configurador`; al consultar `1500.00` devolvió `✕ Sin propuestas en el dominio evaluado` (`14` nodos, `63 ms`, `Muestra vacía` en propuestas manteniendo estadísticas del catálogo).
  4. **Búsqueda limitada (`Gaming casual` @ `4500.00 PEN`)**: `! Propuestas parciales por límite de búsqueda` (`MAX_NODES_REACHED`, `Truncamiento: Sí`, `15 000` nodos, `2436 ms`), 3 propuestas (`PEN 4003.00`, `4002.00`, `4023.00`).
  5. **Transferencia a `/configurador`**: clic en `Abrir en configurador` sobre `#1` navegó a `/configurador`, mostró `Transferencia desde el asesor`, ejecutó un `POST /api/v1/configurator/evaluate` nuevo (`HTTP 200`), hidrató los 7 roles exactos y mostró `PEN 4003.00` (`margen PEN 497.00`), `? Por verificar (fichas comerciales)`, `Completitud: Completa` y `Evaluación por regla (19)`.
  6. **Fallo real del backend**: con FastAPI detenido, `/asesor` mostró el panel de error `Error al cargar perfiles (network_error)` con botón `Reintentar carga de perfiles`, sin perfiles falsos ni mensaje engañoso de «sin propuestas».
  7. **Móvil (`390x844`), teclado y auditoría de red**: sin desbordamiento horizontal (`body/main = 375.2px`, tablas con scroll interno en `.table-wrap`), navegación por `Tab` verificada en todos los controles del formulario, `0` errores de consola y `0` solicitudes directas a Supabase API/SDK (una imagen externa histórica de RYA Storage mostró respaldo honesto `Sin imagen`).

---

## 4. Límites vigentes antes de redactar Fase 6A

- Toda selección del asesor y del configurador permanece únicamente en memoria; no existen usuarios, sesiones ni configuraciones guardadas en BD (Fases **6A–6B**).
- La prueba de navegador con datos reales usó una copia local aislada en PostgreSQL 17 + RLS del lote real validado de 111 productos debido a la falta temporal de IPv6 local hacia `db.owigqwbyubyjctvikxga.supabase.co:5432`; el tramo remoto con `smartpc_fastapi_reader` ya fue validado en 3B/4B/4C y podrá repetirse sobre `/asesor` al restablecerse IPv6 o al configurar el pooler IPv4 oficial desde el Dashboard de Supabase.
