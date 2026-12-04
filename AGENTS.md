# AGENTS.md — Reglas Permanentes para Agentes de Programación en SmartPC

Todo agente o desarrollador asistido que trabaje en este repositorio debe respetar obligatoriamente las siguientes reglas permanentes.

## 1. Inspección y reutilización

- **Inspeccionar antes de modificar**: Leer los archivos, el esquema SQL y las configuraciones existentes antes de proponer cambios o crear nuevos módulos.
- **Reutilizar antes de reconstruir**: Analizar primero la estructura de base de datos, consultas, funciones SQL y lógica existente de **RYA-Tech** (`https://github.com/said-ssj/RYA-Tech`) antes de reescribir funcionalidad.
- **No inventar información de RYA-Tech**: Nunca inventar nombres de tablas, columnas, relaciones, funciones SQL, fichas técnicas ni datos de catálogo que no hayan sido verificados en la fuente real.
- **No duplicar lógica innecesariamente**: Definir claramente qué permanece en PostgreSQL/SQL, qué se expresa declarativamente en SWI-Prolog y qué se procesa en Python/NumPy.

## 2. Integridad de bases de datos y entorno

- **No alterar la base de datos original**: Nunca modificar, migrar ni escribir sobre el proyecto Supabase original de RYA-Tech. SmartPC operará exclusivamente sobre una base de datos independiente.
- **No ejecutar despliegues ni migraciones remotas sin autorización**: Ningún agente debe ejecutar `supabase db push`, migraciones remotas, creación de proyectos en la nube ni despliegues en Vercel/Render sin autorización explícita del usuario.
- **No usar `create_all` en SQLAlchemy**: El esquema se gestiona mediante migraciones SQL revisadas en `database/`.
- **No modificar configuraciones globales del sistema operativo**: No alterar el `PATH` global ni instalar software con privilegios administrativos sin permiso explícito.

## 3. Alcance funcional y académico

- **No incorporar funcionalidades comerciales fuera de alcance**: Quedan excluidos carrito de compras, pedidos comerciales, pasarelas de pago, facturación, envíos, entregas e historial de compras.
- **Mantener los conocimientos académicos como parte central del proyecto**: Aplicar de forma genuina sobre problemas reales del sistema:
  - Programación funcional (`backend/app/functional/`).
  - Programación lógica con SWI-Prolog (`prolog/` y `backend/app/logic/`).
  - Programación multiparadigma con Python (`backend/app/`).
  - Ciencia de datos con NumPy (`backend/app/analytics/`).
- **No sustituir el motor lógico por IA externa**: La validación de compatibilidad y razonamiento declarativo corresponde a SWI-Prolog (y SQL cuando corresponda), nunca a llamadas a APIs de IA como reemplazo.
- **No insertar datos ficticios de catálogo**: No crear productos ni fichas técnicas inventadas para rellenar interfaces o estadísticas.

## 4. Arquitectura, calidad y seguridad

- **Mantener separación de responsabilidades**: Respetar las capas `routers -> services -> repositories -> models/integrations` en el backend y `features / layouts / services / models / shared / core` en el frontend.
- **Evitar sobreingeniería**: Implementar solo lo necesario para la fase en curso con código claro, tipado y mantenible.
- **No almacenar secretos en Git**: Nunca versionar `.env`, claves secretas de Supabase, cadenas `DATABASE_URL`, credenciales ni volcados con datos personales. Las credenciales secretas pertenecen exclusivamente al backend.
- **Seguridad en Prolog**: Nunca construir consultas Prolog concatenando directamente entradas de usuarios; validar tipos y usar enlaces parametrizados (`janus_swi`) o invocaciones estrictamente controladas.
- **Documentar decisiones arquitectónicas**: Registrar decisiones relevantes en `docs/decisions/`.
- **Registrar cada intervención en Markdown (`docs/logs/`)**: Al finalizar cualquier fase, funcionalidad o conjunto de cambios relevantes, crear un archivo `.md` detallado dentro de `docs/logs/` describiendo acciones realizadas, archivos creados/modificados, decisiones técnicas, incidentes resueltos y resultados de pruebas.
- **Realizar pruebas después de cambios importantes**: Ejecutar `scripts/test.ps1` (Ruff, Pytest, PLUnit y pruebas de Angular) tras modificaciones significativas.
