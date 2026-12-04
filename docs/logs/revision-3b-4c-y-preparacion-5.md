# Revisión de entregas 3B–4C y preparación de fase 5

Fecha: 2026-12-03 (America/Lima).

## Alcance

Continuación de la revisión y preparación de encargos separados para Antigravity, siguiendo la solicitud previa del usuario. Se revisaron los cinco registros aportados desde Downloads y su correspondencia con el código local. No se modificó código de aplicación ni se implementó el recomendador.

## Evidencia repetida en esta revisión

- `scripts/test.ps1`: Ruff correcto (55 archivos formateados), 46 Pytest, 12 PLUnit y 9 Angular aprobados. Permanece el aviso deprecado TestClient/httpx.
- `npm run build`: correcto; 406.20 kB iniciales. Persisten avisos SCSS de catálogo (4.18 kB) y configurador (6.12 kB), frente a umbral informativo 4 kB.
- Conexión SQL real usando la configuración local, sin imprimir ni copiar credenciales: `current_user=smartpc_fastapi_reader`, `transaction_read_only=on`, TLS activo, 111 productos y permiso INSERT sobre productos falso. La comprobación de escritura fue de privilegios efectivos, no una nueva batería de intentos DML.
- FastAPI TestClient usando BD remota y Prolog real: consultas CPU/placa HTTP 200 y evaluación Ryzen 5 7600 + ASUS PRIME B760M-A WIFI D4 HTTP 200, `INCOMPATIBLE`, regla socket `CONFLICTO`, modo `janus`, total `1538.00 PEN`. Esta es una comprobación HTTP en proceso, no una nueva prueba de navegador ni de servidor Uvicorn publicado.
- No se repitieron las interacciones Angular en navegador descritas en los registros de Antigravity. No se afirma haber vuelto a comprobar sus capturas o red.

## Hallazgos para la fase siguiente

Los archivos y pruebas respaldan avanzar desde la fase 4 hacia el recomendador. Las fichas comerciales y la matriz genérica siguen sin certificar compatibilidad exacta. La completitud de roles del configurador no elimina las condiciones de BIOS, conectores o refrigeración.

Se leyeron del destino los tres perfiles activos (`PROGRAMACIÓN`, `GAMING-CASUAL`, `EDICIÓN-DE-VIDEO`) y sus 18 reglas. No hay regla de reparto para ALMACENAMIENTO. La ausencia no autoriza omitir el disco ni inventar una fila; el siguiente encargo exige definir la semántica de reparto y mantener la restricción de presupuesto total.

La revisión del puente Janus encontró que el timeout actual cubre la llamada Prolog, mientras la adquisición de `RLock` no tiene plazo propio. No se presenta como fallo de las pruebas existentes; es un límite que debe abordarse al introducir búsqueda masiva y un plazo global en 5A.

TLS actual utiliza `sslmode=require` según la configuración/documentación existente: cifra la conexión, pero no se presenta como verificación completa de identidad del servidor. La mejora `verify-full` con raíz oficial sigue documentada como pendiente.

## Cambios documentales

- Creados prompts independientes `antigravity-fase-05a-recomendacion-backend.md` y `antigravity-fase-05b-asesor-angular.md`.
- Actualizado plan de fases para reflejar entregas y apuntar a los nuevos encargos.
- Añadida referencia a los nuevos encargos en README.
- Este registro conserva qué verificaciones fueron repetidas y cuáles proceden de los informes aportados.

No se crearon roles, secretos ni migraciones, no hubo escrituras remotas, commit/push ni despliegues. Las únicas modificaciones de esta intervención son documentación. Verificación adicional: enlaces relativos y presencia de límites/aceptación en ambos encargos.
