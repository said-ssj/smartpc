# Antigravity — Fase 5A: recomendación por presupuesto y análisis en backend

Trabaja en `C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc`. Implementa únicamente el backend de esta fase; entrega resultados antes de comenzar 5B.

## Punto de partida y lectura obligatoria

Lee `AGENTS.md`, ADR 0002/0003, `docs/logs/resumen-fases-3b-a-4c.md`, `docs/logs/revision-3b-4c-y-preparacion-5.md`, `docs/api/README.md`, el contrato de compatibilidad, `ConfiguratorService`, `PrologEngine`, `prolog/rules/compatibility.pl` y `backend/app/analytics/stats.py`. Revisa los modelos `PerfilAsesoria` y `ReglaPresupuestoPerfil`, sus datos reales y la referencia Java identificada en ADR 0002 antes de reutilizar heurísticas.

Las fases 3B–4C ya están implementadas. Hay conexión SQL real con `smartpc_fastapi_reader`, RLS y TLS al proyecto SmartPC `owigqwbyubyjctvikxga`. Conserva las credenciales locales sin mostrarlas. Nunca escribir ni ejecutar migraciones sobre RYA `rasudbiaxwyoojxxdutz`.

El configurador actual evalúa una selección, pero todavía no busca alternativas. Reutiliza su normalización, cardinalidad, evaluación, precios y DTOs; no dupliques el motor ni reconstruyas el catálogo.

## 1. Contrato y reglas de perfiles

1. Audita los tres perfiles activos: `PROGRAMACIÓN`, `GAMING-CASUAL`, `EDICIÓN-DE-VIDEO`. Usa su ID estable como entrada y expón códigos/nombres desde BD sin quitar tildes arbitrariamente. Carga familias, perfiles y reglas mediante consultas en lote con el login lector.
2. La entrada pública contiene perfil válido, presupuesto PEN exacto y cantidad de alternativas acotada. Prohíbe campos extras y cifras no finitas, presupuestos fuera de rango y solicitudes sin presupuesto. No aceptes precios, puntuaciones ni veredictos del cliente. Mantén esta primera versión sin componentes fijados por el usuario para acotar la búsqueda.
3. Verificación inicial de datos: hay 18 reglas de presupuesto, seis roles por perfil y **ninguna regla ALMACENAMIENTO**. No omitas el almacenamiento por esa ausencia ni insertes una regla inventada. Los seis roles CPU/PLACA/RAM/ALMACENAMIENTO/FUENTE/GABINETE deben estar presentes; GPU es obligatoria si lo exige el perfil o no hay salida gráfica evaluable sin ella.
4. Define en un ADR la interpretación de `obligatorio`, prioridades y porcentajes: presupuesto total y requisitos del perfil son restricciones; los rangos de reparto son orientación explicable salvo justificación verificada de otra semántica. No exijas que todos los máximos sumen 100 ni fuerces GPU al perfil que permite omitirla. Informa desviaciones de reparto, cobertura ausente y decisiones adoptadas. No presentes prioridades CPU/GPU como benchmarks.
5. Exige RAM total conocida >= `ram_minima_gb` respetando semántica de kits de 4B. Dato ausente no demuestra cumplimiento. Reutiliza la regla iGPU/salida de vídeo sin duplicarla fuera de Prolog.

## 2. Búsqueda declarativa acotada

