# ADR 0005 — Identidad y configuraciones por propietario

Fecha: 2026-12-03 (America/Lima). Estado: implementado.

## Decisión

Supabase Auth administra correo, contraseñas, confirmación y emisión/renovación de sesiones. FastAPI integra sus endpoints públicos mediante HTTPX; no implementa hashing propio ni utiliza una service key. Las contraseñas solo transitan hacia Auth por HTTPS. El frontend no almacena tokens ni contraseñas en localStorage.

FastAPI guarda access/refresh tokens en cookies HttpOnly, SameSite=Lax, limitadas a sus rutas. Secure se exige fuera de development/test. Las mutaciones requieren un Origin explícito de CORS_ORIGINS y la cabecera `X-SmartPC-Request: 1`. La configuración de desarrollo usa `/api` mediante proxy Angular, evitando cookies entre localhost y 127.0.0.1. En producción se requiere servir frontend/API bajo el mismo sitio con HTTPS; no se desplegó nada en esta fase.

Cada solicitud privada valida su access token mediante Supabase Auth `/user`. No se confía en JWT decodificados sin verificar, `user_metadata` ni IDs de propietario enviados por el navegador. La renovación se realiza explícitamente y el frontend comparte una renovación entre solicitudes concurrentes. Logout limpia cookies locales incluso si falla la revocación remota; informa ese caso. Los JWT emitidos pueden seguir válidos hasta expirar aunque se cierre una sesión: no se promete revocación instantánea de tokens robados.

## Persistencia y permisos

`public.smartpc_configurations` almacena UUID, propietario (FK auth.users), nombre, selección JSON y timestamps. Solo se conserva selección tipada de IDs/roles/cantidades y presupuesto opcional; nunca precios ni una certificación permanente de compatibilidad.

La nueva tabla es accesible mediante Data API **únicamente con JWT de usuario autenticado y RLS por propietario**, tanto USING como WITH CHECK en UPDATE. FastAPI reenvía ese JWT, aplica además filtro por propietario y responde 404 ante recursos ajenos. INSERT/UPDATE tienen permisos de columnas: el propietario no se cambia desde el cliente. La estructura del JSON tiene validación en API y SQL. Funciones invoker, search_path vacío y EXECUTE público revocado.

Esta tabla constituye una ampliación deliberada respecto de ADR 0003: se expone una tabla de selecciones personales protegida, no el catálogo. Las 12 tablas de `smartpc` siguen privadas; el login `smartpc_fastapi_reader` sigue sin escritura y no se concedió el grupo lector a roles JWT. No se importaron usuarios de RYA.

Guardar/actualizar llama al evaluador actual; abrir vuelve a cargar precios y ejecutar Prolog. Se permiten borradores con conflictos o datos pendientes: guardar no certifica compatibilidad. Si un producto dejó de estar activo, la reevaluación informa el error sin sustituirlo por otro.

## Conexión y optimización

La red actual no alcanza el host IPv6 directo. El Dashboard mostró el pooler de sesión oficial `aws-1-us-west-2.pooler.supabase.com:5432`; se configuró el mismo login lector con sufijo del proyecto y TLS en `.env`, sin imprimir ni versionar credenciales. El catálogo y el asesor se comprobaron remotamente.

La reevaluación de propuestas comparte una instantánea de filas cargadas **solo dentro de su solicitud**. Continúa ejecutando el evaluador real y recalculando dinero; evita recargar todo el catálogo por alternativa y superar el plazo global por latencia de red. Una nueva solicitud al configurador o al abrir un guardado consulta de nuevo la BD. Una prueba de integración limita el número de consultas de la recomendación de tres alternativas.

## Evidencia y límites

SQL local con dos propietarios demuestra aislamiento de SELECT/INSERT/UPDATE/DELETE e imposibilidad de transferir propietario. Tests HTTP con transporte Auth controlado cubren cookies, renovación, CSRF, CRUD y rechazo de datos manipulados. Migración aplicada y permisos/RLS verificados en SmartPC. Estos tests no equivalen a haber recibido un correo de confirmación ni iniciado sesión como una persona real en el proveedor remoto.

El registro real requiere confirmar correo; no se desactivó la confirmación ni se crearon cuentas ficticias remotas para eludirla. Las condiciones de envío/SMTP pertenecen a la configuración del proyecto Supabase. Las fichas técnicas siguen POR_VERIFICAR. TLS del catálogo usa require; verify-full con la raíz oficial permanece como mejora documentada. No se habilitó Auth en RYA ni se modificó su base.

Fuentes: [Supabase Auth](https://supabase.com/docs/guides/auth), [RLS](https://supabase.com/docs/guides/database/postgres/row-level-security), [Sesiones](https://supabase.com/docs/guides/auth/sessions), [Conexiones PostgreSQL](https://supabase.com/docs/guides/database/connecting-to-postgres).
