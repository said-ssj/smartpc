# Revisión de RYA-Tech para SmartPC y siguiente fase
Fecha: 3 de diciembre de 2026, America/Lima.

## 1. Resultado de la revisión
SmartPC puede reutilizar el catálogo y parte de los contratos y reglas de RYA-Tech, pero no debe copiar el esquema completo ni tratar el catálogo comercial como información técnica certificada. La siguiente tarea adecuada es preparar una extracción reproducible y una migración local reducida, con validación de datos. La implementación completa del motor y las pantallas debe venir después de tener esa base.

La revisión de preparación está terminada. No está terminada una migración: no se creó un proyecto destino, no se exportaron filas completas del catálogo, no se cargaron seeds y no se validó un sistema SmartPC de catálogo de extremo a extremo.

Hallazgos determinantes:

1. El backend vigente usa `rya` explícitamente; `public` no es su fuente principal.
2. Hay 147 productos en `rya`, pero solo 111 satisfacen el filtro vigente `activo AND vendible AND NOT is_deleted`. De estos, 65 son componentes principales de PC.
3. Las 17 especificaciones normalizadas de CPU y la única revisión de placa pertenecen a productos inactivos, no vendibles y eliminados lógicamente. Las 139 evidencias verificadas tampoco cubren productos elegibles.
4. Los 68 productos elegibles con ficha comercial declaran “Pendiente de revisión; no certifica compatibilidad”. Los nombres y valores de atributos permiten iniciar el catálogo, pero su presencia no prueba soporte de fabricante.
5. `tipos_componente` está vacía. Copiar el esquema tal cual dejaría sin catálogo de tipos el guardado de componentes del configurador.
6. La selección de presupuesto del motor Java maximiza el gasto dentro del límite; no es una medición de rendimiento. `benchmarks_cpu` está vacía.
7. Hay reglas útiles en Java que deben trasladarse con correcciones: propagación de estados desconocidos, procedencia, revisión de placa explícita, potencia y límites del presupuesto.

