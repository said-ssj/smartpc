# Prompt para Antigravity — SmartPC, fase 2B

Trabaja en:
C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc

Continúa SmartPC desde su fase 1 existente. Ejecuta la fase 2B: preparar la migración reducida y reproducible desde RYA-Tech y verificarla en un destino local independiente. No reinicialices el proyecto. Este encargo no incluye construir todavía todo el catálogo Angular ni el motor de recomendación.

## Lee primero
1. AGENTS.md.
2. README.md, docs/environment.md y docs/architecture/overview.md.
3. docs/logs/fase-01-inicializacion.md.
4. docs/migration/ryatech-migration-plan.md.
5. docs/migration/revision-rya-2026-12-03.md.
6. database/source/rya-review-2026-12-03.json: captura real de columnas, tipos, PK/FK, restricciones, índices, funciones, triggers y conteos.
7. docs/prompts/antigravity-fase-02b.md, este encargo.

Copias de entrega de los archivos 5 y 6:
C:\Users\alvar\Documents\Codex\2026-12-03\new-chat\outputs\REVISION_RYA_PARA_SMARTPC.md
C:\Users\alvar\Documents\Codex\2026-12-03\new-chat\outputs\RYA_SMARTPC_EVIDENCIA.json

Fuente Java inspeccionada:
https://github.com/said-ssj/RYA-Tech
Commit f762bb4c9bac0cb362b38f1a3c2c74a8fa6594e0
Copia disponible:
C:\Users\alvar\Documents\Codex\2026-12-03\new-chat\work\rya-tech-source

Si revisas una versión diferente, registra el commit y las diferencias relevantes. Los datos capturados no son un dump restaurable ni semillas del catálogo. No finjas que ya se exportaron o importaron filas.

## Contexto confirmado
SmartPC es un proyecto académico de Lenguajes de Programación. Stack existente: Python/FastAPI, SQLAlchemy/Psycopg, Angular/TypeScript, SWI-Prolog con Janus/respaldo por subproceso y NumPy. Mantén las capas routers → services → repositories → models/integrations. No cambies versiones por rutina.

RYA original: proyecto Supabase rasudbiaxwyoojxxdutz, exclusivamente de lectura.
- El backend real usa rya de forma explícita.
- rya tiene 112 tablas; public tiene 9 tablas y una vista.
- Hay 147 productos en rya; 111 cumplen activo AND vendible AND NOT is_deleted.
- Entre ellos hay 65 componentes principales: 14 CPU, 11 placas, 5 RAM, 20 almacenamiento, 5 GPU, 5 fuentes y 5 gabinetes.
- Los restantes elegibles son periféricos. No inventes productos de refrigeración.
- public tiene otros 80 productos y 550 especificaciones. No hay coincidencias exactas por ID, SKU ni nombre normalizado con los productos rya. No mezcles public en el primer lote.
- EAV: 117 atributos, 21 relaciones atributos/categoría, 1.483 valores totales; 938 valores elegibles aplicando también filtros de soft delete del atributo y valor.
- 68 productos elegibles tienen ficha comercial CATALOG_TECH_ marcada como pendiente de revisión. Ninguno debe certificarse por tener una ficha.
- Las 17 CPU normalizadas y la única revisión de placa están vinculadas a productos eliminados. Las 139 evidencias verificadas tampoco cubren productos elegibles. No reactivar ni remapear esas filas hacia otros UUID.
- Hay 100 reglas genéricas CPU/chipset; no equivalen a soporte certificado por modelo/revisión/BIOS.
- tipos_componente está vacía. Hay 2 familias de asesoría, 3 perfiles y 18 reglas de distribución presupuestaria. No se aplican automáticamente en el motor actual.
- benchmarks_cpu, reglas_compatibilidad y reglas_motor_pc están vacías.
- Las tablas de configuraciones originales contienen datos de clientes: no copiarlos.
- Las pruebas de fase 1 pasan: Ruff, 12 Pytest, 3 PLUnit y 2 Angular. Hay una advertencia de TestClient/HTTPX; no convertir este encargo en una actualización de dependencias.

