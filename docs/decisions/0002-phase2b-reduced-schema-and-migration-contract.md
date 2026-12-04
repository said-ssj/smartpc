# ADR 0002: Esquema reducido `smartpc`, contrato del primer lote y reglas de migración (Fase 2B)

- **Estado**: Aceptado
- **Fecha**: 2026-12-03
- **Referencias**:
  - Revisión de origen: `docs/migration/revision-rya-2026-12-03.md`
  - Evidencia de metadatos: `database/source/rya-review-2026-12-03.json` (proyecto `rasudbiaxwyoojxxdutz`, solo lectura)
  - Fuente Java inspeccionada: `https://github.com/said-ssj/RYA-Tech` commit `f762bb4c9bac0cb362b38f1a3c2c74a8fa6594e0`

---

## 1. Contexto

La revisión de **RYA-Tech** confirmó que el backend vigente opera sobre el esquema `rya` (112 tablas) y no sobre `public` (9 tablas y 1 vista sin coincidencia exacta por ID, SKU ni nombre normalizado con `rya`). Copiar las 112 tablas arrastraría comercio electrónico fuera de alcance, datos personales de clientes, tablas vacías (`tipos_componente`, `benchmarks_cpu`, `reglas_compatibilidad`, `reglas_motor_pc`) y datos técnicos normalizados que hoy solo apuntan a productos eliminados.

SmartPC necesita un esquema independiente, limpio y reproducible para el **primer lote del catálogo**, separando estrictamente datos comerciales pendientes de revisión de evidencia técnica certificada.

---

## 2. Decisión de esquema y frontera de acceso

1. **Esquema privado `smartpc`**:
   - Todas las tablas del dominio residen en el esquema `smartpc` (independiente de `public` y sin reutilizar el nombre `rya`).
   - El acceso de aplicación se realiza a través de **FastAPI + SQLAlchemy/Psycopg**.
   - Siguiendo las mejores prácticas de seguridad de Supabase/PostgreSQL, el esquema privado no otorga `USAGE` ni privilegios a `anon`/`authenticated`. Si en una fase posterior se expusiera alguna tabla por Data API, deberá habilitarse RLS con políticas explícitas y vistas con `security_invoker = true`.
   - Las funciones SQL propias se definen con `SECURITY INVOKER` y `SET search_path = ''` (corrigiendo el aviso `0011_function_search_path_mutable` observado en RYA).
2. **Autenticación, identidad y configuraciones de usuario**:
   - Se posponen para una fase posterior. No se importan `usuarios`, `roles`, `permisos`, `sesiones_usuario`, `favoritos` ni `configuraciones_pc` existentes.
3. **Gestión de esquema**:
   - Migraciones SQL versionadas en `database/migrations/` (formato `YYYYMMDDHHMMSS_<nombre>.sql`, compatible con Supabase CLI) y referencia declarativa en `database/schema/`.
   - Prohibido utilizar `SQLAlchemy Base.metadata.create_all()`.

---

## 3. Contrato del primer lote (12 tablas reducidas)

Orden estricto de dependencias para exportación e importación:

1. `smartpc.categorias` (ancestros ordenados de raíz a hoja)
2. `smartpc.marcas`
3. `smartpc.tipos_producto`
4. `smartpc.productos`
5. `smartpc.imagenes_producto`
6. `smartpc.atributos_tecnicos`
7. `smartpc.atributos_categoria`
8. `smartpc.valores_atributo_producto`
9. `smartpc.familias_perfil_asesoria`
10. `smartpc.perfiles_asesoria`
11. `smartpc.reglas_presupuesto_perfil`
12. `smartpc.compatibilidad_cpu_chipset` (referencia genérica etiquetada explícitamente)

### 3.1. Filtro de publicación en origen (`rya`)

