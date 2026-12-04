# Registro Detallado — Fase 3B: Conexión Runtime del Catálogo SmartPC

- **Fecha**: 2026-12-03 (America/Lima)
- **Proyecto**: SmartPC (`C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc`)
- **Destino Supabase**: `SmartPC` (`owigqwbyubyjctvikxga`, `ACTIVE_HEALTHY`, PostgreSQL `17.12`, región `us-west-2`, host oficial `db.owigqwbyubyjctvikxga.supabase.co:5432`).
- **Origen RYA (`rasudbiaxwyoojxxdutz`)**: sin acceso ni escrituras.
- **Estado**: **Completada y verificada end-to-end** (Angular → FastAPI → login restringido `smartpc_fastapi_reader` → Supabase `owigqwbyubyjctvikxga`).

---

## 1. Inspección inicial y decisiones aplicadas

1. **Roles existentes en `owigqwbyubyjctvikxga`**:
   - Solo existía el rol grupo `smartpc_catalog_reader` (`NOLOGIN`); no había ningún login dedicado de FastAPI.
2. **Conectividad de red y TLS**:
   - Se verificó conectividad TCP directa por IPv6 contra el host oficial `db.owigqwbyubyjctvikxga.supabase.co:5432` (`TcpTestSucceeded: True`), por lo que no fue necesario adivinar ningún índice de pooler.
   - Se probó `sslmode=verify-full` contra el almacén del SO (`system`) y `certifi`: ambos fallaron con `SSL error: certificate verify failed` porque el host directo de Supabase usa la CA raíz propia de Supabase (no incluida en el almacén estándar de Windows/Mozilla).
   - Se configuró `sslmode=require` (verificado en Psycopg con `ssl_in_use=True`) sin desactivar controles existentes, documentando en `docs/integrations/supabase-smartpc.md` que para elevar a `verify-full` se debe descargar el certificado raíz de Supabase desde el Dashboard y añadir `sslrootcert`.
3. **Respeto de puertos locales en uso**:
   - El puerto `4200` estaba ocupado por un proceso externo no relacionado (`PID 37216`, `canchas-platform`). No se detuvo ese proceso; SmartPC Angular se inició mediante `.\scripts\start-frontend.ps1 -Port 4201` y se permitió `http://localhost:4201` junto a `http://localhost:4200` en `CORS_ORIGINS` dentro de `backend/.env`.

---

## 2. Aprovisionamiento del login restringido y configuración local

- **Rol creado en `owigqwbyubyjctvikxga`** (vía `execute_sql`, sin escribir secretos en ninguna migración versionada ni en el historial `supabase_migrations`, y sin alterar `postgres`):
  - Nombre: **`smartpc_fastapi_reader`**
  - Atributos verificados en `pg_catalog.pg_roles`:
    - `rolcanlogin = true`, `rolinherit = true`
    - `rolsuper = false`, `rolcreatedb = false`, `rolcreaterole = false`, `rolbypassrls = false`
    - `rolconnlimit = 10`
    - Membresía exclusiva: `{smartpc_catalog_reader}`
    - Parámetros de sesión (`rolconfig`): `statement_timeout=10s`, `idle_in_transaction_session_timeout=15s`, `default_transaction_read_only=on`.
  - Se revocó `CREATE ON SCHEMA public` para `smartpc_fastapi_reader`. No se ampliaron permisos a `anon`, `authenticated` ni `service_role`.
- **Archivo local de entorno**:
  - Creado `backend/.env` con `DATABASE_URL` del rol `smartpc_fastapi_reader` (`sslmode=require`) y `CORS_ORIGINS=["http://localhost:4200","http://localhost:4201"]`.
  - Confirmado ignorado por Git (`git check-ignore -v backend/.env` → `.gitignore:4:.env`). Ninguna contraseña ni DSN completo se imprimió en logs, documentación ni respuestas.

---

## 3. Verificaciones ejecutadas (separando BD, HTTP y navegador)

### 3.1. Comprobación SQL directa con `smartpc_fastapi_reader` (TLS + RLS + pruebas negativas)

- Sesión efectiva verificada: `current_user=smartpc_fastapi_reader`, `session_user=smartpc_fastapi_reader`, `ssl_in_use=True`, `read_only=on`, `stmt_timeout=10s`, `row_security=on`.
- Conteos en base de datos y privilegios efectivos (`SEL=True`, `INS=False`, `UPD=False`, `DEL=False` en todas):
  - `smartpc.categorias`: `14`
  - `smartpc.marcas`: `38`
  - `smartpc.tipos_producto`: `1`
  - `smartpc.productos`: `111`
  - `smartpc.imagenes_producto`: `179`
  - `smartpc.atributos_tecnicos`: `111`
  - `smartpc.atributos_categoria`: `21`
  - `smartpc.valores_atributo_producto`: `938`
  - `smartpc.familias_perfil_asesoria`: `2`
  - `smartpc.perfiles_asesoria`: `3`
  - `smartpc.reglas_presupuesto_perfil`: `18`
  - `smartpc.compatibilidad_cpu_chipset`: `100`
  - `CREATE` en esquemas: `smartpc=False`, `public=False`.