1. Python funcional prepara candidatos activos por rol, atributos normalizados y precios del servidor. PostgreSQL consulta e impone integridad. **Prolog expresa la selección por restricciones y la búsqueda**; no basta con generar todo el producto cartesiano en Python y llamar a Prolog solo para decorar el resultado.
2. Dinero contractual en Decimal; transporta precios/presupuesto a Prolog en céntimos enteros exactos. Cada resultado aceptado cumple `total <= presupuesto`; reutiliza la evaluación y recalcula el precio en servidor antes de devolverlo. Prohíbe flotantes para factibilidad o límites de dinero.
3. Amplía el puente existente con operación tipada de búsqueda, objetivos fijos, JSON enlazado/stdin, límites de tamaño y aislamiento de solicitudes. Reutiliza los predicados de compatibilidad; una alternativa con un conflicto explícito no puede aparecer como recomendada.
4. Un resultado puede ser una **propuesta por verificar**, con condiciones y magnitudes pendientes visibles, pues el lote comercial no permite certificar BIOS/QVL/conectores. No elimines todas las opciones solo porque su estado sea `POR_VERIFICAR`; tampoco ocultes los riesgos ni devuelvas `VERIFICADA` por coincidencia comercial. La completitud de roles no acredita que se pueda usar la PC sin refrigeración adicional: conserva esa condición y señala que su coste no está incluido si no hay producto en catálogo.
5. Acota candidatos, nodos/evaluaciones, memoria, alternativas y tiempo total de solicitud. Evita materializar todas las combinaciones. Una llamada de evaluación con timeout de 3 s no limita una búsqueda que haga cientos de llamadas: usa un plazo global que incluya espera del lock Janus, búsqueda y reevaluación, pasando solo el tiempo restante. La implementación actual de Janus espera un `RLock` sin plazo; atiende ese punto al introducir búsqueda sin romper 4A/4B.
6. Devuelve métricas de cobertura: candidatos originales/considerados, nodos o combinaciones explorados, truncamiento, motivo de parada y alcance. Distingue búsqueda terminada sin propuestas de búsqueda limitada sin propuestas. Solo afirmar ausencia de solución cuando se haya demostrado para el dominio declarado; nunca afirmar inexistencia en todo el catálogo después de recortar candidatos.
7. Orden determinista documentado y deduplicación por IDs/cantidades. Prioriza cumplimiento del perfil y explica el criterio de desempate sin anunciar «mejor rendimiento» o una garantía de óptimo global sin prueba. No introduzcas alternativas fuera del presupuesto en esta fase.

## 3. API y NumPy aplicado

1. Añade lectura de perfiles y operación de recomendación bajo `/api/v1/`, siguiendo los contratos/errores actuales. Documenta request, resultados, límites, condiciones y metadatos de búsqueda. No persistir solicitudes ni propuestas.
2. Cada alternativa incluye selección compatible con el request de 4B, total/desglose PEN, requisitos del perfil, desviaciones del reparto y evaluación explicable. Reutiliza DTOs existentes cuando su significado sea el mismo.
3. Usa NumPy para estadísticas descriptivas reales de precios por rol y/o de las alternativas evaluadas. Incluye tamaño y definición de la muestra, unidad, faltantes y alcance. No mezcles el catálogo completo con una muestra truncada ni calcules rendimiento desde el precio. Muestra vacía/singular/constante requiere tratamiento explícito sin NaN/Infinity en JSON.
4. Las estadísticas aproximadas son descriptivas; totales, porcentajes contractuales y decisiones de presupuesto se mantienen exactos fuera de float64. No mutar los datos originales al preparar matrices.
5. Conserva errores diferenciados de BD y motor; un fallo técnico no debe convertirse en «no hay propuestas». No filtrar notas privadas, SQL, DSN, verificadores ni trazas por ninguna respuesta.

## 4. Pruebas y aceptación

- Unitarias/PLUnit de requisitos de perfil, iGPU frente a GPU obligatoria, RAM por kits, presupuesto justo y exceso de 0.01 PEN, candidatos insuficientes, datos faltantes y porcentajes incompletos.
- Una propuesta siempre incluye almacenamiento aunque falte su regla de reparto; no afirma que el porcentaje ausente provenga de la BD.
- Búsqueda reducida con solución conocida, sin solución demostrada, truncamiento con y sin propuestas, deduplicación y orden reproducible. Comprueba límites de memoria/tiempo, espera Janus y concurrencia con `/configurator/evaluate`, sin contaminación entre solicitudes.
- Prueba que cada alternativa respeta perfil, precio exacto, completitud y ausencia de conflictos al reevaluarla con el motor real; no usar solo mocks.
- Estadísticas de muestra vacía/singular/constante, exclusión de faltantes y población/muestra identificada.
- Integración PostgreSQL local + RLS + Prolog real con lote existente; comprobación adicional de API contra el Supabase destino usando la credencial lectora, sin escribir datos. No exigir que todo perfil/presupuesto produzca propuestas.
- Ejecuta `scripts/test.ps1`, actualiza `docs/api/README.md`, README, documentación del motor/ADR y crea `docs/logs/fase-05a-recomendacion-backend.md` con ejemplos medidos, tiempos, límites y resultados.

Sin Angular nuevo, autenticación, persistencia, benchmarks inventados, datos ficticios fuera de tests, ampliación de privilegios, DDL remoto, `db push`, `create_all`, commit/push ni despliegues. Entrega implementación y pruebas, no otro plan.
