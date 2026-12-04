# Fase 6A — Cuentas y configuraciones personales

Fecha: 2026-12-03 (America/Lima). Autor: Codex, por encargo directo del usuario.

## Implementación

Se implementaron registro, ingreso, consulta de sesión, renovación y cierre con Supabase Auth. El backend usa la URL y publishable key del proyecto SmartPC; no emplea service key ni una cuenta SQL administrativa. Tokens en cookies HttpOnly, SameSite=Lax y Secure fuera de desarrollo/test; el navegador no recibe tokens en JSON ni los guarda en localStorage. Origin permitido y cabecera específica son obligatorios para mutaciones. Los errores de validación dejaron de devolver entradas originales para no reflejar contraseñas.

La nueva pantalla `/cuenta` permite registrarse, informa la confirmación de correo y permite ingresar/cerrar sesión. `/mis-configuraciones` lista con paginación, permite abrir/reevaluar, renombrar y eliminar con confirmación visible. El configurador permite crear o actualizar un guardado existente después de modificar componentes. No se guardan precios ni veredictos como verdades permanentes: se conservan nombre, IDs/roles/cantidades y presupuesto opcional.

La autenticación del proveedor y la autorización por propietario son independientes del login lector del catálogo. El almacenamiento pasa por PostgREST con JWT del usuario validado y filtros por propietario. RLS es la barrera adicional en SQL. El navegador solo consume FastAPI.

## SQL y entorno remoto

- Migración local creada con `supabase migration new saved_configurations` y movida al directorio de migraciones del repositorio: `database/migrations/20261204034721_saved_configurations.sql`.
- Aplicada mediante MCP al destino `owigqwbyubyjctvikxga`, versión remota `20261204035601`, nombre `saved_configurations`. No usar `db push` suponiendo equivalencia de las versiones locales/remotas anteriores.
- Tabla `public.smartpc_configurations`, FK auth.users, validación del JSON, índice compuesto por propietario/fecha/ID, RLS y cuatro políticas por propietario; UPDATE no concede modificar user_id. Funciones invoker con search_path vacío y ejecución pública revocada.
- `smartpc.*` permanece privado; `authenticated` sigue sin USAGE sobre catálogo, `smartpc_fastapi_reader` sin INSERT y `anon` sin SELECT en guardados. No se modificó RYA.
- La red no alcanzaba el host directo IPv6. Se leyó del Dashboard el pooler oficial `aws-1-us-west-2.pooler.supabase.com:5432` y se cambió `.env` conservando la credencial lectora, con usuario de pooler sufijado y TLS. No se imprimió ni versionó el DSN.
- Configurados SUPABASE_URL y publishable key en `.env` ignorado. `GET /auth/v1/settings` del proveedor respondió 200: registro habilitado, correo habilitado y confirmación requerida. No se desactivó la confirmación, no se crearon usuarios de prueba remotos ni se enviaron correos durante la intervención.

## Archivos principales

Backend: `schemas/account.py`, `integrations/account_gateway.py`, `core/account_security.py`, `repositories/saved_configuration_repository.py`, `services/saved_configuration_service.py`, routers `account.py` y `saved_configurations.py`, agregador API, manejo de errores y configuración CORS. HTTPX se declaró como dependencia runtime y se actualizó `uv.lock`.

Frontend: servicios de cuenta/guardados, pantallas de cuenta/guardados, interceptor de credenciales/renovación, inicialización de sesión, nuevas rutas y navegación, integración de guardado en configurador y metadatos de transferencia de un guardado. `proxy.conf.json`, `angular.json` y entornos utilizan `/api` en el mismo origen.

Pruebas: `tests/unit/test_account_api.py`, `tests/integration/test_saved_configurations_rls.py`, `features/account/account.spec.ts`. ADR 0005, README y documentación de integración/API/curso describen decisiones y uso.

## Pruebas y alcance real de la evidencia

Tests HTTP controlados cubren registro sin falsa sesión antes de confirmar, ingreso/renovación/cierre, cookies HttpOnly, CSRF, ocultación de secretos, CRUD, propietario ajeno y cierre local cuando el proveedor falla. SQL real local aplica la migración y comprueba aislamiento entre dos propietarios, inserción ajena rechazada, actualización/eliminación ajena sin efecto e imposibilidad de cambiar user_id. Angular verifica cookies/cabecera, renovación única, transferencia y actualización del mismo ID.

La migración y privilegios se comprobaron en Supabase. En navegador se observaron las pantallas nuevas y el rechazo de guardado sin sesión, sin falsa confirmación de éxito. **No se recibió un correo de confirmación ni se ingresó como usuario personal remoto**; el recorrido autenticado en ese proveedor requiere completar el registro/confirmación con un correo propio. Los mocks y los dos usuarios SQL locales no se presentan como ese recorrido.

No hay importación de usuarios RYA, nuevos logins SQL, ampliación de acceso al catálogo, despliegue, commit/push ni almacenamiento de contraseñas propio. La selección aún no guardada vive en memoria y puede perderse al navegar/recargar; ingresar antes de armar evita ese problema. El catálogo comercial permanece POR_VERIFICAR.
