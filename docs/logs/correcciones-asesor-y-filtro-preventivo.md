# Correcciones del asesor y del configurador

Fecha: 2026-12-04 (America/Lima).

## Solicitud

Se leyó el chat compartido «Anotar corrección de inicio» (`6b1247c2-166c-83e9-9707-4d3a3cbadff4`). Sus pendientes concretos eran simplificar el asesor, tratar el presupuesto como máximo, ofrecer alternativas de distintos precios, investigar Programación con S/2,500 y ocultar candidatos con incompatibilidad confirmada. La implementación y sus límites se describen en ADR 0007.

## Cambios

- Nuevo endpoint de consulta sin persistencia `/api/v1/configurator/candidates`, con selección, rol, búsqueda, orden y paginación. Reutiliza catálogo, snapshot de la solicitud, DTOs públicos y ConfiguratorService/Prolog. Filtra antes de paginar y devuelve el conteo de opciones incompatibles ocultas.
- Sustitución de roles únicos y suma de cantidades de RAM/almacenamiento evaluadas contra la selección actual. Se validan IDs/roles/cardinalidades en el servidor. Los datos insuficientes permanecen visibles y no se confunden con un conflicto confirmado.
- El selector del frontend cancela respuestas anteriores al modificar la selección y vuelve a consultar al abrir una categoría. La misma lógica se utiliza en armado manual y al comenzar por un componente. Sin una selección inicial se conserva la consulta habitual de catálogo.
- Se conserva la evaluación interna posterior, incluidos los diagnósticos de configuraciones importadas o editadas.
- Prolog conserva alternativas económicas y de mayor precio además del ranking por reparto del perfil. La selección final de dos/tres alternativas incorpora extremos de precio y, si corresponde, una intermedia. Las propuestas siguen reevaluándose con precios autoritativos y aritmética exacta; no se añaden benchmarks ni productos inventados.
- Asesor: «Presupuesto máximo (S/)», perfil sin código duplicado, mensajes sencillos, tarjetas con piezas/precios/total y comparación directa. Cobertura, criterios y estadísticas NumPy quedan en desplegables cerrados. Se distingue una búsqueda sin resultados de una truncada o fallida.
- Badges compartidos sin punto y con radio de 6 px; etiqueta de verificación del selector con el mismo radio.

## Investigación con catálogo real

- Programación con S/2,500: resultado sin propuestas, búsqueda EXHAUSTED, sin truncamiento de candidatos/nodos/tiempo. El presupuesto orientativo guardado en el perfil no garantiza disponibilidad de un armado a ese precio.
- Con S/3,500: alternativas de S/2,914, S/3,104 y S/3,494; 4,130 combinaciones válidas, 11,332 nodos, sin truncamiento. La económica usa Ryzen 5 7600, ASRock B650M Pro RS, un kit DDR5 de 32 GB, Crucial P3 de 500 GB, MSI MAG A650BN y Montech AIR 903 MAX. No se necesita inventar una configuración a S/2,500.
- ASRock B550M-HDV seleccionada: 2 CPU AM4 visibles y 12 incompatibles ocultas; los Intel no aparecen. Los candidatos visibles conservan condiciones/estado pendiente de revisión.
- Se observó una respuesta 504 al agotarse el plazo global de seis segundos en una llamada remota; una repetición completó la búsqueda en 4,671 ms. Se conservó el error explícito y el límite existente; no se convirtió en «sin propuestas» ni se ocultó. La revisión posterior en navegador completó la misma búsqueda correctamente.

## Archivos

Backend: DTOs/routers del configurador, nuevo `configurator_candidates_service.py`, mapper de tarjetas de CatalogService expuesto para reutilización y criterios documentados en AdvisorService. Prolog: `recommendation.pl` y su prueba de reserva económica. Frontend: servicio/modelo y selector del configurador, textos/presentación del asesor, badges compartidos y estilo de etiqueta de verificación. Pruebas: integración del configurador, specs de configurador y asesor. ADR 0007 y este registro.

## Verificación final

- `scripts/test.ps1`: Ruff correcto, 60 Pytest, 19 PLUnit y 20 Angular aprobados, salida 0. Aviso conocido TestClient/httpx conservado.
- Integración real en PostgreSQL local aislado + Prolog: filtro AM4/Intel antes de paginación, conteos, conservación de estados por verificar/condicionales, restauración al quitar la placa, búsqueda sin resultados y rechazo de rol manipulado. El lote real se lee del backup ignorado, sin migraciones al remoto.
- Prueba Angular: solicitud de candidatos vinculada a la selección y cancelación/invalidez al quitar una pieza. Asesor: comparación y estadísticas conservadas, información avanzada cerrada, mensajes diferenciados y etiquetas sencillas.
- Prueba Prolog: una propuesta económica con peor ranking de reparto no se pierde; selección de una, dos y tres alternativas.
- Build correcto: 489.80 kB iniciales / 121.87 kB de transferencia estimada. Avisos de SCSS conocidos: catálogo 4.18 kB, cuenta 4.64 kB y configurador 6.50 kB; bajo el error de 8 kB y sin elevar presupuestos.
- Navegador real: elección de B550M-HDV, lista de CPU filtrada (2 visibles, 12 ocultas), búsqueda de Programación con S/3,500, tres precios distintos, comparación directa y detalles técnicos cerrados. Se dejó `/asesor` abierto para revisión.
- Se reinició solo el backend local de SmartPC para cargar los nuevos endpoints y reglas Prolog. Frontend existente en 4201 y backend en 8000 disponibles.

Sin cambios de base de datos, escrituras a RYA, nuevas dependencias, despliegues, commit ni push.
