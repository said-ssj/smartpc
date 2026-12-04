# SmartPC: base Supabase preparada
Fecha: 2026-12-03 (America/Lima). Fase 2D completada.

## Destino e identidad
- Proyecto: SmartPC.
- Ref: owigqwbyubyjctvikxga.
- Organización: alejandro's Org.
- Región: us-west-2.
- PostgreSQL: 17.12.
- API URL: https://owigqwbyubyjctvikxga.supabase.co
- Dashboard: https://supabase.com/dashboard/project/owigqwbyubyjctvikxga
- Esquema de dominio: smartpc.
- Fuente RYA: rasudbiaxwyoojxxdutz. No se modificó.

El usuario autorizó expresamente trabajar la base en este nuevo proyecto en esta conversación. La autorización se aplicó a las migraciones y carga del primer lote, no a futuros despliegues de aplicación ni cambios en RYA.

## Datos ya cargados
| Tabla | Filas verificadas |
|---|---:|
| categorias | 14 |
| marcas | 38 |
| tipos_producto | 1 |
| productos | 111 |
| imagenes_producto | 179 |
| atributos_tecnicos | 111 |
| atributos_categoria | 21 |
| valores_atributo_producto | 938 |
| familias_perfil_asesoria | 2 |
| perfiles_asesoria | 3 |
| reglas_presupuesto_perfil | 18 |
| compatibilidad_cpu_chipset | 100 |

Se releyeron todas las filas y columnas de las 12 tablas y se compararon con el paquete validado. Precios y números se compararon con Decimal; timestamps se normalizaron a UTC. Coincidencia completa.
Paquete local: database/backups/rya-lot1-real-20261203.json (ignorado por Git).
SHA-256 del contenido contractual: 01c6c9d1c4ee8c12aa957a6ac4316a4e8028149bfa7234b548787a6da686faff.

Las fichas comerciales siguen siendo POR_VERIFICAR. La matriz chipset es genérica y no certifica modelo/revisión/BIOS. Se conservaron URLs de imágenes; no se copiaron archivos a Storage. Ocho referencias elegibles apuntan al almacenamiento del origen RYA y su disponibilidad deberá revisarse, especialmente si está pausado.

## Migraciones aplicadas y equivalencia local
| Versión remota | Nombre | Archivo local de referencia |
|---|---|---|
| 20261203151328 | create_smartpc_catalog_lot1 | database/migrations/20261203020000_create_smartpc_catalog_lot1.sql |
| 20261203151338 | secure_smartpc_catalog_access | database/migrations/20261203151213_secure_smartpc_catalog_access.sql |

El servicio MCP asignó sus propias versiones al aplicar las migraciones. No ejecutar db push suponiendo que las versiones locales y remotas son iguales. Antes de adoptar ese flujo, reconciliar conscientemente el historial mediante el procedimiento oficial, sin repetir migraciones ni borrar datos. El importador local sigue referenciando el nombre original de la migración de base; no se renombró.

La carga de catálogo fue DML en una transacción independiente, sin incluir miles de filas en el historial de migraciones. Su SQL revisado queda en database/backups/smartpc-remote-lot1-import.sql, excluido de Git. No se ejecutó este SQL contra RYA.

## Seguridad efectiva
- RLS habilitado en las 12 tablas.
- 12 políticas SELECT, limitadas al rol smartpc_catalog_reader.
- smartpc_catalog_reader es NOLOGIN, sin superusuario, sin CREATEDB, sin CREATEROLE y sin BYPASSRLS.
- El rol tiene USAGE sobre smartpc y SELECT sobre las tablas; no INSERT/UPDATE/DELETE ni CREATE.
- PUBLIC, anon, authenticated y service_role no reciben acceso al esquema/tablas de dominio.
- La función de categorías es SECURITY INVOKER con search_path vacío; sin EXECUTE para clientes anon/authenticated.
- Se restringió EXECUTE del event trigger public.rls_auto_enable a los roles públicos. No se deshabilitó el trigger.
- Se añadió un índice completo de productos.categoria_id para cubrir la FK además del índice parcial de productos activos.

El rol lector puede leer también atributos internos: es un rol para el backend confiable. La API debe usar DTO públicos y excluir notas internas, POWER_NOTES, VARIANT_NOTES, metadatos privados y cualquier contenido no destinado a la interfaz.
Nunca conceder este rol a anon/authenticated ni exponer su futura credencial en Angular.

Pruebas:
1. En PostgreSQL local se ejecutaron la nueva migración de permisos y la sentencia exacta de importación.
2. El rol lector pudo leer las 12 tablas con los conteos correctos y no tenía permiso de inserción; anon no tenía USAGE.
3. En remoto se verificaron privilegios efectivos, RLS y políticas. La sesión MCP no tiene membresía para SET ROLE smartpc_catalog_reader; no se amplió su privilegio solo para probarlo. La relectura remota se hizo mediante la sesión administrativa.
4. Cero restricciones NOT VALID en smartpc.
5. Advisor: comprobaciones de seguridad, rendimiento y salud completas; sin incidencias de seguridad ni advertencias. Único hallazgo informativo: 13 índices todavía sin uso.
   Referencia: https://supabase.com/docs/guides/database/database-linter?lint=0005_unused_index
6. scripts/test.ps1: Ruff correcto, 24 Pytest, 3 PLUnit y 2 Angular correctos. Permanece el aviso conocido TestClient/HTTPX.

