# Documentación de la API — SmartPC

La API expone documentación interactiva generada automáticamente por FastAPI:

- **Swagger UI**: `http://127.0.0.1:8000/docs`
- **ReDoc**: `http://127.0.0.1:8000/redoc`
- **Esquema OpenAPI (JSON)**: `http://127.0.0.1:8000/openapi.json`

## Endpoints de sistema (Fase 1)

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/` | Metadatos básicos del servicio (`service`, `version`, `environment`, `status`, `docs_url`, `health_url`). |
| `GET` | `/api/v1/health` | Verificación de salud del backend y estado de subsistemas (`api`, `database`, `supabase`, `prolog`, `analytics`) sin exigir conexión activa a PostgreSQL ni a Supabase. |

## Endpoints públicos de lectura del catálogo (Fase 3)

Todos los endpoints del catálogo leen el esquema privado `smartpc` mediante SQLAlchemy/Psycopg usando DTOs públicos (excluyendo `costo_referencia`, columnas de actores y cualquier nota interna o metadato privado: `CATALOG_TECH_TYPE`, `CATALOG_TECH_STATUS`, `CATALOG_TECH_SOURCE`, `*_INTERNAL_NOTES`, `*_POWER_NOTES`, `*_VARIANT_NOTES`).

Si `DATABASE_URL` no está configurada en `backend/.env`, responden `503 Service Unavailable` con `{ "error": { "code": "service_not_configured", ... } }`.

| Método | Ruta | Parámetros principales | Descripción |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/catalog/categories` | — | Lista las categorías ordenadas de forma estable con rol canónico SmartPC (`CPU`, `PLACA`, `RAM`, `ALMACENAMIENTO`, `GPU`, `FUENTE`, `GABINETE` o `null` para periféricos) y conteo de productos activos. |
| `GET` | `/api/v1/catalog/brands` | `category` (slug o UUID, opcional) | Lista marcas con conteo de productos activos (opcionalmente acotadas a una categoría). |
| `GET` | `/api/v1/catalog/filters` | `category` (slug o UUID, opcional) | Devuelve facetas técnicas públicas tipadas (`TEXTO`, `NUMERO`, `BOOLEANO`) con sus valores distintos o rangos mínimos/máximos sobre productos activos. Excluye notas internas y metadatos privados. |
| `GET` | `/api/v1/catalog/products` | `q`, `category`, `brand`, `role`, `only_pc_components`, `min_price`, `max_price`, `attr_text`, `attr_bool`, `attr_min`, `attr_max`, `sort`, `page`, `page_size` | Listado paginado y determinista (`id ASC` como desempate) de productos activos con precios exactos en `PEN` (`Decimal` serializado como cadena de 2 decimales). |
| `GET` | `/api/v1/catalog/products/{identifier}` | `identifier` (UUID o slug) | Detalle de producto activo con galería (incluyendo `origen_url` y `aviso_url` sin copiar binarios) y ficha técnica EAV pública en estado `POR_VERIFICAR` o `SIN_FICHA`. |

### Parámetros técnicos tipados en `GET /api/v1/catalog/products`

- `attr_text=CODIGO:VALOR` (repetible): coincidencia insensible a mayúsculas sobre atributos `TEXTO` públicos.
- `attr_bool=CODIGO:true|false` (repetible): filtro booleano sobre atributos `BOOLEANO` públicos.
- `attr_min=CODIGO:NUMERO` y `attr_max=CODIGO:NUMERO` (repetibles): rango numérico exacto `Decimal` sobre atributos `NUMERO` públicos.
- `sort`: lista blanca fija (`name_asc`, `name_desc`, `price_asc`, `price_desc`, `newest`). Cualquier otro valor retorna `422`.
- Cualquier intento de filtrar por un código interno/privado o por un rango inválido (`min_price > max_price` o `attr_min > attr_max`) retorna `400 Bad Request` con código de error estructurado.

## Endpoint del configurador explicable (Fase 4B)

| Método | Ruta | Persistencia | Descripción |
| :--- | :--- | :---: | :--- |
| `POST` | `/api/v1/configurator/evaluate` | **Ninguna** (sin estado) | Valida productos activos y roles en servidor mediante consultas en lote, calcula precios y presupuesto exactos en `PEN` (`Decimal`) y delega el veredicto explicable al motor SWI-Prolog (Fase 4A). Admite configuraciones vacías, parciales o completas. |

### Contrato de entrada (`POST /api/v1/configurator/evaluate`)

```json
{
  "items": [
    { "product_id": "UUID", "role": "CPU", "quantity": 1 },
    { "product_id": "UUID", "role": "RAM", "quantity": 2 }
  ],
  "budget_pen": "3500.00"
}
```