## Límites de actuación
- Nunca escribir, restaurar, aplicar DDL, ejecutar funciones mutadoras, desactivar triggers ni “corregir” el proyecto RYA original.
- No crear un proyecto Supabase remoto, ejecutar db push, aplicar migraciones remotas o desplegar sin una autorización explícita posterior.
- No usar SQLAlchemy create_all como gestor de esquema.
- No guardar secretos en Git, argumentos impresos, logs ni artefactos. No copiar actores/identidades del origen.
- No importar usuarios, sesiones, roles de clientes, pagos, pedidos, carritos, mensajes privados, favoritos ni configuraciones existentes.
- No insertar productos, fichas, benchmarks, evidencia o precios ficticios en seeds ni UI. Los fixtures de tests aislados pueden contener datos sintéticos claramente identificados, sin publicarse como catálogo.
- No modificar PATH global ni instalar software con privilegios administrativos.
- No hacer commit ni push por este encargo. Preservar cambios preexistentes; en la revisión anterior el contenido de fase 1 estaba sin seguimiento en Git.
- Consulta las habilidades Supabase/Postgres disponibles y la ayuda real de la CLI antes de generar migraciones o comandos; no adivines flags o formatos actuales.

## Trabajo que debes completar

### 1. Decisión de esquema y contrato del lote
Crea un ADR con el esquema reducido y responsabilidades.
Propuesta inicial: esquema privado smartpc, acceso por FastAPI/SQLAlchemy, autenticación e identidad en fase posterior. Si eliges otra opción por una razón concreta del proyecto, documenta la razón.

Primer lote:
- categorias, marcas, tipos_producto, productos;
- atributos_tecnicos, atributos_categoria, valores_atributo_producto;
- imagenes_producto;
- familias_perfil_asesoria, perfiles_asesoria, reglas_presupuesto_perfil;
- compatibilidad_cpu_chipset como referencia genérica con una etiqueta explícita de alcance.

No es una orden de copiar las 12 tablas literalmente. Mantén los nombres/IDs que ayuden a la trazabilidad y elimina dependencias ajenas al alcance. Evita una abstracción de migración sobredimensionada.

Define explícitamente:
- filtro de publicación de origen;
- columnas permitidas por tabla;
- cierre de dependencias por IDs, incluidos ancestros de categorías;
- política de IDs y trazabilidad del origen;
- tratamiento de timestamps y soft delete;
- exclusión de costo_referencia y de created_by/updated_by/deleted_by;
- política para URLs, descripciones y notas internas, sin borrarlas o publicarlas accidentalmente;
- moneda de referencia: el Java usa PEN; documenta la procedencia, sin atribuir moneda a una columna inexistente;
- decimal para precio contractual;
- qué datos se mantienen solo en cuarentena/referencia.

El catálogo inicial puede conservar los 111 elegibles, mientras que el configurador solo mapea los 65 componentes a roles. No excluir periféricos silenciosamente ni convertirlos en piezas de PC.

### 2. Extracción reproducible y solo lectura
Implementa un script con dry-run por defecto, tabla/columna permitida y manifiesto de resultados.
El script no debe ejecutar SQL arbitrario enviado por el usuario ni interpolar identificadores de entrada libre.
Para el origen utiliza una transacción explícita de solo lectura y SELECT parametrizados; el proyecto origen debe estar fijado o comprobado contra el ref conocido. No invoques funciones como recalcular_configuracion o validar_presupuesto_pc: escriben.

No inventes credenciales. Si tienes acceso autenticado de lectura, exporta solo el lote aprobado por el manifiesto a database/source/ o backups, excluidos de Git. Si no tienes acceso, deja el exportador completo y probado con fixtures; describe el paso real pendiente.

Los conteos de 2026-12-03 son una línea base, no constantes que deban forzarse si el origen cambió. Informa diferencias. Obtén una instantánea consistente para una exportación real o documenta cómo impides mezclar cambios entre páginas.

Incluye conteos por tabla, fecha, versión del exportador, huellas del contenido y lista de omisiones. No confundir una captura de metadatos con una exportación de datos.

### 3. Normalización y procedencia
Implementa funciones puras de conversión del contrato de origen al lote destino, con tipos claros.
Conserva valor original, unidad, familia, campo y estado de revisión cuando corresponda.
Monta el diccionario necesario desde ProductTechnicalData y LegacyProductTechnicalReader; documenta equivalencias como cache_l3_kb → l3_mb y MHz/MT/s/GB/W.

