-- SmartPC — Función de integridad jerárquica de categorías
-- Adaptada desde rya.validar_categoria_parent con SECURITY INVOKER y search_path fijado.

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