- **`rya.productos`**: `activo = TRUE AND vendible = TRUE AND is_deleted = FALSE` (línea base 2026-12-03: **111** elegibles = **65** componentes principales de PC + **46** periféricos).
- **Tablas dependientes y auxiliares**:
  - `rya.categorias`: cierre recursivo de todas las categorías activas del catálogo y todos sus ancestros `parent_id` con `is_deleted = FALSE`.
  - `rya.marcas` y `rya.tipos_producto`: únicamente IDs referenciados por productos elegibles y con `is_deleted = FALSE`.
  - `rya.imagenes_producto`: filas con `is_deleted = FALSE` cuyo `producto_id` pertenece al conjunto elegible.
  - `rya.valores_atributo_producto`: filas con `is_deleted = FALSE` cuyo `producto_id` es elegible y cuyo `atributo_id` corresponde a un atributo no eliminado.
  - `rya.atributos_categoria`: filas con `is_deleted = FALSE` para categorías incluidas y atributos no eliminados.
  - `rya.atributos_tecnicos`: cierre de IDs referenciados por `valores_atributo_producto` elegibles o `atributos_categoria` incluidos, con `is_deleted = FALSE`.
  - `rya.familias_perfil_asesoria` y `rya.perfiles_asesoria`: `activo = TRUE AND is_deleted = FALSE`.
  - `rya.reglas_presupuesto_perfil`: reglas cuyos `perfil_id` pertenecen a los perfiles incluidos.
  - `rya.compatibilidad_cpu_chipset`: 100 filas de referencia genérica socket/generación/chipset (sin columna `is_deleted` en origen).

### 3.2. Columnas permitidas por tabla y columnas excluidas

| Tabla destino | Columnas copiadas del origen | Columnas añadidas en SmartPC | Columnas del origen excluidas |
| :--- | :--- | :--- | :--- |
| `smartpc.categorias` | `id`, `parent_id`, `nombre`, `slug`, `acronimo`, `posicion`, `created_at`, `updated_at` | — | `created_by`, `updated_by`, `deleted_at`, `deleted_by`, `is_deleted` |
| `smartpc.marcas` | `id`, `nombre`, `slug`, `logo_url`, `descripcion`, `created_at`, `updated_at` | — | `created_by`, `updated_by`, `deleted_at`, `deleted_by`, `is_deleted` |
| `smartpc.tipos_producto` | `id`, `codigo`, `descripcion`, `created_at`, `updated_at` | — | `created_by`, `updated_by`, `deleted_at`, `deleted_by`, `is_deleted` |
| `smartpc.productos` | `id`, `categoria_id`, `marca_id`, `tipo_id`, `sku`, `nombre`, `slug`, `descripcion`, `precio_base`, `activo`, `created_at`, `updated_at` | `moneda_referencia` (`'PEN'`, contrato documental) | `costo_referencia`, `vendible`, `requiere_serie`, `requiere_envio`, `created_by`, `updated_by`, `deleted_at`, `deleted_by`, `is_deleted` |
| `smartpc.imagenes_producto` | `id`, `producto_id`, `url`, `texto_alternativo`, `posicion`, `principal`, `created_at`, `updated_at` | `origen_url` (clasificación de procedencia) | `created_by`, `updated_by`, `deleted_at`, `deleted_by`, `is_deleted` |
| `smartpc.atributos_tecnicos` | `id`, `codigo`, `nombre`, `tipo_dato`, `unidad`, `filtrable`, `created_at`, `updated_at` | — | `created_by`, `updated_by`, `deleted_at`, `deleted_by`, `is_deleted` |
| `smartpc.atributos_categoria` | `id`, `categoria_id`, `atributo_id`, `obligatorio`, `orden`, `created_at`, `updated_at` | — | `created_by`, `updated_by`, `deleted_at`, `deleted_by`, `is_deleted` |
| `smartpc.valores_atributo_producto` | `id`, `producto_id`, `atributo_id`, `valor_texto`, `valor_numero`, `valor_booleano`, `created_at`, `updated_at` | — | `created_by`, `updated_by`, `deleted_at`, `deleted_by`, `is_deleted` |
| `smartpc.familias_perfil_asesoria` | `id`, `codigo`, `nombre`, `descripcion`, `icono`, `posicion`, `activo`, `created_at`, `updated_at` | — | `is_deleted` |
| `smartpc.perfiles_asesoria` | `id`, `familia_id`, `codigo`, `nombre`, `descripcion`, `prioridad_cpu`, `prioridad_gpu`, `ram_minima_gb`, `requiere_gpu_dedicada`, `presupuesto_sugerido_min`, `presupuesto_sugerido_max`, `activo`, `created_at`, `updated_at` | — | `is_deleted` |
| `smartpc.reglas_presupuesto_perfil` | `id`, `perfil_id`, `tipo_componente_codigo`, `porcentaje_min`, `porcentaje_max`, `obligatorio`, `prioridad`, `created_at` | — | — |
| `smartpc.compatibilidad_cpu_chipset` | `id`, `socket`, `generacion`, `chipset`, `requiere_actualizacion`, `created_at` | `alcance_referencia` (`'MATRIZ_GENERICA_CHIPSET'`), `origen_esquema` (`'rya'`) | — |