La revisión no prueba la autenticación del futuro backend ni una aplicación web end-to-end.

## Conectar Antigravity y la app: son dos conexiones distintas
### Herramientas del agente
Antigravity MCP está conectado y autenticado sobre el proyecto `owigqwbyubyjctvikxga` (`alejandro's Org`, `ACTIVE_HEALTHY`).

### Runtime FastAPI (actualizado en Fase 3B — 2026-12-03)
- Se provisionó el login exclusivo **`smartpc_fastapi_reader`** en `owigqwbyubyjctvikxga` (fuera del historial de migraciones, sin modificar `postgres`):
  - Atributos: `LOGIN`, `INHERIT`, `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOREPLICATION`, `NOBYPASSRLS`, `CONNECTION LIMIT 10`.
  - Membresía exclusiva: `smartpc_catalog_reader`.
  - Límites de sesión: `statement_timeout = '10s'`, `idle_in_transaction_session_timeout = '15s'`, `default_transaction_read_only = on`.
  - Sin privilegio `CREATE` sobre `smartpc` ni `public`; `anon`, `authenticated` y `service_role` siguen sin acceso a `smartpc`.
- Conexión configurada únicamente en `backend/.env` (ignorado por Git según `.gitignore`):
  - Host directo oficial: `db.owigqwbyubyjctvikxga.supabase.co`, puerto `5432`, base `postgres`, conectividad IPv6 verificada desde el entorno local.
  - TLS obligatorio (`sslmode=require`, `ssl_in_use=True` comprobado con Psycopg).
  - *Nota TLS*: `sslmode=verify-full` contra el almacén del SO y `certifi` falla porque el host directo de Supabase usa la CA raíz propia de Supabase; para elevar a `verify-full`, descargar el certificado raíz desde Dashboard → Database Settings → SSL Configuration y referenciarlo vía `sslrootcert`.
- Verificación ejecutada con `smartpc_fastapi_reader`:
  - Lectura de las 12 tablas con `row_security=on` y conteos exactos (111 productos, 14 categorías, 38 marcas, 179 imágenes, 938 EAV).
  - Pruebas negativas de escritura (`INSERT`, `UPDATE`, `DELETE`, `CREATE TABLE` en `smartpc` y `public`, tanto por defecto como forzando `SET TRANSACTION READ WRITE`): todas bloqueadas (`ReadOnlySqlTransaction` / `InsufficientPrivilege`).
  - Flujo end-to-end comprobado en navegador: Angular (`http://localhost:4201/catalogo`) → FastAPI (`http://127.0.0.1:8000/api/v1/catalog/...`) → Supabase `owigqwbyubyjctvikxga`.

Los modelos SQLAlchemy declaran `schema="smartpc"`. Angular consulta únicamente FastAPI, nunca el esquema privado ni PostgREST directamente. No guardar secretos ni credenciales en documentación, prompts o Git.

## Próximo trabajo
Fase 3B cerrada. El siguiente encargo en la secuencia es **Fase 4A: motor explicable de compatibilidad** (`docs/prompts/antigravity-fase-04a-motor-compatibilidad.md`), seguido de 4B y 4C.

## Evidencias locales
- database/source/smartpc-remote-state-20261203.json: esquema remoto, migraciones e incidencias.
- database/backups/smartpc-remote-readback-20261203.json: relectura completa (ignorada por Git).
- database/backups/VERIFICACION_SUPABASE_SMARTPC.json: comparación sin valores del catálogo.
- docs/logs/fase-02d-supabase-remoto.md: registro de preparación de base remota.
- docs/logs/fase-03-catalogo.md: registro de implementación del catálogo FastAPI + Angular.
- docs/logs/fase-03b-conexion-runtime.md: registro de cierre de conexión runtime y comprobación en navegador.

# Actualización de conexión y cuentas — Fase 6

La conexión activa de desarrollo usa el **pooler de sesión oficial IPv4** obtenido del Dashboard: `aws-1-us-west-2.pooler.supabase.com:5432`. La credencial existente usa el login lector con sufijo del proyecto. `.env` no se imprime ni versiona. La comprobación real devolvió `smartpc_fastapi_reader`, read_only=on y 111 productos. La red actual no alcanza el endpoint directo IPv6; no se inventó un índice de pooler ni se cambió la contraseña del login.

La fase 6 añade Supabase Auth y `public.smartpc_configurations` para selecciones personales con JWT/RLS por propietario. El esquema `smartpc` y el login lector mantienen sus permisos. URL y publishable key para Auth están configuradas exclusivamente en backend; no se requiere service key. El frontend usa FastAPI mediante proxy del mismo origen. Ver [ADR 0005](../decisions/0005-auth-and-owned-configurations.md).

Nueva equivalencia de migración: remoto `20261204035601_saved_configurations`, archivo local `database/migrations/20261204034721_saved_configurations.sql`. No ejecutar db push sin reconciliar conscientemente el historial. Confirmación de correo está habilitada; el usuario debe completar su registro real, no se desactivó esa protección.

Los apartados siguientes conservan la evidencia histórica de preparación y cierre de 3B; los «próximos pasos» de esas fases no representan trabajo pendiente actual. Estado reciente: [6A](../logs/fase-06a-cuentas-y-configuraciones.md) y [6B](../logs/fase-06b-verificacion-y-entrega.md).

