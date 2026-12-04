# Fase 6B — Verificación técnica y material de entrega

Fecha: 2026-12-03 (America/Lima).

## Corrección del pendiente remoto 5A–5B

La conexión directa IPv6 no funcionaba. Se identificó el pooler de sesión IPv4 desde el Dashboard del proyecto y se conectó con el login lector existente. SQL verificó 111 productos y `transaction_read_only=on`.

Al repetir el asesor remoto se encontró un 504: cada reevaluación de propuesta volvía a consultar productos, relaciones y matriz. La latencia multiplicaba las consultas y agotaba el plazo global de 6 s. Se incorporó `CatalogEvaluationSnapshot` interno por solicitud y se reutilizan esas filas al ejecutar el mismo ConfiguratorService y Prolog; una nueva solicitud o apertura de guardado consulta nuevamente el catálogo. No se aumentó el timeout ni se omitió la reevaluación. Una prueba de integración exige como máximo 15 consultas para tres alternativas.

Nueva comprobación FastAPI TestClient → Supabase real → Janus real: Programación, 3500.00 PEN, HTTP 200, tres propuestas 3443.00/3463.00/3483.00 PEN, unos 3.94 s medidos. Los precios/procedencia provienen del mismo catálogo real cargado para la solicitud.

## Navegador real

Uvicorn en `127.0.0.1:8000` y Angular en `localhost:4201`; no se detuvieron procesos ajenos en 4200.

- El configurador cargó 14 CPU reales mediante proxy `/api`.
- Mi cuenta mostró formulario de ingreso/registro; Mis configuraciones sin sesión pidió iniciar sesión.
- Asesor Programación/3500.00 PEN entregó tres propuestas, EXHAUSTED, con totales 3443.00/3463.00/3483.00.
- Abrir la primera en el configurador provocó nueva evaluación: total 3443.00, modo Janus, estado Por verificar, 7 unidades de componentes (GPU omitida por iGPU según el perfil).
- Intentar guardar sin sesión devolvió «Inicia sesión para continuar» y conservó la selección, sin crear un falso guardado.

No se presenta como probado el flujo autenticado con correo real, ni una nueva auditoría móvil exhaustiva. Las pantallas nuevas tienen etiquetas, mensajes de estado/error y confirmación visible para eliminar; los tests prueban las transiciones nuevas. Los servidores propios quedan disponibles para revisión local del usuario.

## Verificaciones automatizadas

- `scripts/test.ps1`: Ruff correcto, 59 Pytest, 18 PLUnit y 17 Angular aprobados, sin errores no controlados de Vitest. Permanece el aviso conocido de TestClient/httpx.
- `npm run build`: correcto. Persisten únicamente los avisos previos SCSS de catálogo (4.18 kB) y configurador (6.12 kB), ambos bajo el límite de error; no se aumentaron presupuestos para ocultarlos.
- Advisor Supabase después del DDL: seguridad, rendimiento y salud completos, sin incidencias de severidad warning/critical en la consulta realizada. Esto no sustituye las pruebas de aplicación ni certifica toda la seguridad futura.
- RLS local con dos propietarios, pruebas HTTP de identidad/CSRF y tests Angular de renovación/transferencia/actualización.
- `.env` sigue ignorado por Git. No se utilizaron credenciales administrativas en la app, no se expuso `smartpc` al rol JWT y no se escribió sobre RYA.

## Entrega y límites

La guía `docs/course/entrega-tecnica.md` conecta SQL, Python funcional/multiparadigma, Prolog, NumPy y Angular con ejemplos de ejecución y una demostración paso a paso. ADR 0005 explica el acceso de cuentas y el uso de Data API para selecciones personales. README, guía de integración y API reflejan el estado nuevo.

La implementación de la fase 6 está disponible y sus controles automatizados se ejecutaron. La comprobación operativa con correo confirmado propio permanece sin realizar; no se crearon cuentas ficticias remotas para eludirla. Para un despliegue se deben configurar dominio/HTTPS, CORS, URLs de Auth y SMTP según el proyecto; esta fase no desplegó nada. TLS SQL usa require y no se afirma verificación completa de certificado. Imágenes externas y evidencia técnica incompleta conservan sus avisos. No se implementó recuperación de contraseña ni acceso social.