### 3.3. Políticas transversales del contrato

- **IDs y trazabilidad**: se conservan los UUID originales (`id`) en las 12 tablas para garantizar trazabilidad e importación idempotente (`ON CONFLICT (id) DO UPDATE`). No se importan IDs de actores humanos (`created_by`, `updated_by`, `deleted_by`).
- **Timestamps y soft delete**: se preservan `created_at` y `updated_at` (`timestamptz`) del origen. Las filas eliminadas lógicamente (`is_deleted = TRUE`) se filtran en extracción y no entran al esquema destino del primer lote.
- **Precio contractual y moneda**:
  - `precio_base` se almacena como `NUMERIC(12, 2)` (`CHECK (precio_base > 0)`) y se procesa siempre con `decimal.Decimal` en Python (nunca `float`).
  - La moneda `PEN` proviene del backend Java de RYA-Tech (donde el código de negocio opera en soles peruanos); `rya.productos` **no posee** columna de moneda. En `smartpc.productos` se añade `moneda_referencia CHAR(3) NOT NULL DEFAULT 'PEN'` documentando explícitamente que es convención de contrato y no un atributo extraído de `rya.productos`.
- **Exclusión de `costo_referencia` y PII**: `costo_referencia` (dato comercial interno de margen) y todas las columnas/tablas de usuarios, clientes, pedidos, pagos, carritos, envíos, sesiones y soporte quedan excluidas por lista blanca estricta.
- **URLs, descripciones y notas internas**:
  - Se conservan `descripcion` y las URLs HTTPS de `imagenes_producto` y `CATALOG_TECH_SOURCE` sin descargar binarios remotos en esta fase.
  - Cada imagen se clasifica automáticamente según su host (`SUPABASE_ORIGEN_RYA`, `UNSPLASH_REQUIERE_REVISION`, `GOOGLE_THUMBNAIL_REQUIERE_REVISION`, `EXTERNA_REQUIERE_REVISION`) para facilitar la auditoría de licencias previa a publicación.
  - Los códigos internos (`*_INTERNAL_NOTES`, `*_POWER_NOTES`, `*_VARIANT_NOTES` y metadatos `CATALOG_TECH_TYPE/STATUS/SOURCE`) se preservan en EAV para trazabilidad, pero el diccionario de normalización los excluye de filtros públicos (`public_filterable = False`) y separa explícitamente las notas internas de la vista pública.
- **Catálogo vs. Configurador (roles canónicos de SmartPC)**:
  - El catálogo conserva los **111** productos elegibles (incluyendo periféricos: teclados, micrófonos, mouse, audífonos).
  - El configurador mapea únicamente los **65** componentes principales de PC mediante un vocabulario propio de SmartPC (`ComponentRole`), que **no** proviene de `rya.tipos_componente` (vacía en origen):
    - `procesadores` → `CPU`
    - `placas-madre` → `PLACA`
    - `memorias-ram` → `RAM`
    - `almacenamiento` → `ALMACENAMIENTO`
    - `tarjetas-graficas` → `GPU`
    - `fuentes-de-poder` → `FUENTE`
    - `gabinetes` → `GABINETE`
  - No se inventan productos de refrigeración (`COOLER`) ni se excluyen silenciosamente los periféricos del catálogo.

### 3.4. Datos mantenidos en cuarentena / solo referencia (fuera del primer lote)

