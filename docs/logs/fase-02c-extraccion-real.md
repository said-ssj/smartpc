# Fase 2C: extracción y verificación del catálogo real
Fecha: 2026-12-03 (America/Lima).

## Resultado
Se completó el pendiente de Antigravity usando la conexión autenticada de Supabase disponible en Codex. No se necesitó recibir ni guardar una cadena PostgreSQL de RYA.

El primer lote real se extrajo, se validó con el contrato existente, se importó en un PostgreSQL 17 local aislado y se volvió a importar sin duplicados ni cambios de contenido.

No se modificó RYA, no se creó Supabase destino ni se aplicaron migraciones remotas. El clúster local de verificación quedó detenido al finalizar; no se configuró como base activa del backend.

## Revisión de la entrega
Se leyó el ADR adjunto y su copia en docs/decisions, los scripts, contrato, exportador, importador y pruebas de Antigravity. La ausencia de conexión descrita en su registro era una limitación de aquella sesión. Codex sí dispone de lectura del proyecto rasudbiaxwyoojxxdutz.

La carga real utilizó el importador y la migración SQL existentes, sin modificar código de aplicación.

## Extracción real y precisión
Se reutilizaron las 12 consultas y listas blancas del exportador. Se compusieron como CTE dentro de una única consulta SELECT ejecutada mediante el conector Supabase en una transacción REPEATABLE READ READ ONLY.
Se registraron la instantánea, aislamiento y fecha del servidor.

El JSON se recibió como texto del servidor y se decodificó en Python con parse_float=Decimal. No se convirtió dinero ni atributos numéricos a float. Se normalizaron timestamps y se creó el paquete mediante build_lot_bundle y write_bundle_file, conservando validación de columnas, dependencias, hashes y procedencia.

No se exportaron usuarios, pedidos, pagos, costos internos ni identificadores de actores. No se descargaron binarios de imágenes. Las notas comerciales permitidas por el contrato siguen siendo contenido que la futura API debe filtrar antes de exposición pública.

Archivos locales de trabajo del proyecto, excluidos de Git:
- database/backups/rya-lot1-mcp-snapshot-20261203.json: instantánea permitida, antes del enriquecimiento del contrato.
- database/backups/rya-lot1-real-20261203.json: paquete validado para el importador.
- database/source/lot1-mcp-snapshot.sql: consulta de lectura utilizada.
- database/backups/VERIFICACION_LOTE_REAL.json: informe de comprobación.
- database/backups/MANIFIESTO_LOTE_REAL.json: manifiesto sin filas de catálogo.

SHA-256 del contenido contractual del paquete:
01c6c9d1c4ee8c12aa957a6ac4316a4e8028149bfa7234b548787a6da686faff

## Conteos exportados e importados
| Tabla | Filas |
|---|---:|
| categorias | 14 |
| marcas | 38 |
| tipos_producto | 1 |
| productos | 111 |
| imagenes_producto | 179 |
| atributos_tecnicos | 111 |
| atributos_categoria | 21 |
| valores_atributo_producto | 938 |
| familias_perfil_asesoria | 2 |
| perfiles_asesoria | 3 |
| reglas_presupuesto_perfil | 18 |
| compatibilidad_cpu_chipset | 100 |

Todos los conteos que tenían línea base coincidieron con la revisión previa. El lote tiene 111 productos, incluidos 65 componentes principales y 46 periféricos. No eleva fichas comerciales a soporte técnico certificado.

## Verificación local sobre datos reales
Se creó un clúster nuevo en el directorio de trabajo de Codex, escuchando únicamente en 127.0.0.1 sobre un puerto libre distinto de 5432. No se tocó el servicio PostgreSQL existente.

Base: smartpc_real_verification.
Directorio del clúster: C:\Users\alvar\Documents\Codex\2026-12-03\new-chat\work\lot1-real-pg-20261203-verified.
Puerto usado durante la comprobación: 63714.
Estado final: detenido.

Pasos y resultados:
1. Preparación explícita del esquema con apply_schema_migration.
2. Dry-run del lote real: todas las inserciones se revirtieron; las 12 tablas quedaron con cero filas.
3. Primera carga real: conteos de las 12 tablas idénticos al manifiesto.
4. Lectura de todas las filas y columnas importadas: igualdad con el paquete, comparando decimales exactos, UUID y timestamps normalizados.
5. Segunda carga real: mismos conteos y mismo contenido de todas las columnas.
6. Detención del clúster aislado.

La prueba demuestra importación idempotente del paquete actual en ese destino local vacío. No demuestra sincronización de futuras bajas del origen; el importador hace upsert y no elimina registros que desaparezcan del lote. Antes de reutilizarlo como sincronizador recurrente se debe decidir esa política.

El primer intento del helper local quedó esperando un pipe heredado de pg_ctl. Se detuvo únicamente ese helper y su clúster vacío, se corrigió la redirección y se ejecutó la comprobación completa en otro clúster nuevo. No se alteraron scripts de aplicación ni servicios ajenos.

## Corrección del procedimiento anterior
El parámetro -ApplySchema se aplica únicamente junto con -Execute. Por tanto:
- Un dry-run sobre una base vacía no crea las tablas aunque incluya -ApplySchema.
- Para comprobar dry-run antes de cargar datos, preparar primero el esquema de forma explícita en el destino local independiente.
- Esa preparación persiste DDL, pero el dry-run posterior no persiste filas.

La verificación real de esta intervención siguió exactamente esa separación.
Para otro destino nuevo, puede prepararse el esquema con la función existente, usando una variable de entorno local y sin imprimir secretos:

~~~powershell
cd "C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc"
Push-Location backend
try {
    @'
import os
from app.migration.importer import apply_schema_migration
apply_schema_migration(os.environ["SMARTPC_LOCAL_DATABASE_URL"])
'@ | & .\.venv\Scripts\python.exe -
} finally {
    Pop-Location
}
~~~

Después, usar el paquete real existente con import-local-lot1.ps1: primero sin -Execute para ROLLBACK, luego con -Execute y nuevamente con -Execute para comprobar repetición. Esto requiere que SMARTPC_LOCAL_DATABASE_URL apunte a una base local propia disponible; no se dejó configurada esa variable para el backend.

## Suite existente
scripts/test.ps1:
- Ruff check y formato: correctos, 40 archivos.
- Pytest: 24/24.
- PLUnit: 3/3.
- Angular/Vitest: 2/2.
- Sigue el aviso conocido de depreciación TestClient/HTTPX; no se cambiaron dependencias.

## Qué sigue pendiente
- Elegir y autorizar el destino Supabase independiente y su configuración cuando corresponda.
- Implementar modelos SQLAlchemy, repositorios y API de catálogo de lectura.
- Excluir notas internas y campos comerciales privados de los DTO públicos.
- Implementar el motor Prolog y el frontend en sus fases.
- Revisar información técnica y licencias/pertinencia de imágenes antes de publicación.
- Definir una política de actualización y bajas si se desea refrescar el catálogo más adelante.

No hace falta repetir la extracción para iniciar la fase de API: existe un paquete real validado y una prueba local completa. Leer también docs/logs/fase-02c-extraccion-real.md.

