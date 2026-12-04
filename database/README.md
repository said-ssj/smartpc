# Base de Datos — SmartPC

Este directorio alojará la estructura SQL y los artefactos de migración adaptados a partir de **RYA-Tech** en fases posteriores.

## Estructura

- `source/`: Exportaciones originales de referencia de RYA-Tech (los archivos `.sql`, `.dump`, `.csv` sensibles están ignorados por Git).
- `schema/`: Definición limpia y adaptada de tablas, claves y restricciones para SmartPC.
- `migrations/`: Migraciones SQL revisadas y versionadas.
- `functions/`: Funciones y procedimientos almacenados reutilizados o adaptados.
- `views/`: Vistas SQL para consulta y análisis.
- `triggers/`: Disparadores necesarios para integridad de datos.
- `policies/`: Políticas de Row Level Security (RLS) para Supabase.
- `seeds/`: Datos iniciales del catálogo sin información personal de clientes ni pedidos comerciales.
- `backups/`: Respaldos locales temporales (excluidos de Git).

> **Estado (Fase 1):** Pendiente de inspección y exportación de RYA-Tech. No se han creado tablas ni aplicado migraciones.
