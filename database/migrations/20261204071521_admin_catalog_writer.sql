DO $$
DECLARE
    relation_name text;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'smartpc_catalog_writer') THEN
        CREATE ROLE smartpc_catalog_writer NOLOGIN NOBYPASSRLS;
    END IF;
    GRANT smartpc_catalog_reader TO smartpc_catalog_writer;
    FOREACH relation_name IN ARRAY ARRAY[
        'productos', 'imagenes_producto', 'atributos_tecnicos', 'valores_atributo_producto',
        'perfiles_asesoria', 'reglas_presupuesto_perfil'
    ] LOOP
        EXECUTE format('GRANT INSERT, UPDATE ON smartpc.%I TO smartpc_catalog_writer', relation_name);
        EXECUTE format('DROP POLICY IF EXISTS admin_insert ON smartpc.%I', relation_name);
        EXECUTE format('DROP POLICY IF EXISTS admin_update ON smartpc.%I', relation_name);
        EXECUTE format('CREATE POLICY admin_insert ON smartpc.%I FOR INSERT TO smartpc_catalog_writer WITH CHECK (true)', relation_name);
        EXECUTE format('CREATE POLICY admin_update ON smartpc.%I FOR UPDATE TO smartpc_catalog_writer USING (true) WITH CHECK (true)', relation_name);
        IF relation_name IN ('imagenes_producto', 'valores_atributo_producto', 'reglas_presupuesto_perfil') THEN
            EXECUTE format('GRANT DELETE ON smartpc.%I TO smartpc_catalog_writer', relation_name);
            EXECUTE format('DROP POLICY IF EXISTS admin_delete ON smartpc.%I', relation_name);
            EXECUTE format('CREATE POLICY admin_delete ON smartpc.%I FOR DELETE TO smartpc_catalog_writer USING (true)', relation_name);
        END IF;
    END LOOP;
END;
$$;
