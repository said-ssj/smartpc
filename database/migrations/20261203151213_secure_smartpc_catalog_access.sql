-- Private catalog served by FastAPI. No direct browser/Data API grants.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'smartpc_catalog_reader') THEN
        CREATE ROLE smartpc_catalog_reader NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
    END IF;
END;
$$;

REVOKE ALL ON SCHEMA smartpc FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON ALL TABLES IN SCHEMA smartpc FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA smartpc FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA smartpc FROM PUBLIC, anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA smartpc REVOKE ALL ON TABLES FROM PUBLIC, anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA smartpc REVOKE ALL ON SEQUENCES FROM PUBLIC, anon, authenticated, service_role;
-- PostgreSQL global PUBLIC EXECUTE defaults cannot be removed by a per-schema default.
-- Revoke on each new function in smartpc as part of its migration, as done above.

GRANT USAGE ON SCHEMA smartpc TO smartpc_catalog_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA smartpc TO smartpc_catalog_reader;

DO $$
DECLARE
    tabla text;
BEGIN
    FOREACH tabla IN ARRAY ARRAY[
        'categorias','marcas','tipos_producto','productos','imagenes_producto',
        'atributos_tecnicos','atributos_categoria','valores_atributo_producto',
        'familias_perfil_asesoria','perfiles_asesoria','reglas_presupuesto_perfil',
        'compatibilidad_cpu_chipset'
    ]
    LOOP
        EXECUTE pg_catalog.format('ALTER TABLE smartpc.%I ENABLE ROW LEVEL SECURITY', tabla);
        IF NOT EXISTS (
            SELECT 1 FROM pg_catalog.pg_policies
            WHERE schemaname = 'smartpc' AND tablename = tabla
              AND policyname = 'backend_catalog_select'
        ) THEN
            EXECUTE pg_catalog.format(
                'CREATE POLICY backend_catalog_select ON smartpc.%I FOR SELECT TO smartpc_catalog_reader USING (true)',
                tabla
            );
        END IF;
    END LOOP;
END;
$$;

-- Complete FK coverage: the source partial active-category index does not cover inactive rows.
CREATE INDEX IF NOT EXISTS ix_smartpc_productos_categoria_id
    ON smartpc.productos (categoria_id);

COMMENT ON SCHEMA smartpc IS
    'Private SmartPC catalog; accessed through FastAPI. No anon/authenticated or service_role access.';
COMMENT ON ROLE smartpc_catalog_reader IS
    'NOLOGIN read-only catalog group. A separately provisioned backend login may inherit it; never grant it to browser JWT roles.';

-- Supabase bootstrap event-trigger function is not a browser RPC.
DO $$
BEGIN
    IF pg_catalog.to_regprocedure('public.rls_auto_enable()') IS NOT NULL THEN
        REVOKE EXECUTE ON FUNCTION public.rls_auto_enable() FROM PUBLIC, anon, authenticated;
    END IF;
END;
$$;

