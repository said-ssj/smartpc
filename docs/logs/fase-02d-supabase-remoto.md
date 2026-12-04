# Fase 2D — Supabase SmartPC preparado
Fecha: 2026-12-03 (America/Lima).

## Autorización y ejecución
El usuario autorizó expresamente trabajar la base del nuevo proyecto antes de conectar Antigravity.
Destino confirmado: SmartPC, owigqwbyubyjctvikxga, ACTIVE_HEALTHY, PostgreSQL 17.12, us-west-2. No tenía tablas de aplicación ni migraciones.
RYA rasudbiaxwyoojxxdutz no recibió escrituras.

Se aplicaron mediante MCP:
- create_smartpc_catalog_lot1, versión remota 20261203151328.
- secure_smartpc_catalog_access, versión remota 20261203151338.
- Carga DML atómica del paquete real validado; no se incluyeron filas en el historial de migraciones.

## Seguridad y comprobaciones
12 tablas con RLS y políticas SELECT para smartpc_catalog_reader, grupo NOLOGIN sin privilegios administrativos ni escritura. Sin acceso de dominio para anon/authenticated/service_role.
Función de categorías SECURITY INVOKER y search_path vacío. Se restringió EXECUTE del event trigger public.rls_auto_enable sin desactivarlo.
Índice completo adicional para la FK productos.categoria_id.

La migración de seguridad y la misma DML se probaron primero en PostgreSQL local aislado. El rol lector pudo consultar el lote sin poder insertar; anon no tenía USAGE.
En remoto se comprobaron permisos efectivos, políticas, 12 tablas con RLS y cero restricciones NOT VALID. SET ROLE smartpc_catalog_reader fue rechazado por la sesión MCP por falta de membresía; no se aumentaron privilegios para eludirlo. La relectura completa remota se hizo mediante la sesión administrativa.
Todas las filas y columnas de las 12 tablas coinciden con el paquete local tras normalizar Decimal y timestamps. Conteos: 111 productos, 179 imágenes y 938 EAV; detalles en docs/integrations/supabase-smartpc.md.
Advisor: seguridad, rendimiento y salud completos; único hallazgo informativo unused_index sobre 13 índices nuevos.
scripts/test.ps1: Ruff correcto, 24 Pytest, 3 PLUnit y 2 Angular correctos. Aviso conocido TestClient/HTTPX.

## Archivos y límites
Se añadió database/migrations/20261203151213_secure_smartpc_catalog_access.sql, nombre generado por CLI, y su referencia database/schema/002_smartpc_catalog_access.sql.
Se actualizaron políticas, README y plan de migración; se crearon ADR 0003, guía de integración y prompt de fase 3.
Evidencias ignoradas por Git: database/source/smartpc-remote-state-20261203.json; database/backups/smartpc-remote-lot1-import.sql, smartpc-remote-readback-20261203.json y VERIFICACION_SUPABASE_SMARTPC.json.
No se cambió código de aplicación, no se creó un login con contraseña para FastAPI, no se configuró DATABASE_URL, no se copiaron binarios de imágenes, no se certificaron fichas comerciales y no se hizo commit/push/despliegue.
El clúster local quedó detenido. El MCP está conectado; el runtime backend y Antigravity siguen pendientes.
