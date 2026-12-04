# ADR 0003 — Acceso privado al catálogo Supabase
Estado: aplicado. Fecha: 2026-12-03.

El catálogo desplegado en owigqwbyubyjctvikxga permanece en smartpc y será servido por FastAPI/SQLAlchemy. Se habilita RLS como defensa adicional sin exponer el esquema por Data API.
smartpc_catalog_reader es un grupo NOLOGIN con USAGE y SELECT, sin privilegios administrativos ni escritura; las políticas SELECT USING(true) se limitan a este rol. El catálogo compartido no contiene identidades de clientes. La API debe excluir notas internas de sus DTO públicos.
anon, authenticated y service_role no reciben acceso al esquema/tablas. No se concede el grupo a roles JWT.

La función del trigger usa SECURITY INVOKER y search_path vacío, sin EXECUTE público. Las funciones futuras deben revocar EXECUTE explícitamente: un default por esquema no elimina el permiso global predeterminado de PUBLIC.

No se provisionó login backend durante esta fase. Ese login deberá heredar el grupo y guardar su contraseña solo en backend/.env o un gestor de secretos. La llave de servicio Supabase no sustituye una conexión SQL. Angular consultará FastAPI.

Los nombres locales y versiones remotas de migraciones tienen un mapeo en docs/integrations/supabase-smartpc.md. No ejecutar db push sin reconciliar el historial.
