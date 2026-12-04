# Políticas de Seguridad y RLS — Esquema `smartpc`

## Estado aplicado en Fase 2D (2026-12-03)

En SmartPC `owigqwbyubyjctvikxga` ya se aplicaron RLS en las 12 tablas y políticas `FOR SELECT TO smartpc_catalog_reader USING(true)`. El grupo es NOLOGIN y solo tiene USAGE/SELECT; no tiene privilegios administrativos ni escritura. PUBLIC, anon, authenticated y service_role no reciben acceso al dominio. La función del trigger no tiene EXECUTE público.

Migración: `database/migrations/20261203151213_secure_smartpc_catalog_access.sql`. Referencia: `database/schema/002_smartpc_catalog_access.sql`. Guía completa: `docs/integrations/supabase-smartpc.md`. La sección de Fase 2B siguiente es el antecedente de diseño; la autorización y aplicación remota ya ocurrieron. El login runtime del backend todavía está pendiente.

## Estrategia en Fase 2B

1. **Esquema privado `smartpc`**:
   - Las 12 tablas del primer lote viven fuera de `public` y se sirven mediante FastAPI + SQLAlchemy/Psycopg.
   - No se conceden permisos `USAGE`, `SELECT`, `INSERT`, `UPDATE` ni `DELETE` a `anon` o `authenticated` sobre `smartpc`.
2. **Funciones seguras**:
   - `smartpc.validar_categoria_parent()` usa `SECURITY INVOKER` y `SET search_path = ''`.
3. **Regla para fases futuras (cuando se autorice Supabase remoto o exposición Data API)**:
   - Habilitar `ALTER TABLE ... ENABLE ROW LEVEL SECURITY` en toda tabla expuesta y crear políticas explícitas usando `TO authenticated` / `TO anon` (nunca `auth.role()`).
   - Nunca usar `raw_user_meta_data` en decisiones de autorización ni vistas sin `WITH (security_invoker = true)`.
   - Ejecutar `supabase db advisors` antes de aprobar cualquier migración remota.