- Esquema `public.*` completo (80 productos y 550 especificaciones sin coincidencia exacta con `rya`).
- `rya.especificaciones_cpu` (17 filas sobre productos eliminados), `rya.cpu_soporte_memoria` (58), `rya.revisiones_placa` (1 sobre producto eliminado), `rya.versiones_bios` (4), `rya.compatibilidad_cpu_placa` (7), `rya.evidencias_dato_producto` (139 sobre productos eliminados), `rya.fuentes_tecnicas` (20) y `rya.benchmarks_cpu` (0).
- Nunca reactivar productos eliminados ni remapear sus UUID hacia productos activos parecidos.

---

## 4. Defectos de `PcBuilderServiceImpl` (RYA Java) que SmartPC debe evitar en fases posteriores

Al diseñar e implementar el motor lógico (Prolog), los servicios de recomendación y las pantallas en fases siguientes, quedan fijadas como invariantes obligatorias:

1. **Propagación de `POR_VERIFICAR` en agregación de resultados**: `combinarResultados` debe propagar `POR_VERIFICAR` con precedencia global estricta:
   `INCOMPATIBLE > POR_VERIFICAR > CONDICIONAL > VERIFICADA`.
   Un dato faltante nunca puede quedar oculto bajo un estado global `VERIFICADA`.
2. **Prohibido fijar `VERIFIED` por defecto**: no replicar el comportamiento de `construirComponenteOpcion` que asignaba `compatibility("VERIFIED")` como constante; toda etiqueta debe derivarse de una evaluación real y declarar su alcance.
3. **Prohibido seleccionar una revisión de placa arbitraria**: no replicar `revisiones.get(0)`; exigir selección explícita cuando existan múltiples revisiones o marcar `POR_VERIFICAR` si falta la revisión exacta.
4. **No inferir soporte exacto desde matriz genérica**: `smartpc.compatibilidad_cpu_chipset` (`MATRIZ_GENERICA_CHIPSET`) solo respalda compatibilidad genérica de plataforma/chipset, nunca certifica compatibilidad exacta por modelo de placa y versión de BIOS.
5. **Respetar el presupuesto estricto**: los resultados aceptados deben cumplir `total <= presupuesto`; cualquier alternativa fuera de presupuesto debe devolverse separada y etiquetada explícitamente, o informar ausencia de solución dentro del presupuesto.
6. **Precio mayor no implica mejor rendimiento**: no presentar la maximización de gasto (`esMejorEnsamble`) como “mejor rendimiento” ni inventar puntuaciones cuando `benchmarks_cpu` no tenga mediciones reales.
7. **No sustituir potencias ausentes por constantes presentadas como evidencia**: nunca rellenar silenciosamente consumos faltantes con 65 W / 150 W ni mezclar potencia continua de fuente (`continuous_w`), TDP (`tdp_w`), potencia base (`base_w` / PBP), potencia máxima (`max_w` / PPT / MTP) o capacidad térmica de disipador. Dato ausente permanece ausente (`None`).
8. **Separación estricta de responsabilidades por paradigma**:
   - **PostgreSQL (`smartpc`)**: integridad referencial, catálogo, dinero decimal, índices y restricciones.
   - **Python funcional (`backend/app/functional/`)**: normalización pura, unidades, procedencia y mapeo de roles.
   - **SWI-Prolog (`prolog/`)**: inferencia explicable de compatibilidad, condiciones, datos faltantes y búsqueda por restricciones.
   - **NumPy (`backend/app/analytics/`)**: estadísticas descriptivas y comparaciones cuantitativas solo sobre datos realmente disponibles.

---

## 5. Consecuencias

- El primer lote reduce 112 tablas a **12 tablas** limpias, trazables y sin datos personales ni comercio electrónico.
- Toda ficha comercial `CATALOG_TECH_` entra marcada con estado `POR_VERIFICAR`, impidiendo certificar compatibilidad sin evidencia real.
- El flujo extracción → normalización → importación es verificable de extremo a extremo contra PostgreSQL local independiente antes de autorizar cualquier proyecto Supabase remoto.
