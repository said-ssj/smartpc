# Antigravity — Fase 3B: cerrar conexión runtime del catálogo

Trabaja en `C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc`. Ejecuta solo esta fase y entrega evidencias antes de iniciar 4A.

## Inspección inicial

Lee `AGENTS.md`, `README.md`, ADR 0002 y 0003, `docs/integrations/supabase-smartpc.md`, `docs/logs/fase-03-catalogo.md`, la configuración de FastAPI y los scripts de inicio. Aplica las habilidades Supabase y PostgreSQL disponibles. Inspecciona el estado actual antes de modificarlo; los registros históricos no sustituyen la comprobación presente.

El catálogo de fase 3 ya está implementado. No lo reconstruyas. SmartPC es `owigqwbyubyjctvikxga`; RYA `rasudbiaxwyoojxxdutz` nunca recibe escrituras. El MCP del agente y la conexión SQL del runtime son conexiones distintas.

## Trabajo concreto

1. Verifica el destino y sus roles. Reutiliza `smartpc_catalog_reader`, grupo NOLOGIN con SELECT y RLS. Comprueba si ya existe un login de aplicación antes de crear otro.
2. Prepara el aprovisionamiento de un login exclusivo de FastAPI, sin superusuario, CREATEROLE, CREATEDB ni BYPASSRLS, heredando únicamente el grupo lector necesario. Limita conexiones y tiempos de consulta según el uso local. No amplíes permisos de `anon`, `authenticated` ni `service_role`.
3. Revisa la autorización disponible antes de ejecutar DDL remoto. El usuario autorizó trabajar en la BD SmartPC; no interpretes este archivo como una autorización nueva para otros proyectos o despliegues. Si tu entorno exige aprobación adicional, deja el SQL revisado listo y explica la acción exacta pendiente.
4. Genera la credencial de forma segura y guárdala solo en `backend/.env` ignorado por Git o en el gestor de secretos disponible. No imprimas contraseña, DSN completo, tokens ni verificadores de contraseña en logs, documentación o respuestas. No incluyas secretos en una migración versionada ni en su historial remoto. No cambies la contraseña de `postgres`.
5. Obtén host y puerto de conexión del Dashboard o de una fuente oficial del proyecto. No adivines el índice del pooler. Para una red IPv4 usa el pooler de sesión si corresponde; verifica el formato de usuario para el rol propio. Exige TLS y configura la validación de certificado disponible sin desactivar controles existentes.
6. Configura `DATABASE_URL` y comprueba autenticación con ese login. Verifica usuario efectivo, lectura de las 12 tablas, RLS y ausencia de INSERT/UPDATE/DELETE/CREATE, tanto por privilegios efectivos como mediante una prueba negativa que no pueda persistir cambios. No uses una sesión administrativa para presentar como probada la conexión del backend.
7. Inicia FastAPI y Angular mediante los scripts existentes, respetando procesos y puertos ya usados. Comprueba listado, búsqueda, paginación, detalle por slug/UUID y filtro de categoría desde el navegador. Confirma que los datos pasan por FastAPI y corresponden al Supabase destino.
8. Prueba que notas internas y metadatos privados no aparecen en respuestas públicas. Conserva `POR_VERIFICAR` y `SIN_FICHA`; enlaces rotos deben conservar un estado honesto.

## Aceptación y entrega

- La conexión runtime usa un login restringido, nunca `postgres` ni una service key como sustituto de SQL.
- La API remota entrega 111 productos, 14 categorías y 38 marcas, salvo cambios legítimos de catálogo documentados. Separa conteos de base de datos de conteos efectivamente recibidos por HTTP.
- El navegador muestra el catálogo real y abre al menos un detalle; documenta también un filtro y la paginación.
- Verifica que `.env` está ignorado. No copies sus valores en evidencias.
- Ejecuta las comprobaciones pertinentes; `scripts/test.ps1` si modificas código significativo. Los tests locales no sustituyen la comprobación remota.
- Actualiza el estado en README y guía de integración, y crea `docs/logs/fase-03b-conexion-runtime.md` con resultados, límites y archivos modificados.

No ejecutar `create_all`, `db push`, recargas de catálogo, commit/push ni despliegues. No empezar Prolog, autenticación de usuarios o recomendaciones en este encargo. Si falta un acceso que solo el usuario puede completar, termina todo lo independiente y describe el bloqueo concreto sin simular éxito.