- **Pruebas negativas de escritura (6/6 bloqueadas, 0 filas modificadas)**:
  1. `INSERT smartpc.marcas` (sesión por defecto) → bloqueado: `ReadOnlySqlTransaction` (`cannot execute INSERT in a read-only transaction`).
  2. `INSERT smartpc.marcas` (forzando `SET TRANSACTION READ WRITE`) → bloqueado: `InsufficientPrivilege` (`permission denied for table marcas`).
  3. `UPDATE smartpc.productos` (`READ WRITE`) → bloqueado: `InsufficientPrivilege` (`permission denied for table productos`).
  4. `DELETE smartpc.productos` (`READ WRITE`) → bloqueado: `InsufficientPrivilege` (`permission denied for table productos`).
  5. `CREATE TABLE smartpc._neg` (`READ WRITE`) → bloqueado: `InsufficientPrivilege` (`permission denied for schema smartpc`).
  6. `CREATE TABLE public._neg` (`READ WRITE`) → bloqueado: `InsufficientPrivilege` (`permission denied for schema public`).

### 3.2. Comprobación HTTP en vivo contra FastAPI (`http://127.0.0.1:8000`)

- `GET /api/v1/health` (con `Origin: http://localhost:4201`) → `200 OK`, `Access-Control-Allow-Origin: http://localhost:4201`, `subsystems.database.status = "ready"`.
- Conteos efectivamente recibidos por HTTP:
  - `GET /api/v1/catalog/categories` → `14` categorías.
  - `GET /api/v1/catalog/brands` → `38` marcas.
  - `GET /api/v1/catalog/products?page=1&page_size=12` y `page=2` → `total_items = 111`, `12` filas por página, `0` IDs solapados entre página 1 y página 2.
  - `GET /api/v1/catalog/products?category=procesadores` → `14` productos.
  - `GET /api/v1/catalog/filters` → `76` facetas técnicas públicas, `0` códigos privados filtrados.
  - Detalle por slug y por UUID (`apple-magic-mouse-usb-c-blanco-mxk53zm-a` / `9095ea1a-a08d-477d-86a3-1abca31a18bb`): coincidencia exacta de ID, `estado_revision = "POR_VERIFICAR"`, `4` atributos públicos, `0` notas internas (`INTERNAL_NOTES`, `POWER_NOTES`, `VARIANT_NOTES`) ni metadatos privados (`CATALOG_TECH_TYPE/STATUS/SOURCE`).
  - Detalle de periférico sin EAV (`corsair-k100-rgb-optical-mechanical-opx`): `estado_revision = "SIN_FICHA"`, `total_atributos = 0`.

### 3.3. Comprobación real en navegador (`http://localhost:4201/catalogo`)

- Listado inicial: `Mostrando 12 de 111 productos activos · Página 1 de 10` con precios en `PEN` (por ejemplo, `AMD Ryzen 5 5600 con Disipador Wraith Stealth` en `PEN 549.00`).
- Manejo honesto de enlaces rotos verificado en vivo: `AMD Ryzen 7 7800X3D` mostró el estado explícito `Imagen no disponible · EXTERNA_REQUIERE_REVISION` (URL externa bloqueada por hotlinking) sin sustituirse por fotografía engañosa.
- Paginación: clic en `Siguiente` cargó `Página 2 de 10` con 12 productos distintos (`ASUS PRIME B760M-A WIFI D4`, etc.).
- Filtro de categoría: seleccionar `Procesadores (14)` actualizó a `14 productos activos` y desplegó los `13` filtros técnicos públicos de CPU.
- Búsqueda: buscar `"Ryzen"` sobre `Procesadores` mostró `7 de 7 productos activos`.
- Detalle abierto en navegador (`/catalogo/amd-ryzen-5-5600-wraith-stealth`): galería con 3 miniaturas y aviso de URL externa, `SKU: AMD-RYZEN-5-5600`, `PEN 549.00`, `Ficha técnica pública (EAV)` con etiqueta `Por verificar` y `13` especificaciones públicas sin notas internas.
- Auditoría de red y consola: `0` errores de consola, todas las solicitudes de datos fueron a `http://127.0.0.1:8000/api/v1/...` (`200 OK` confirmado también en el log de acceso de Uvicorn) y `0` llamadas directas a Supabase PostgREST.

---

## 4. Archivos creados/modificados y límites

- **Archivos creados/modificados**:
  - `backend/.env` (creado localmente, excluido de Git).
  - `docs/integrations/supabase-smartpc.md` (actualizado).
  - `README.md` (actualizado).
  - `docs/logs/fase-03b-conexion-runtime.md` (este registro).
- **Código de aplicación**: no se modificó código Python ni Angular en esta fase (el código de Fase 3 funcionó sin cambios sobre Supabase remoto).
- **Límites vigentes**:
  - `sslmode=require` está activo con TLS (`ssl_in_use=True`); elevar a `verify-full` requiere descargar el certificado raíz de Supabase desde el Dashboard y configurarlo en `sslrootcert`.
  - Si en otra red sin IPv6 se requiere IPv4, deberá usarse el pooler de sesión oficial obtenido del Dashboard de Supabase para `owigqwbyubyjctvikxga`.
  - Los servidores temporales de verificación (`8000` y `4201`) fueron detenidos al finalizar; el proceso externo en `4200` permaneció intacto. No se ejecutó `db push`, `create_all`, `git commit`, `git push` ni despliegues.
