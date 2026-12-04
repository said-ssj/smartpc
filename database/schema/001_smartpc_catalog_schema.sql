-- SmartPC — Esquema reducido del primer lote de catálogo (referencia declarativa)
-- Ver ADR 0002: docs/decisions/0002-phase2b-reduced-schema-and-migration-contract.md
-- Esquema privado smartpc: sin tablas de comercio electrónico, usuarios ni datos personales.

CREATE SCHEMA IF NOT EXISTS smartpc;

-- 1. Categorías jerárquicas
CREATE TABLE IF NOT EXISTS smartpc.categorias (
    id uuid PRIMARY KEY,
    parent_id uuid NULL REFERENCES smartpc.categorias (id) ON DELETE RESTRICT,
    nombre varchar(200) NOT NULL,
    slug varchar(200) NOT NULL UNIQUE,
    acronimo varchar(100) NULL,
    posicion integer NOT NULL DEFAULT 0 CHECK (posicion >= 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_smartpc_categorias_parent_id
    ON smartpc.categorias (parent_id);

CREATE OR REPLACE FUNCTION smartpc.validar_categoria_parent()
RETURNS trigger
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $$
DECLARE
    ciclo_encontrado boolean;
BEGIN
    IF NEW.parent_id IS NULL THEN
        RETURN NEW;
    END IF;

    IF NEW.parent_id = NEW.id THEN
        RAISE EXCEPTION 'Una categoría no puede depender de sí misma (id=%)', NEW.id;
    END IF;

    WITH RECURSIVE ascendientes(id, parent_id, ruta) AS (
        SELECT c.id, c.parent_id, ARRAY[c.id]
        FROM smartpc.categorias AS c
        WHERE c.id = NEW.parent_id
        UNION ALL
        SELECT c.id, c.parent_id, a.ruta || c.id
        FROM smartpc.categorias AS c
        INNER JOIN ascendientes AS a ON c.id = a.parent_id
        WHERE NOT (c.id = ANY(a.ruta))
    )
    SELECT EXISTS (
        SELECT 1
        FROM ascendientes
        WHERE id = NEW.id
    )
    INTO ciclo_encontrado;

    IF ciclo_encontrado THEN
        RAISE EXCEPTION 'Ciclo de categorías detectado al asignar parent_id=% a id=%', NEW.parent_id, NEW.id;
    END IF;

    RETURN NEW;
END;
$$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_trigger
        WHERE tgname = 'trg_smartpc_categorias_validar_parent'
    ) THEN
        CREATE TRIGGER trg_smartpc_categorias_validar_parent
            BEFORE INSERT OR UPDATE OF parent_id
            ON smartpc.categorias
            FOR EACH ROW
            EXECUTE FUNCTION smartpc.validar_categoria_parent();
    END IF;
END;
$$;

-- 2. Marcas
CREATE TABLE IF NOT EXISTS smartpc.marcas (
    id uuid PRIMARY KEY,
    nombre varchar(200) NOT NULL UNIQUE,
    slug varchar(200) NOT NULL UNIQUE,
    logo_url text NULL CHECK (logo_url IS NULL OR logo_url ~* '^https://'),
    descripcion text NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- 3. Tipos de producto
CREATE TABLE IF NOT EXISTS smartpc.tipos_producto (
    id uuid PRIMARY KEY,
    codigo varchar(100) NOT NULL UNIQUE,
    descripcion text NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- 4. Productos elegibles del catálogo (sin costo_referencia ni columnas de actores/envío)
CREATE TABLE IF NOT EXISTS smartpc.productos (
    id uuid PRIMARY KEY,
    categoria_id uuid NOT NULL REFERENCES smartpc.categorias (id) ON DELETE RESTRICT,
    marca_id uuid NULL REFERENCES smartpc.marcas (id) ON DELETE RESTRICT,
    tipo_id uuid NOT NULL REFERENCES smartpc.tipos_producto (id) ON DELETE RESTRICT,
    sku varchar(120) NOT NULL UNIQUE,
    nombre varchar(300) NOT NULL,
    slug varchar(300) NOT NULL UNIQUE,
    descripcion text NULL,
    precio_base numeric(12, 2) NOT NULL CHECK (precio_base > 0),
    moneda_referencia char(3) NOT NULL DEFAULT 'PEN' CHECK (moneda_referencia = 'PEN'),
    activo boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_smartpc_productos_categoria_activo
    ON smartpc.productos (categoria_id)
    WHERE activo;

CREATE INDEX IF NOT EXISTS ix_smartpc_productos_marca_id
    ON smartpc.productos (marca_id);

CREATE INDEX IF NOT EXISTS ix_smartpc_productos_tipo_id
    ON smartpc.productos (tipo_id);

-- 5. Imágenes del catálogo con procedencia de URL explícita
CREATE TABLE IF NOT EXISTS smartpc.imagenes_producto (
    id uuid PRIMARY KEY,
    producto_id uuid NOT NULL REFERENCES smartpc.productos (id) ON DELETE RESTRICT,
    url text NOT NULL CHECK (url ~* '^https://'),
    texto_alternativo varchar(300) NULL,
    posicion integer NOT NULL DEFAULT 0 CHECK (posicion >= 0),
    principal boolean NOT NULL DEFAULT false,
    origen_url varchar(50) NOT NULL DEFAULT 'EXTERNA_REQUIERE_REVISION'
        CHECK (
            origen_url IN (
                'SUPABASE_ORIGEN_RYA',
                'UNSPLASH_REQUIERE_REVISION',
                'GOOGLE_THUMBNAIL_REQUIERE_REVISION',
                'EXTERNA_REQUIERE_REVISION'
            )
        ),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_smartpc_imagenes_producto_producto_id
    ON smartpc.imagenes_producto (producto_id);

-- 6. Definiciones de atributos técnicos EAV
CREATE TABLE IF NOT EXISTS smartpc.atributos_tecnicos (
    id uuid PRIMARY KEY,
    codigo varchar(180) NOT NULL UNIQUE,
    nombre varchar(250) NOT NULL,
    tipo_dato varchar(20) NOT NULL CHECK (tipo_dato IN ('TEXTO', 'NUMERO', 'BOOLEANO')),
    unidad varchar(50) NULL,
    filtrable boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- 7. Relación atributos por categoría
CREATE TABLE IF NOT EXISTS smartpc.atributos_categoria (
    id uuid PRIMARY KEY,
    categoria_id uuid NOT NULL REFERENCES smartpc.categorias (id) ON DELETE RESTRICT,
    atributo_id uuid NOT NULL REFERENCES smartpc.atributos_tecnicos (id) ON DELETE RESTRICT,
    obligatorio boolean NOT NULL DEFAULT false,
    orden integer NOT NULL DEFAULT 0 CHECK (orden >= 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_smartpc_atributos_categoria UNIQUE (categoria_id, atributo_id)
);

CREATE INDEX IF NOT EXISTS ix_smartpc_atributos_categoria_atributo_id
    ON smartpc.atributos_categoria (atributo_id);

-- 8. Valores de atributos técnicos por producto (exactamente un valor tipado)
CREATE TABLE IF NOT EXISTS smartpc.valores_atributo_producto (
    id uuid PRIMARY KEY,
    producto_id uuid NOT NULL REFERENCES smartpc.productos (id) ON DELETE RESTRICT,
    atributo_id uuid NOT NULL REFERENCES smartpc.atributos_tecnicos (id) ON DELETE RESTRICT,
    valor_texto varchar(500) NULL,
    valor_numero numeric(18, 4) NULL,
    valor_booleano boolean NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_smartpc_valores_atributo_producto UNIQUE (producto_id, atributo_id),
    CONSTRAINT chk_smartpc_valores_atributo_un_valor
        CHECK (num_nonnulls(valor_texto, valor_numero, valor_booleano) = 1)
);

CREATE INDEX IF NOT EXISTS ix_smartpc_valores_atributo_producto_id
    ON smartpc.valores_atributo_producto (producto_id);

CREATE INDEX IF NOT EXISTS ix_smartpc_valores_atributo_texto
    ON smartpc.valores_atributo_producto (atributo_id, valor_texto);

CREATE INDEX IF NOT EXISTS ix_smartpc_valores_atributo_numero
    ON smartpc.valores_atributo_producto (atributo_id, valor_numero);

-- 9. Familias de perfiles de asesoría
CREATE TABLE IF NOT EXISTS smartpc.familias_perfil_asesoria (
    id uuid PRIMARY KEY,
    codigo varchar(100) NOT NULL UNIQUE,
    nombre varchar(200) NOT NULL,
    descripcion text NULL,
    icono varchar(100) NULL DEFAULT 'tune',
    posicion integer NOT NULL DEFAULT 0 CHECK (posicion >= 0),
    activo boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- 10. Perfiles de asesoría
CREATE TABLE IF NOT EXISTS smartpc.perfiles_asesoria (
    id uuid PRIMARY KEY,
    familia_id uuid NOT NULL REFERENCES smartpc.familias_perfil_asesoria (id) ON DELETE RESTRICT,
    codigo varchar(100) NOT NULL UNIQUE,
    nombre varchar(200) NOT NULL,
    descripcion text NULL,
    prioridad_cpu integer NOT NULL DEFAULT 5 CHECK (prioridad_cpu >= 0),
    prioridad_gpu integer NOT NULL DEFAULT 5 CHECK (prioridad_gpu >= 0),
    ram_minima_gb integer NOT NULL DEFAULT 8 CHECK (ram_minima_gb >= 0),
    requiere_gpu_dedicada boolean NOT NULL DEFAULT false,
    presupuesto_sugerido_min numeric(12, 2) NULL DEFAULT 0 CHECK (presupuesto_sugerido_min IS NULL OR presupuesto_sugerido_min >= 0),
    presupuesto_sugerido_max numeric(12, 2) NULL DEFAULT 0 CHECK (presupuesto_sugerido_max IS NULL OR presupuesto_sugerido_max >= 0),
    activo boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_smartpc_perfiles_asesoria_familia_id
    ON smartpc.perfiles_asesoria (familia_id);

-- 11. Reglas de distribución presupuestaria por perfil (referencia informativa)
CREATE TABLE IF NOT EXISTS smartpc.reglas_presupuesto_perfil (
    id uuid PRIMARY KEY,
    perfil_id uuid NOT NULL REFERENCES smartpc.perfiles_asesoria (id) ON DELETE CASCADE,
    tipo_componente_codigo varchar(80) NOT NULL,
    porcentaje_min numeric(6, 2) NULL DEFAULT 0 CHECK (porcentaje_min IS NULL OR porcentaje_min >= 0),
    porcentaje_max numeric(6, 2) NULL DEFAULT 0 CHECK (
        porcentaje_max IS NULL
        OR (porcentaje_max >= 0 AND (porcentaje_min IS NULL OR porcentaje_max >= porcentaje_min))
    ),
    obligatorio boolean NOT NULL DEFAULT true,
    prioridad integer NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_smartpc_reglas_presupuesto_perfil_id
    ON smartpc.reglas_presupuesto_perfil (perfil_id);

-- 12. Matriz genérica de compatibilidad CPU–chipset (NO certifica modelo ni BIOS exactos)
CREATE TABLE IF NOT EXISTS smartpc.compatibilidad_cpu_chipset (
    id uuid PRIMARY KEY,
    socket varchar(80) NOT NULL,
    generacion varchar(120) NOT NULL,
    chipset varchar(100) NOT NULL,
    requiere_actualizacion boolean NOT NULL DEFAULT false,
    alcance_referencia varchar(50) NOT NULL DEFAULT 'MATRIZ_GENERICA_CHIPSET'
        CHECK (alcance_referencia = 'MATRIZ_GENERICA_CHIPSET'),
    origen_esquema varchar(30) NOT NULL DEFAULT 'rya',
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_smartpc_compat_cpu_chipset_lookup
    ON smartpc.compatibilidad_cpu_chipset (socket, generacion, chipset);

COMMENT ON TABLE smartpc.compatibilidad_cpu_chipset IS
    'Referencia genérica socket/generación/chipset migrada desde rya. No certifica soporte oficial de modelo, revisión de placa ni versión de BIOS.';