## 2. Fuentes, alcance y trazabilidad
- Proyecto Supabase: **RYA Tech's Project**, ref `rasudbiaxwyoojxxdutz`.
- Fuente Java: [said-ssj/RYA-Tech](https://github.com/said-ssj/RYA-Tech), rama main inspeccionada en commit `f762bb4c9bac0cb362b38f1a3c2c74a8fa6594e0`.
- Copia para revisión: `C:\Users\alvar\Documents\Codex\2026-12-03\new-chat\work\rya-tech-source`.
- SmartPC existente: `C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc`.
- Se leyeron reglas AGENTS.md, plan de migración, arquitectura/configuración, inventario completo de tablas de public/rya, columnas, PK/FK, restricciones, índices, funciones, triggers, vista, políticas y permisos.
- Los conteos de las 121 tablas son exactos mediante COUNT(*), no estimaciones de estadísticas. Se agregaron en JSON para no quedar limitados a 100 filas.
- Las consultas remotas propias se ejecutaron en transacciones de lectura. No se ejecutaron las funciones de negocio que actualizan filas.
- Las capturas son observaciones de una base que puede cambiar. No se obtuvo una instantánea única compartida entre todas las consultas.
- El JSON adjunto contiene metadatos, conteos y resultados agregados. **No es un pg_dump ni un respaldo restaurable.**
- No se consultaron contenidos de usuarios, pagos, pedidos, sesiones ni documentos privados. Solo se contaron esas tablas para clasificar el alcance.
- No se descargaron imágenes ni se consultaron sus archivos binarios. No se verificaron todas las URLs ni se certificaron especificaciones contra fabricantes.
- Los tests Java se inspeccionaron como referencia; no se ejecutó el backend Java ni se probó su despliegue.

## 3. Estado real de SmartPC
La fase 1 está construida: FastAPI por capas, Angular, puente SWI-Prolog, utilidades NumPy y scripts. Los modelos de catálogo y el esquema destino siguen pendientes; `Base` de SQLAlchemy no define tablas de negocio y el router es todavía de health.

No se reinicializó el proyecto ni se modificaron su runtime, dependencias o configuraciones. Antes de esta intervención el árbol de Git mostraba los archivos de fase 1 sin seguimiento; se preservó ese estado y no se hizo commit.

El material completo del curso no está incorporado: `docs/course/README.md` es una guía de correspondencia entre paradigmas. No se puede afirmar que se revisaron requisitos académicos que no estén allí.

## 4. Esquemas, objetos y relación entre public y rya
| Objeto inspeccionado | Cantidad |
|---|---:|
| Tablas rya | 112 |
| Tablas public | 9 |
| Vista public | 1 |
| Funciones public + rya | 22 |
| Triggers de usuario en ambos esquemas | 83 |
| Restricciones en ambos esquemas | 482 |
| Índices en ambos esquemas | 231 |
| Tipos ENUM propios en ambos esquemas | 0 |

El backend configura `hibernate.default_schema=${DB_SCHEMA:rya}` y las entidades principales especifican `schema="rya"`. Referencias: [application.properties](https://github.com/said-ssj/RYA-Tech/blob/f762bb4c9bac0cb362b38f1a3c2c74a8fa6594e0/backend/src/main/resources/application.properties#L35), [Producto.java](https://github.com/said-ssj/RYA-Tech/blob/f762bb4c9bac0cb362b38f1a3c2c74a8fa6594e0/backend/src/main/java/com/ecommerce/backend/entity/Producto.java#L13).

`public.productos` contiene 80 productos y `public.especificaciones_tecnicas` 550 filas. No se encontraron coincidencias exactas entre los productos de ambos esquemas por ID, SKU normalizado con trim/lower ni nombre normalizado con trim/lower. Esto descarta una unión directa; no demuestra que nunca existan equivalencias aproximadas.

La vista `public.compatibilidad_cpu_chipset` hace SELECT de `rya.compatibilidad_cpu_chipset`. No es una segunda matriz independiente. No se detectaron FK cruzadas de public/rya a otros esquemas con la consulta utilizada. La dependencia de la vista sí cruza de public a rya.

**Decisión recomendada:** usar rya como fuente del primer lote. Mantener public como referencia histórica separada; no mezclar productos sin una comparación y decisión posteriores.

## 5. Catálogo y calidad
Estado de productos:
- 147 totales.
- 111 activos, vendibles y no eliminados.
- 23 eliminados lógicamente.
- 13 restantes no cumplen el filtro de publicación, sin estar eliminados.
- 0 precios base no positivos.
- 0 SKU duplicados al comparar trim/lower.

| Categoría | Total, incluidos históricos | Elegibles | Elegibles con algún EAV |
|---|---:|---:|---:|
| Procesadores | 32 | 14 | 14 |
| Almacenamiento | 20 | 20 | 20 |
| Placas Madre | 16 | 11 | 11 |
| Teclados | 16 | 15 | 0 |
| Micrófonos | 15 | 15 | 0 |
| Mouse | 13 | 3 | 3 |
| Audifonos | 13 | 13 | 0 |
| Memorias RAM | 7 | 5 | 5 |
| Tarjetas Gráficas | 5 | 5 | 5 |
| Gabinetes | 5 | 5 | 5 |
| Fuentes de Poder | 5 | 5 | 5 |
| Cámaras Web | 0 | 0 | 0 |
| Mousepads | 0 | 0 | 0 |
| Monitores | 0 | 0 | 0 |

Las siete categorías de componentes principales suman 65 elegibles: 14 CPU, 11 placas, 5 RAM, 20 almacenamiento, 5 GPU, 5 fuentes y 5 gabinetes. No hay categoría de refrigeración con productos en el inventario actual; no inventar coolers para completar ensambles.

Los 111 elegibles pueden formar el catálogo inicial, conservando periféricos como catálogo y restringiendo el configurador a los 65 componentes. Esta es una propuesta de alcance para la siguiente fase, no una migración ya aplicada.

### Fichas EAV
- `atributos_tecnicos`: 117 definiciones.
- `atributos_categoria`: 21 relaciones.
- `valores_atributo_producto`: 1.483 filas; 1.477 no eliminadas.
- 938 valores cumplen simultáneamente producto elegible, atributo no eliminado y valor no eliminado.
- 0 valores sin contenido y 0 con más de una de las columnas texto/número/booleano.
- 0 referencias huérfanas a productos o atributos en esta comprobación.
- 1.334 filas pertenecen al prefijo CATALOG_TECH_, sin aplicar el filtro de elegibilidad a ese total.
- 68 productos elegibles tienen el estado comercial pendiente de revisión.
- 43 elegibles no tienen valores EAV; corresponden a periféricos del catálogo. La interfaz debe admitir una ficha incompleta, no rellenarla con especificaciones inventadas.

`ProductTechnicalData` construye campos por familia (cpu, board, ram, storage, gpu, psu, case, etc.) y escribe códigos `CATALOG_TECH_<FAMILIA>_<CAMPO>`, junto con TYPE, SOURCE y STATUS. Los esquemas de campos residen en Java; `campos_ficha_categoria` está vacía. Hay que migrar el contrato de campos relevante, no asumir que la BD contiene por sí sola todas las definiciones de la ficha.

`LegacyProductTechnicalReader` usa una ficha comercial guardada con prioridad para presentación; si no existe, adapta EAV antiguo y tablas normalizadas, anotando conflictos y conversiones. La lógica del configurador tiene su propio orden de lectura. Conviene reemplazar esas precedencias dispersas por una política explícita de procedencia en SmartPC.

Referencias: [ProductTechnicalData.java](https://github.com/said-ssj/RYA-Tech/blob/f762bb4c9bac0cb362b38f1a3c2c74a8fa6594e0/backend/src/main/java/com/ecommerce/backend/service/ProductTechnicalData.java#L13), [LegacyProductTechnicalReader.java](https://github.com/said-ssj/RYA-Tech/blob/f762bb4c9bac0cb362b38f1a3c2c74a8fa6594e0/backend/src/main/java/com/ecommerce/backend/service/LegacyProductTechnicalReader.java#L21).

## 6. Cobertura técnica y límites de la compatibilidad
| Fuente | Filas | Observación |
|---|---:|---|
| especificaciones_cpu | 17 | Todas vinculadas a productos eliminados; 17 con fuente y fecha de verificación; solo 5 con potencia máxima |
| cpu_soporte_memoria | 58 | Depende de especificaciones_cpu; no trasladar como cobertura del catálogo activo |
| revisiones_placa | 1 | Producto eliminado; sin revisión normalizada para las 11 placas elegibles |
| versiones_bios | 4 | Vinculadas a esa revisión de placa |
| compatibilidad_cpu_placa | 7 | Todas SOPORTADO en la BD; datos históricos, sin certificación de pares activos |
| compatibilidad_cpu_chipset | 100 | Matriz genérica socket/generación/chipset; sin enlace propio a fuente técnica |
| fuentes_tecnicas | 20 | Revisar cuáles quedan referenciadas por datos exportables |
| evidencias_dato_producto | 139 | VERIFICADO y vigente en la BD; 0 sobre productos elegibles |
| benchmarks_cpu | 0 | Sin mediciones que permitan afirmar rendimiento |
| reglas_compatibilidad | 0 | La tabla vacía no implica que el backend no tenga reglas |
| reglas_motor_pc | 0 | La implementación efectiva está en Java |

De 154 pares posibles entre 14 CPU y 11 placas elegibles, 37 tienen coincidencia textual con la matriz genérica usando socket/generación/chipset y limpieza de prefijo AMD/Intel. **No son 37 pares certificados por modelo y revisión.** La comparación agregada no ejecuta el servicio Java completo ni comprueba BIOS, fabricante o todas las reglas de una build.

Para SmartPC:
- Separar soporte de plataforma, coincidencia de socket, soporte de modelo/revisión/BIOS y evaluación del ensamble completo.
- Nunca deducir un soporte verificado por ausencia de una regla o por igualdad de socket.
- Mantener cuatro resultados de dominio: INCOMPATIBLE, POR_VERIFICAR, CONDICIONAL, VERIFICADA; la precedencia global propuesta es en ese orden.
- Mantener el detalle de cada regla y su procedencia; un resultado booleano solo no representa conocimiento incompleto.
- Una condición de BIOS no es un conflicto físico: explicar qué falta y qué acción permitiría resolverlo.
- No reactivar los productos eliminados ni sustituir sus UUID por los de modelos parecidos para obtener “cobertura”.
- Etiquetar información histórica o comercial como tal, incluso si contiene una URL de fuente.

## 7. Backend Java: qué reutilizar y qué corregir
La revisión es estática sobre el commit indicado; los efectos en producción no se ejecutaron.

| Área | Referencia | Traslado a SmartPC |
|---|---|---|
| Catálogo, paginación y filtros EAV | ProductoServiceImpl, ProductoRepository | Reutilizar contratos, validación de rangos y orden estable; retirar dependencia obligatoria de inventario |
| Fichas por familia y unidades | ProductTechnicalData, LegacyProductTechnicalReader | Adaptar a Pydantic y normalización funcional, conservando notas/procedencia |
| CPU/placa/BIOS | PcBuilderServiceImpl, validarCpuPlaca | Llevar inferencia a Prolog; distinguir matriz genérica de soporte exacto |
| RAM, gabinete, refrigeración, PSU y salida de video | PcBuilderServiceImpl | Reutilizar las reglas verificables, sin convertir datos ausentes en éxito |
| Configuraciones de usuario | ConfiguracionPcServiceImpl | Reutilizar ideas de propiedad, bloqueo, cantidad y presupuesto; identidad nueva y concurrencia a revisar |
| Asesoría | familias/perfiles/reglas_presupuesto | Usar los 3 perfiles como referencia; las reglas de reparto requieren adaptación |
| Pruebas de dominio Java | PcBuilderServiceTest, ConfiguracionPcServiceTest, ProductTechnicalDataIntegrationTest | Trasladar escenarios, corrigiendo expectativas inseguras; no copiar el framework |

### Hallazgos que no deben trasladarse sin corrección
1. **Agregación de estados:** `combinarResultados` (líneas 663–691) cambia el estado por INCOMPATIBLE y por CONDICIONAL, pero no lo degrada ante reglas POR_VERIFICAR. Si la plataforma quedó VERIFICADA y falta un dato de otra regla, el estado global puede seguir VERIFICADA. Requiere un caso de regresión.
2. **Etiqueta constante:** `construirComponenteOpcion` fija `compatibility("VERIFIED")` (línea 1260) incluso aunque el resultado global se calcule por otra vía. La etiqueta debe derivarse de una evaluación real y de su alcance.
3. **Selección por precio:** `esMejorEnsamble` (1392–1417) favorece el mayor precio que no supera presupuesto y, si todos lo superan, el menor exceso. No usa benchmarks. El texto no debe prometer “mejor rendimiento” por gastar más.
4. **Presupuesto:** el recomendador puede devolver un total superior al límite acompañado de un aviso. Propuesta para SmartPC: respetar el máximo en resultados aceptados y devolver falta de solución o una alternativa explícitamente separada.
5. **Consumo:** `calcularConfiguracion` selecciona el primer atributo numérico cuyo código contiene potencia/consumo/TDP o termina en _w (líneas 865–884). Esto puede mezclar potencia de fuente, capacidad térmica o métricas distintas. Usar campos y unidades por rol; TDP/PBP/PPT/MTP no son intercambiables.
6. **Valores de respaldo:** el recomendador usa estimaciones de 65 W para CPU y 150 W para GPU cuando faltan datos (1137–1144); además hay valores de presentación de respaldo. No presentarlos como mediciones ni evidencia.
7. **Revisión de placa:** varias rutas escogen `revisiones.get(0)` si no se indica revisión. Exigir selección explícita cuando haya ambigüedad.
8. **Reglas de reparto:** hay 18 filas en `reglas_presupuesto_perfil`, pero `PcBuilderServiceImpl` no consulta ese repositorio ni usa sus porcentajes. Los rangos no forman por sí solos un presupuesto completo y no incluyen almacenamiento. No afirmar que el motor actual aplica esas 18 reglas.
9. **Tipos vacíos:** la carga inicial cae a categorías cuando no hay tipos. El guardado, en cambio, exige un tipo real en `tipos_componente`. Definir una tabla canónica y su vínculo explícito con categorías.
10. **Concurrencia:** el servicio comprueba propiedad y presupuesto, pero no se verificó un bloqueo/versionado integral de la configuración frente a cambios concurrentes. La fase de persistencia debe probar cambios simultáneos, no depender solo de cálculos en memoria.

Escenarios útiles ya presentes como referencia Java: soporte oficial, selección incompleta, BIOS ausente/antigua, socket igual sin evidencia, RAM incompatible, componentes bloqueados y matriz chipset. No se ejecutaron esos tests en esta intervención.

## 8. Funciones SQL: decisiones por implementación leída
Las 22 definiciones están en el JSON. Las funciones mutadoras se inspeccionaron, no se ejecutaron.

| Función | Decisión | Motivo |
|---|---|---|
| `public.rls_auto_enable` | No copiar | Infraestructura de public del proyecto origen; RETURNS event_trigger, SECURITY DEFINER. No es lógica de SmartPC. |
| `rya.actor_actual` | Adaptar después | Lee current_setting('rya.actor_id',true); requiere un actor confiable del backend y ámbito por transacción. |
| `rya.actualizar_auditoria` | Simplificar | Mantenimiento de timestamps y soft delete; evitar duplicación con auditar_fila. |
| `rya.actualizar_total_pc` | Conservar concepto | Trigger que llama recalcular_configuracion; adaptar esquema y probar inserción/cambio/traslado/borrado. |
| `rya.auditar_fila` | Adaptar después | Auditoría con actor; bloquea restauraciones de filas eliminadas. No importar IDs de clientes. |
| `rya.bloquear_historial` | Posponer | Solo si SmartPC incorpora un historial propio inmutable. |
| `rya.cancelar_pedido_pendiente` | Excluir | Lógica de pedidos, pagos, stock, reservas o devoluciones fuera del alcance. |
| `rya.confirmar_pago_verificado` | Excluir | Lógica de pedidos, pagos, stock, reservas o devoluciones fuera del alcance. |
| `rya.consumir_reserva` | Excluir | Lógica de pedidos, pagos, stock, reservas o devoluciones fuera del alcance. |
| `rya.entrada_stock` | Excluir | Lógica de pedidos, pagos, stock, reservas o devoluciones fuera del alcance. |
| `rya.historial_estado_pedido` | Excluir | Lógica de pedidos, pagos, stock, reservas o devoluciones fuera del alcance. |
| `rya.liberar_reserva` | Excluir | Lógica de pedidos, pagos, stock, reservas o devoluciones fuera del alcance. |
| `rya.proteger_componentes_fijos` | Conservar concepto | Impide modificar/borrar componentes bloqueados. Conservar también la autorización y transacción del servicio. |
| `rya.proteger_eventos_borrador_tecnico` | Posponer | Historial de borradores de administración; no necesario para catálogo de lectura. |
| `rya.recalcular_configuracion` | Conservar concepto | SUM(cantidad*precio_snapshot) de componentes no eliminados; actualiza configuraciones_pc. No es una función de lectura. |
| `rya.registrar_devolucion_stock` | Excluir | Lógica de pedidos, pagos, stock, reservas o devoluciones fuera del alcance. |
| `rya.reservar_stock` | Excluir | Lógica de pedidos, pagos, stock, reservas o devoluciones fuera del alcance. |
| `rya.validar_categoria_parent` | Conservar concepto | Evita autorreferencia y ciclos recursivos de categorías. |
| `rya.validar_detalle_pedido` | Excluir | Lógica de pedidos, pagos, stock, reservas o devoluciones fuera del alcance. |
| `rya.validar_estado_pedido` | Excluir | Lógica de pedidos, pagos, stock, reservas o devoluciones fuera del alcance. |
| `rya.validar_presupuesto_pc` | Adaptar | Bloquea la configuración FOR UPDATE, recalcula y valida precio/disponibilidad comercial. No ejecutada en origen. |
| `rya.vencer_reservas` | Excluir | Lógica de pedidos, pagos, stock, reservas o devoluciones fuera del alcance. |

Los triggers de auditoría de las tablas principales llaman `auditar_fila`, no basta con copiar `actualizar_auditoria`. Este último permite limpiar soft delete, mientras que `auditar_fila` bloquea la reactivación sin proceso de restauración. No copiar ambos comportamientos sin una política única.

El código actual hace referencia opcional a `rya.restaurar_atributo_catalogo(uuid,uuid,text)` mediante `CatalogAttributeRestorer`, pero esa función no aparece en el inventario actual. Es un ejemplo concreto de divergencia entre scripts/código y BD. No ejecutar los scripts manuales de RYA para “poner al día” el origen como parte de SmartPC.

## 9. Claves, restricciones y orden de adaptación
Relaciones comprobadas:
- productos → categorias, marcas y tipos_producto.
- valores_atributo_producto → productos y atributos_tecnicos.
- atributos_categoria → categorias y atributos_tecnicos.
- imagenes_producto → productos.
- especificaciones_cpu → productos y fuentes_tecnicas.
- cpu_soporte_memoria → especificaciones_cpu y fuentes_tecnicas.
- revisiones_placa → productos y fuentes_tecnicas.
- versiones_bios → revisiones_placa y fuentes_tecnicas.
- compatibilidad_cpu_placa → especificaciones_cpu, revisiones_placa, versiones_bios y fuentes_tecnicas. La FK de BIOS usa la pareja revisión/id; conservar esa coherencia.
- perfiles_asesoria → familias_perfil_asesoria.
- reglas_presupuesto_perfil → perfiles_asesoria.
- componentes_configuracion → configuraciones_pc, tipos_componente y productos.
- configuraciones_pc → usuarios, especialidades, modos_configurador, categorias_perfil, perfiles_uso y subperfiles_uso.

La configuración no puede copiarse sin adaptar esas dependencias. Para el primer lote, omitir relaciones con perfiles vacíos y dejar identidad/persistencia de configuraciones para una fase posterior; no crear todas las tablas solo para satisfacer las FK originales.

Restricciones relevantes:
- EAV exige exactamente un valor tipado y UNIQUE(producto_id, atributo_id).
- SKU y slug de producto son únicos.
- Categorías tienen slug único y validación contra ciclos.
- Cantidad de componentes > 0; precio snapshot y total no negativos.
- La unicidad de componentes incluye configuración, tipo y producto; no impide dos productos diferentes del mismo tipo. SmartPC debe decidir cardinalidades por rol explícitamente.
- El check de estados de configuraciones está NOT VALID y contiene COTIZADA. Diseñar estados apropiados para SmartPC y validar los datos destino; no copiar ese check como prueba de limpieza.
- No se detectaron ENUM propios que obliguen a una fase separada de tipos. Los estados se controlan principalmente con CHECK.

Orden recomendado del lote de catálogo: categorías y ancestros → marcas/tipos_producto → productos elegibles → atributos_tecnicos requeridos → relaciones de atributos/categoría → valores → imágenes → familias/perfiles/reglas de presupuesto → matriz chipset como referencia genérica. Un exportador debe obtener el cierre de dependencias por IDs, no copiar ciegamente todas las filas auxiliares.

El esquema destino debe ser independiente. Se propone un esquema privado `smartpc` servido por FastAPI/SQLAlchemy, documentado mediante ADR antes de implementarlo; esto es una recomendación nueva, no una decisión histórica del usuario.

## 10. Identidad, permisos y almacenamiento
No copiar usuarios, contraseñas, sesiones, roles/asignaciones de clientes, favoritos, configuraciones privadas, pedidos o pagos. Los campos created_by/updated_by/deleted_by del catálogo deben omitirse o sanearse en el destino. Conservar UUID de productos y sus dependencias exportables ayuda a mantener relaciones; los actores de auditoría pertenecen a la nueva aplicación.

Revisión de metadatos y Advisor:
- public: 9 tablas con RLS habilitado, sin políticas registradas.
- rya: 9 tablas con RLS habilitado y 103 sin RLS.
- anon/authenticated no tienen USAGE en rya en la comprobación realizada. No se deduce que todas esas tablas sean accesibles públicamente.
- No se recuperó una lista efectiva de esquemas expuestos de PostgREST; el resultado nulo de la configuración consultada no prueba que el Data API esté apagado.
- La vista public.compatibilidad_cpu_chipset usa privilegios de su propietario y posee permisos amplios para anon/authenticated. El Advisor la señala. No se probó escritura remota ni se explotó este acceso.
- El Advisor informa 21 funciones rya sin search_path fijado, avisos sobre rls_auto_enable y protección de contraseñas filtradas deshabilitada.
- rls_auto_enable devuelve event_trigger: el aviso de ejecutabilidad no demuestra que una invocación RPC ordinaria sea válida.
- No se modificaron estos objetos ni la configuración de seguridad original.

Para el destino, combinar privilegios mínimos, esquema privado y autorización de FastAPI; cuando se expongan tablas, habilitar RLS y crear políticas acordes al acceso. Si se crea una vista expuesta, revisar security_invoker. Las políticas y privilegios cumplen funciones distintas: [RLS](https://supabase.com/docs/guides/database/postgres/row-level-security), [seguridad del Data API](https://supabase.com/docs/guides/api/securing-your-api).

Referencias del Advisor: [vista con privilegios del propietario](https://supabase.com/docs/guides/database/database-linter?lint=0010_security_definer_view), [search_path de funciones](https://supabase.com/docs/guides/database/database-linter?lint=0011_function_search_path_mutable), [RLS sin políticas](https://supabase.com/docs/guides/database/database-linter?lint=0008_rls_enabled_no_policy). Esta revisión no es una auditoría integral de seguridad del comercio original.

### Imágenes
- Bucket `productos`: público, máximo 8 MiB, JPEG/PNG/WebP/AVIF.
- 335 filas de imágenes en total, 227 no eliminadas y 179 sobre productos elegibles.
- Todos los 111 productos elegibles tienen al menos una imagen principal no eliminada.
- Solo 10 filas totales apuntan al almacenamiento público de este proyecto; 8 de las 179 elegibles. La mayoría son externas.
- Hay 22 URLs elegibles de Unsplash y 9 de miniaturas de Google. Esto requiere revisión de pertinencia/licencia antes de publicar, no asumir correspondencia con el producto.
- No se comprobó disponibilidad HTTP ni licencia individual. Copiar el bucket no migraría la galería completa.
- Primero preservar URLs y su procedencia. Una futura copia de archivos requiere su propio manifiesto y verificación; no descargar arbitrariamente URLs del catálogo desde el servidor.

## 11. Reparto de responsabilidades recomendado
| Capa | Responsabilidad |
|---|---|
| PostgreSQL | Integridad, catálogo, relaciones, cantidades, dinero decimal, índices y sumas persistidas |
| FastAPI | Contratos, autorización, orquestación y acceso al repositorio |
| Python funcional | Normalizar campos/unidades, mapear categorías a roles, filtrar y transformar sin efectos laterales |
| SWI-Prolog | Inferencia explicable de compatibilidad, condiciones, datos faltantes y búsqueda por restricciones |
| NumPy | Estadísticas de precios, distribución presupuestaria y matrices de atributos documentados |
| Angular | Presentar catálogo, fichas, procedencia, condiciones y estados de información incompleta |

No usar NumPy para fingir benchmarks ni para sustituir Decimal en el cálculo contractual de dinero. No repetir en Python las mismas reglas que luego se ejecutarán en Prolog.

## 12. Verificación de SmartPC
Se ejecutó `scripts/test.ps1` sobre el proyecto existente:
- Ruff check: correcto.
- Ruff format --check: 30 archivos correctos.
- Pytest: 12/12 correctos.
- SWI-Prolog PLUnit: 3/3 correctos.
- Angular/Vitest: 2/2 correctos.
- Una advertencia de depreciación de TestClient/HTTPX. No se actualizaron dependencias durante la revisión.

Esto prueba la base de fase 1. No prueba catálogo, migración, RLS destino, recomendaciones ni compatibilidad real, que aún no están implementados en SmartPC.

## 13. Siguiente trabajo concreto para Antigravity
**Fase 2B: preparar el esquema reducido y el flujo reproducible de extracción/importación local.**

Entregables:
1. ADR de esquema destino y selección de tablas/columnas.
2. Manifiesto de exportación explícito y script de origen estrictamente de lectura, con modo dry-run.
3. Validación de tipos, dependencias, precios, soft delete y procedencia.
4. SQL de migración local revisable y carga parametrizada en un destino de pruebas independiente.
5. Diccionario de atributos por familia y roles canónicos, sin catálogo ficticio.
6. Pruebas de importación repetible, FK, filtros y ausencia de datos personales.
7. Registro de resultados; preparar el paso siguiente de catálogo API, sin construir aún todo el frontend ni el motor.

No hay todavía un destino Supabase autorizado y configurado. Preparar y validar localmente lo que sea posible. No crear proyectos de nube, aplicar migraciones remotas, corregir RYA ni desplegar. Si el entorno local no está disponible, entregar comandos/artefactos completos y declarar la verificación pendiente, sin afirmar que se restauró.

El prompt adjunto describe tareas y criterios de aceptación. Para más adelante quedan: aprobación de destino remoto, carga real controlada, endpoints de catálogo, autenticación propia, persistencia de builds, motor Prolog y pantallas.

## Anexo A. Inventario completo y clasificación propuesta
Las decisiones son de alcance de SmartPC; “excluir” no significa eliminar nada del origen. Los conteos privados se incluyen solo como agregados, sin datos de filas. La clasificación detallada con motivos está en el JSON.

| Tabla | COUNT(*) exacto | Decisión propuesta |
|---|---:|---|
| `public.categorias` | 22 | Excluir del primer lote |
| `public.detalle_pedido` | 0 | Excluir del primer lote |
| `public.especialidades` | 0 | Excluir del primer lote |
| `public.especificaciones_tecnicas` | 550 | Excluir del primer lote |
| `public.pedidos` | 0 | Excluir del primer lote |
| `public.perfiles_hardware` | 0 | Excluir del primer lote |
| `public.productos` | 80 | Excluir del primer lote |
| `public.rol` | 2 | Excluir del primer lote |
| `public.usuarios` | 2 | Excluir del primer lote |
| `rya.almacenes` | 1 | Excluir |
| `rya.aplicaciones_cupon` | 0 | Excluir |
| `rya.atributos_categoria` | 21 | Conservar datos filtrados |
| `rya.atributos_tecnicos` | 117 | Conservar datos filtrados |
| `rya.benchmarks_cpu` | 0 | Adaptar estructura; datos en cuarentena |
| `rya.borradores_tecnicos` | 1 | Posponer |
| `rya.borradores_tecnicos_eventos` | 3 | Posponer |
| `rya.campos_ficha_categoria` | 0 | Posponer |
| `rya.carritos` | 10 | Excluir |
| `rya.categorias` | 14 | Conservar datos filtrados |
| `rya.categorias_perfil` | 0 | Posponer |
| `rya.categorias_soporte` | 0 | Excluir |
| `rya.clientes_pago` | 4 | Excluir |
| `rya.comparaciones_producto` | 0 | Posponer |
| `rya.compatibilidad_cpu_chipset` | 100 | Conservar datos filtrados |
| `rya.compatibilidad_cpu_placa` | 7 | Adaptar estructura; datos en cuarentena |
| `rya.componentes_configuracion` | 0 | Adaptar estructura; iniciar sin datos privados |
| `rya.comprobantes` | 0 | Excluir |
| `rya.configuraciones_pc` | 6 | Adaptar estructura; iniciar sin datos privados |
| `rya.contacto_tienda` | 1 | Excluir |
| `rya.contenido_editorial` | 0 | Excluir |
| `rya.cotizacion_venta_detalle` | 0 | Excluir |
| `rya.cotizaciones_venta` | 0 | Excluir |
| `rya.cpu_soporte_memoria` | 58 | Adaptar estructura; datos en cuarentena |
| `rya.cupones` | 0 | Excluir |
| `rya.detalle_pedido` | 79 | Excluir |
| `rya.devoluciones` | 0 | Excluir |
| `rya.direcciones_usuario` | 0 | Excluir |
| `rya.documentos_producto` | 0 | Posponer |
| `rya.ejecuciones_motor_pc` | 0 | Posponer |
| `rya.entregas_licencia` | 0 | Excluir |
| `rya.envios` | 0 | Excluir |
| `rya.especialidades` | 0 | Posponer |
| `rya.especificaciones_cpu` | 17 | Adaptar estructura; datos en cuarentena |
| `rya.estrategias_presupuesto` | 0 | Posponer |
| `rya.etapas_ensamblaje` | 0 | Excluir |
| `rya.evaluaciones_compatibilidad` | 0 | Adaptar estructura; iniciar sin datos privados |
| `rya.eventos_auditoria` | 0 | Posponer |
| `rya.eventos_seguridad` | 0 | Excluir |
| `rya.evidencias_dato_producto` | 139 | Adaptar estructura; datos en cuarentena |
| `rya.existencias` | 147 | Excluir |
| `rya.familias_perfil_asesoria` | 2 | Conservar datos filtrados |
| `rya.favoritos` | 1 | Posponer |
| `rya.fuentes_tecnicas` | 20 | Adaptar estructura; datos en cuarentena |
| `rya.garantias` | 0 | Excluir |
| `rya.historial_administrativo` | 13 | Excluir |
| `rya.historial_checkout` | 0 | Excluir |
| `rya.historial_envios` | 0 | Excluir |
| `rya.historial_estados_pedido` | 125 | Excluir |
| `rya.historial_precios` | 0 | Posponer |
| `rya.imagenes_producto` | 335 | Conservar datos filtrados |
| `rya.intentos_acceso` | 0 | Excluir |
| `rya.intentos_pago` | 0 | Excluir |
| `rya.items_carrito` | 47 | Excluir |
| `rya.licencias_software` | 0 | Excluir |
| `rya.marcas` | 57 | Conservar datos filtrados |
| `rya.mensajes_ticket` | 1 | Excluir |
| `rya.metodos_pago` | 3 | Excluir |
| `rya.modos_configurador` | 3 | Adaptar estructura; iniciar sin datos privados |
| `rya.movimientos_inventario` | 0 | Excluir |
| `rya.necesidades_perfil` | 0 | Posponer |
| `rya.ordenes_ensamblaje` | 0 | Excluir |
| `rya.pagos` | 43 | Excluir |
| `rya.pedidos` | 95 | Excluir |
| `rya.perfil_prioridades_componente` | 0 | Posponer |
| `rya.perfiles_asesoria` | 3 | Conservar datos filtrados |
| `rya.perfiles_hardware` | 0 | Posponer |
| `rya.perfiles_programas` | 0 | Posponer |
| `rya.perfiles_uso` | 0 | Posponer |
| `rya.permisos` | 0 | Rediseñar identidad; no copiar registros |
| `rya.plantilla_build_componentes` | 0 | Posponer |
| `rya.plantillas_build` | 0 | Posponer |
| `rya.preguntas_frecuentes` | 0 | Excluir |
| `rya.productos` | 147 | Conservar datos filtrados |
| `rya.productos_relacionados` | 0 | Posponer |
| `rya.productos_software` | 0 | Excluir |
| `rya.programas_uso` | 0 | Posponer |
| `rya.promociones` | 0 | Excluir |
| `rya.promociones_productos` | 0 | Excluir |
| `rya.proveedores` | 0 | Excluir |
| `rya.pruebas_calidad` | 0 | Excluir |
| `rya.recomendaciones_pc` | 0 | Posponer |
| `rya.recomendaciones_pc_detalle` | 0 | Posponer |
| `rya.recuperaciones_cuenta` | 0 | Excluir |
| `rya.reembolsos` | 0 | Excluir |
| `rya.reglas_compatibilidad` | 0 | Posponer |
| `rya.reglas_motor_pc` | 0 | Posponer |
| `rya.reglas_presupuesto_perfil` | 18 | Conservar datos filtrados |
| `rya.requisitos_hardware_perfil` | 0 | Posponer |
| `rya.resenas_producto` | 3 | Excluir |
| `rya.reservas_stock` | 0 | Excluir |
| `rya.revisiones_placa` | 1 | Adaptar estructura; datos en cuarentena |
| `rya.roles` | 0 | Rediseñar identidad; no copiar registros |
| `rya.roles_permisos` | 0 | Rediseñar identidad; no copiar registros |
| `rya.series_producto` | 0 | Excluir |
| `rya.servicios_ensamblaje` | 0 | Excluir |
| `rya.sesiones_usuario` | 0 | Excluir |
| `rya.solicitudes_postventa` | 0 | Excluir |
| `rya.subperfiles_programas` | 0 | Posponer |
| `rya.subperfiles_uso` | 0 | Posponer |
| `rya.tarifas_envio` | 1 | Excluir |
| `rya.tickets_soporte` | 1 | Excluir |
| `rya.tipos_componente` | 0 | Adaptar estructura; iniciar sin datos privados |
| `rya.tipos_producto` | 1 | Conservar datos filtrados |
| `rya.transacciones_pago` | 0 | Excluir |
| `rya.transportistas` | 0 | Excluir |
| `rya.usuarios` | 6 | Rediseñar identidad; no copiar registros |
| `rya.usuarios_roles` | 0 | Rediseñar identidad; no copiar registros |
| `rya.valores_atributo_producto` | 1483 | Conservar datos filtrados |
| `rya.variantes_producto` | 0 | Posponer |
| `rya.versiones_bios` | 4 | Adaptar estructura; datos en cuarentena |
| `rya.webhooks_recibidos` | 0 | Excluir |

La vista public.compatibilidad_cpu_chipset no forma parte de las 121 tablas de ese anexo; es el alias ya descrito de la matriz de 100 filas de rya.

## Anexo B. Columnas de dominio verificadas
Se omiten en esta tabla resumida las columnas comunes de auditoría y soft delete; el JSON conserva tipos, nulabilidad, defaults, PK, FK y checks.

| Tabla | Columnas |
|---|---|
| `rya.categorias` | `id`, `parent_id`, `nombre`, `slug`, `acronimo`, `posicion` |
| `rya.marcas` | `id`, `nombre`, `slug`, `logo_url`, `descripcion` |
| `rya.tipos_producto` | `id`, `codigo`, `descripcion` |
| `rya.productos` | `id`, `categoria_id`, `marca_id`, `tipo_id`, `sku`, `nombre`, `slug`, `descripcion`, `precio_base`, `costo_referencia`, `activo`, `vendible`, `requiere_serie`, `requiere_envio` |
| `rya.imagenes_producto` | `id`, `producto_id`, `url`, `texto_alternativo`, `posicion`, `principal` |
| `rya.atributos_tecnicos` | `id`, `codigo`, `nombre`, `tipo_dato`, `unidad`, `filtrable` |
| `rya.atributos_categoria` | `id`, `categoria_id`, `atributo_id`, `obligatorio`, `orden` |
| `rya.valores_atributo_producto` | `id`, `producto_id`, `atributo_id`, `valor_texto`, `valor_numero`, `valor_booleano` |
| `rya.compatibilidad_cpu_chipset` | `id`, `socket`, `generacion`, `chipset`, `requiere_actualizacion` |
| `rya.familias_perfil_asesoria` | `id`, `codigo`, `nombre`, `descripcion`, `icono`, `posicion`, `activo` |
| `rya.perfiles_asesoria` | `id`, `familia_id`, `codigo`, `nombre`, `descripcion`, `prioridad_cpu`, `prioridad_gpu`, `ram_minima_gb`, `requiere_gpu_dedicada`, `presupuesto_sugerido_min`, `presupuesto_sugerido_max`, `activo` |
| `rya.reglas_presupuesto_perfil` | `id`, `perfil_id`, `tipo_componente_codigo`, `porcentaje_min`, `porcentaje_max`, `obligatorio`, `prioridad` |
| `rya.fuentes_tecnicas` | `id`, `titulo`, `url`, `publicada_el`, `consultada_at`, `version_documento` |
| `rya.especificaciones_cpu` | `producto_id`, `modelo`, `socket`, `familia`, `generacion`, `nucleos`, `hilos`, `frecuencia_base_mhz`, `frecuencia_maxima_mhz`, `cache_l1_kb`, `cache_l2_kb`, `cache_l3_kb`, `potencia_base_w`, `potencia_maxima_w`, `tiene_graficos_integrados`, `modelo_graficos`, `fuente_id`, `verificada_at` |
| `rya.cpu_soporte_memoria` | `id`, `cpu_id`, `tecnologia`, `velocidad_oficial_mt_s`, `capacidad_maxima_gb`, `canales`, `soporta_ecc`, `condiciones`, `fuente_id`, `verificada_at` |
| `rya.revisiones_placa` | `id`, `producto_id`, `modelo`, `revision`, `socket`, `chipset`, `fuente_id`, `verificada_at` |
| `rya.versiones_bios` | `id`, `placa_revision_id`, `version`, `orden`, `publicada_el`, `fuente_id` |
| `rya.compatibilidad_cpu_placa` | `cpu_id`, `placa_revision_id`, `soporte`, `bios_minima_id`, `condiciones`, `fuente_id`, `verificada_at` |
| `rya.evidencias_dato_producto` | `id`, `producto_id`, `atributo_id`, `campo_codigo`, `fuente_id`, `valor_original`, `valor_normalizado`, `unidad`, `confianza`, `estado`, `metodo_extraccion`, `extraido_at`, `verificado_at`, `version_extractor`, `observaciones`, `es_vigente` |
| `rya.tipos_componente` | `id`, `codigo`, `nombre`, `obligatorio` |
| `rya.modos_configurador` | `id`, `codigo`, `nombre`, `descripcion`, `audiencia`, `activo`, `orden` |
| `rya.configuraciones_pc` | `id`, `usuario_id`, `especialidad_id`, `nombre`, `presupuesto`, `moneda`, `estado`, `total_estimado`, `modo_configurador_id`, `categoria_perfil_id`, `perfil_uso_id`, `subperfil_uso_id`, `resolucion_objetivo`, `programas_seleccionados`, `restricciones_motor`, `version_motor` |
| `rya.componentes_configuracion` | `id`, `configuracion_id`, `tipo_componente_id`, `producto_id`, `cantidad`, `bloqueado`, `precio_snapshot`, `es_componente_ancla`, `origen`, `stock_snapshot`, `compatibilidad_snapshot` |
| `rya.evaluaciones_compatibilidad` | `id`, `configuracion_id`, `compatible`, `problemas`, `evaluado_at` |

## Anexo C. Límites y asuntos pendientes
- Exportación de filas elegibles, saneamiento y comparación de hashes: pendientes.
- Destino y restauración real: pendientes.
- Modelos/API de catálogo y sus pruebas: pendientes.
- Validación externa de fichas activas y equivalencias de modelos: pendiente.
- Estado efectivo de todos los endpoints públicos de RYA: no evaluado.
- Disponibilidad/licencia de imágenes: pendiente.
- Material completo del curso: no disponible en la carpeta inspeccionada.
- Inferencia de compatibilidad con información comercial: requiere ADR y pruebas antes de usar “VERIFICADA”.
- La revisión detallada del comercio, pagos y despliegue de RYA queda fuera de SmartPC.