No mezcles potencia de fuente, consumo, TDP, PBP, PPT o MTP. Dato ausente debe continuar ausente.
Separa CATALOG_TECH_ comercial de evidencia técnica normalizada/verificada. Las notas internas no deben convertirse en filtros públicos.
Si los datos comerciales activos no tienen evidencia suficiente, mantén su estado POR_VERIFICAR.

Define roles propios y mapeo explícito por categoría/slug, por ejemplo CPU, PLACA, RAM, ALMACENAMIENTO, GPU, FUENTE y GABINETE. Son vocabulario de SmartPC, no filas supuestamente existentes en tipos_componente.

### 4. Esquema local e importación segura
Prepara SQL versionado en database/ para un PostgreSQL local de pruebas independiente.
Respeta la convención de migraciones existente; si usas la CLI Supabase, descubre su ayuda y genera los archivos con su comando de migración.
El destino nunca puede resolver al host/ref de RYA. Comprueba este bloqueo antes de cualquier conexión de escritura.
Exige selección explícita del destino y evita comandos destructivos o DROP CASCADE.
Crea las tablas mínimas y sus restricciones, sin replicar las 112 tablas.

Importa con parámetros, transacción, orden de dependencias y estrategia explícita de repetición. Repetir una carga no debe duplicar filas ni borrar datos ajenos. No prometas un dry-run fiable si realiza escrituras persistentes.
Mantén registros privados del origen fuera del destino y del control de versiones.

Si PostgreSQL/Docker local está disponible, prueba una restauración aislada y verifica conteos/PK/FK/tipos. Si no lo está, completa los artefactos y declara la prueba de integración pendiente. No crees infraestructura remota para eludir ese límite.

### 5. Documentación y validación
Actualiza el plan de migración distinguiendo:
- revisión de fuentes completada;
- extracción efectuada o pendiente;
- esquema/importación local probados o pendientes;
- despliegue remoto no autorizado;
- fase de API/motor todavía pendiente.

Crea docs/logs/fase-02b-preparacion-migracion.md con los cambios, decisiones, comandos, resultados, exclusiones y limitaciones. Actualiza README solo donde el estado cambie.

Ejecuta scripts/test.ps1 tras cambios importantes y pruebas necesarias del exportador/importador:
- producto eliminado/no publicado queda fuera;
- referencias a categorías/marcas/atributos se conservan;
- columnas de personas y costos internos no salen;
- un EAV conserva exactamente un tipo de valor;
- moneda/precio/Decimal y unidades no se alteran por redondeos;
- segunda carga es repetible;
- se rechaza RYA como destino;
- no se eleva una ficha comercial a VERIFICADA;
- conteos reales coinciden con el manifiesto de esa exportación.
Los tests sintéticos deben quedar solo en tests y no ser seeds de catálogo.

## Reglas para fases posteriores, no implementar todo ahora
Conserva en el ADR los defectos que se deben evitar al migrar PcBuilderServiceImpl:
- combinarResultados debe propagar POR_VERIFICAR; precedencia propuesta INCOMPATIBLE > POR_VERIFICAR > CONDICIONAL > VERIFICADA;
- no fijar VERIFIED en cada componente por defecto;
- no escoger una revisión de placa arbitraria;
- no inferir soporte exacto desde una matriz genérica;
- respetar presupuesto estricto o separar explícitamente alternativas fuera de presupuesto;
- precio más alto no implica más rendimiento;
- no sustituir datos de potencia ausentes por números presentados como evidencia;
- Prolog debe concentrar inferencia; Python normalización/orquestación; SQL integridad; NumPy análisis con datos realmente disponibles.
No implementar aún autenticación, frontend completo, carrito, pedidos, inventario operativo o pagos.

## Criterios de entrega
Entrega una solución concreta y revisable con archivos locales, pruebas y explicación de lo realmente ejecutado.
No basta con repetir el informe o proponer un plan.
No afirmes que se migró a Supabase si solo se generó SQL.
Si falta una conexión, termina todo el trabajo independiente y enumera exactamente qué validación real falta y cómo ejecutarla, sin solicitar secretos por chat.

