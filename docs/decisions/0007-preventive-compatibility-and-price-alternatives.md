# ADR 0007 — Selección preventiva y alternativas por precio

Fecha: 2026-12-04 (America/Lima).
Estado: implementado.

## Problema

El selector ofrecía el catálogo completo de cada categoría y mostraba los conflictos solo después de seleccionar. El asesor presentaba demasiados detalles internos y su ranking podía eliminar propuestas económicas del acumulador antes de devolver alternativas.

## Selección preventiva

`POST /api/v1/configurator/candidates` recibe IDs, roles, cantidades y filtros. El servidor carga el catálogo activo y la matriz una vez, valida la selección original y evalúa cada incorporación o sustitución con ConfiguratorService y el motor Prolog existente. No se duplican reglas físicas en TypeScript ni Python.

Una incorporación a CPU/placa/GPU/fuente/gabinete sustituye el rol. RAM y almacenamiento suman una unidad al producto existente o agregan una nueva línea, respetando los límites de kits/unidades/líneas. Se excluye un candidato cuando una regla que lo involucra concluye CONFLICTO o INCOMPATIBLE. Un conflicto ajeno en una configuración importada no bloquea todas las categorías.

Los resultados se ordenan y paginan después de filtrar, con conteos reales. Se conservan candidatos POR_VERIFICAR o CONDICIONAL, explicando que no representan certificación. La evaluación posterior del armado y la validación del servidor permanecen activas. El endpoint no escribe ni comparte cachés de selección entre usuarios; el plazo de evaluación es de diez segundos y los fallos no se convierten en listas aparentemente compatibles.

El frontend invalida solicitudes/opciones al cambiar la selección y calcula nuevamente al abrir cada categoría en ambas modalidades. No precarga siete consultas remotas por cada cambio. Sin selección previa utiliza el catálogo habitual: aún no existen restricciones cruzadas.

## Asesor

El presupuesto es un máximo, con aritmética exacta en céntimos/Decimal. El acumulador Prolog conserva registros económicos y de mayor precio además del ranking de reparto del perfil; sigue acotado a tres veces el tamaño de su reserva anterior.

Con dos o tres alternativas se devuelven la más económica y la de mayor inversión de la reserva; con tres, una intermedia cercana al punto medio de precios retenidos, desempatada por el ranking anterior. Con una alternativa se mantiene la preferencia por reparto del perfil. No se inventan benchmarks ni se llama «alto rendimiento» a la propuesta más cara. Todos los resultados continúan reevaluándose en el servidor, respetando RAM mínima, roles, presupuesto y ausencia de conflictos.

Los límites de candidatos/nodos/tiempo se mantienen y se informan. No se promete mínimo global cuando se trunca la búsqueda, ni diversidad de precios si el catálogo no la permite. Las estadísticas NumPy siguen disponibles dentro de información avanzada, separando población completa y muestra de propuestas.

## Interfaz

Copias de uso cotidiano, tarjetas centradas en piezas/precios/total, comparación directa conservada. Criterios del perfil, cobertura y estadísticas se muestran en desplegables cerrados. Los badges de estado y la etiqueta de verificación del selector usan radio de 6 px; se elimina el punto de los badges compartidos.

Sin cambios de esquema, nuevas dependencias, migraciones ni modificaciones del catálogo RYA.