- **Prohibición de campos extra**: `extra="forbid"` rechaza con `422` cualquier intento del cliente de inyectar precios, estados o compatibilidad.
- **Límite de solicitud**: máximo `16` ítems en `items`; `budget_pen` opcional en `(0, 999999.99]` con hasta 2 decimales exactos.
- **Cardinalidad por rol (alcance inicial)**:
  - Roles de ranura única (`CPU`, `PLACA`, `GPU`, `FUENTE`, `GABINETE`): máximo **1 componente** y `quantity = 1`.
  - `RAM`: hasta **4 kits en total** (`sum(quantity) <= 4`). Cada producto RAM representa un kit o unidad publicada del catálogo; `quantity` cuenta **kits**, nunca se multiplica `capacity_gb * modules`. Total GB = `kit_capacity_gb * quantity`; total módulos = `modules_per_kit * quantity`. Si faltan metadatos del kit, se informa explícitamente en `ram_kit_metadata.limitation_note` y `limitations`.
  - `ALMACENAMIENTO`: hasta **8 unidades en total** (`sum(quantity) <= 8`), permitiendo combinar distintos discos M.2 / SATA.
  - Se rechazan `product_id` duplicados (`400 duplicate_product_id`).

### Contrato de salida

- `overall_status`: `INCOMPATIBLE | POR_VERIFICAR | CONDICIONAL | VERIFICADA` (precedencia estricta de Prolog; las fichas comerciales del lote actual permanecen en `POR_VERIFICAR`).
- `is_complete` y `completeness_note`: indican explícitamente si están los 7 roles o si falta solo `GPU` con CPU que declara `igpu = true`; ningún rol faltante pasa inadvertido (`present_roles`, `missing_roles`, `omitted_rules`).
- `evaluation_scope` y `engine_mode` (`janus` o `subprocess`).
- `selected_items`: datos resueltos desde BD (incluye `unit_price_pen`, `subtotal_pen`, `review_status` y `ram_kit_metadata` para RAM).
- `pricing`: `currency="PEN"`, `subtotal_pen`, `total_pen`, `total_units`, y (si se envió `budget_pen`) `within_budget`, `budget_delta_pen` y `budget_excess_pen` calculados estrictamente con `Decimal`.
- `rules`: lista explicable devuelta por SWI-Prolog (`rule_code`, `status`, `logical_conclusion`, `evidence_quality`, `component_ids`, `roles`, `explanation`, `conditions`, `missing_data`).
- `conditions`, `missing_data` y `limitations`: acumulados públicos sin notas internas, metadatos privados, SQL, trazas ni rutas locales.

## Endpoints de asesoría por presupuesto y estadística descriptiva (Fase 5A)

| Método | Ruta | Persistencia | Descripción |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/v1/advisor/profiles` | **Ninguna** | Lista familias activas, perfiles activos (`EDICIÓN-DE-VIDEO`, `GAMING-CASUAL`, `PROGRAMACIÓN` preservando códigos/nombres exactos desde BD) y sus reglas orientativas de reparto (`reglas_presupuesto_perfil`), informando explícitamente `missing_budget_rule_roles` (`["ALMACENAMIENTO"]`). |
| `POST` | `/api/v1/advisor/recommend` | **Ninguna** | Ejecuta búsqueda declarativa acotada en SWI-Prolog (`prolog/rules/recommendation.pl`) sobre candidatos activos en céntimos enteros, reevalúa cada propuesta en servidor vía `ConfiguratorService` (`Decimal` `PEN`), y adjunta estadísticas descriptivas NumPy separando catálogo completo por rol y muestra de propuestas devueltas. |

### Contrato de entrada (`POST /api/v1/advisor/recommend`)

```json
{
  "profile_id": "caabe06c-c6fc-4fca-b05d-f872138b14b5",
  "budget_pen": "3500.00",
  "max_alternatives": 3
}
```

- `extra="forbid"`: prohíbe precios, puntuaciones o veredictos del cliente (`422`).
- `budget_pen`: obligatorio, `Decimal` finito en `(0, 999999.99]` con hasta 2 decimales.
- `max_alternatives`: entero acotado en `[1, 3]` (por defecto `3`).

### Contrato de salida y límites honestos

- `outcome`:
  - `PROPUESTAS_ENCONTRADAS`: búsqueda exhaustiva en el dominio activo con propuestas válidas.
  - `PROPUESTAS_PARCIALES_POR_LIMITE`: se devolvieron propuestas válidas, pero la búsqueda alcanzó un límite de candidatos, nodos (`max_nodes`) o tiempo.
  - `SIN_PROPUESTAS_EN_DOMINIO_EVALUADO`: búsqueda exhaustiva sin truncamiento demostró ausencia de solución dentro del presupuesto en el catálogo activo.
  - `SIN_PROPUESTAS_POR_LIMITE_BUSQUEDA`: límite alcanzado sin hallar propuestas (nunca afirma inexistencia en todo el catálogo).
  - `CATALOGO_INSUFICIENTE`: falta al menos un componente activo en alguno de los roles obligatorios.
- Cada propuesta incluye `proposal_label` (`Propuesta por verificar #N` sobre el lote comercial), `selection_items` (reutilizable directamente en `POST /api/v1/configurator/evaluate`), `evaluation` completa del configurador, `profile_compliance` (incluyendo aviso `cooler_cost_note` cuando la CPU no trae disipador), `budget_allocations` para los 7 roles (incluyendo `ALMACENAMIENTO` como `SIN_REGLA_CONFIGURADA` sin inventar porcentajes) y `selection_reasons`.
- `coverage`: candidatos originales/considerados por rol, `candidates_truncated`, `nodes_explored`, `max_nodes`, `valid_combinations_found`, `search_truncated`, `stop_reason`, `elapsed_ms`, `timeout_seconds` y `search_scope_note`.
- `analytics`: estadísticas descriptivas NumPy finitas (sin `NaN`/`Infinity`) separadas en `catalog_price_stats_by_role` (población completa de productos activos por rol) y `proposals_price_stats` (muestra de propuestas devueltas), manejando `MUESTRA_VACIA`, `MUESTRA_SINGULAR`, `MUESTRA_CONSTANTE` y `OK`.

## Convenciones de errores

Todas las respuestas de error siguen `{ "error": { "code": "...", "message": "..." } }`:

| HTTP | Código (`error.code`) | Motivo |
| :---: | :--- | :--- |
| `400` | `duplicate_product_id` | `product_id` repetido en `items`. |
| `400` | `role_cardinality_exceeded` / `invalid_role_quantity` | Excede cardinalidad o cantidad admitida para el rol. |
| `400` | `product_inactive` / `advisor_profile_inactive` | Producto o perfil existente pero inactivo (`activo = false`). |
| `400` | `peripheral_not_allowed` | Producto pertenece a categoría periférica no admitida en el configurador. |
| `400` | `product_role_mismatch` | El rol enviado no coincide con el rol canónico del producto en BD. |
| `400` | `evaluation_payload_too_large` / `recommendation_payload_too_large` | El payload serializado supera los límites defensivos del motor Prolog. |
| `404` | `product_not_found` / `configurator_product_not_found` / `advisor_profile_not_found` | Producto o perfil inexistente. |
| `422` | `validation_error` | UUID inválido, campos extra manipulados, presupuesto inválido o tipos erróneos. |
| `502` | `compatibility_engine_error` | Fallo de ejecución o salida inválida del motor Prolog (nunca se maquilla como compatible). |
| `503` | `service_not_configured` | `DATABASE_URL` no configurada en el entorno. |
| `503` | `database_unavailable` | Base de datos inaccesible o error SQLAlchemy (sin exponer SQL ni credenciales). |
| `503` | `compatibility_engine_unavailable` | Motor SWI-Prolog no disponible. |
| `504` | `compatibility_engine_timeout` | Evaluación Prolog excedió el límite de tiempo configurado. |
# Cuentas y configuraciones personales (Fase 6)

Además de los endpoints públicos descritos abajo, existen:

| Método/ruta bajo `/api/v1` | Entrada/resultado |
|---|---|
| POST `/auth/register` | email/password; informa confirmación pendiente o sesión si el proveedor la emite |
| POST `/auth/confirm` | verifica el código de confirmación del correo y establece las cookies de sesión |
| POST `/auth/login` | email/password; cookies HttpOnly y usuario público |
| GET `/auth/session` | usuario validado por Supabase Auth o 401 |
| POST `/auth/refresh` | renueva cookies, sin tokens en JSON |
| POST `/auth/logout` | cierra sesión local e intenta revocación remota; informa si el proveedor falló |
| GET `/configurations?offset=0` | hasta 20 selecciones propias, orden por fecha/ID |
| POST `/configurations` | `{name, selection: {items, budget_pen?}}`; 201 y guardado propio |
| GET `/configurations/{id}` | selección propia; 404 también para recursos ajenos |
| PUT `/configurations/{id}` | reemplaza nombre/selección propia y revalida catálogo/motor |
| DELETE `/configurations/{id}` | elimina solo selección propia; 204 |
| POST `/configurations/{id}/evaluate` | consulta y evalúa selección con datos vigentes |

Las mutaciones de cuenta/guardados requieren Origin dentro de CORS_ORIGINS y `X-SmartPC-Request: 1`; error 403 `csrf_rejected` si faltan. Las rutas privadas requieren cookies de sesión y devuelven 401 `authentication_required` ante ausencia/caducidad. El cliente comparte una renovación y reintenta una sola vez. No se aceptan propietario, precio ni veredicto del cliente. Errores de proveedor se traducen a respuestas públicas sin secretos. Los tokens no se devuelven en JSON; fuera de desarrollo/test las cookies requieren HTTPS.

La autorización efectiva de guardados reside también en RLS de `public.smartpc_configurations`; no se amplían permisos del catálogo. Guardar un borrador no lo certifica. Detalle/selección conservan IDs y cantidades, no un precio congelado. Ver ADR 0005 y los registros 6A/6B para la distinción entre pruebas controladas y proveedor real.

