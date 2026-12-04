# Antigravity — Fase 4A: motor explicable de compatibilidad

Trabaja en `C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc`. Implementa solo normalización y motor lógico; no añadas aún API de configurador ni pantallas.

## Contexto obligatorio

Lee `AGENTS.md`, ADR 0002 (especialmente sus ocho defectos a evitar), ADR 0003, los registros de fases 3 y 3B si existe, `backend/app/functional/`, `backend/app/logic/engine.py`, `prolog/main.pl` y sus tests. Revisa la fuente Java ya identificada en ADR 0002 antes de reutilizar reglas; documenta cualquier fuente inaccesible, no la inventes.

Reutiliza el catálogo real existente y el puente Janus con respaldo controlado. Prolog contiene actualmente comprobaciones técnicas mínimas, no un motor de compatibilidad de dominio. No escribas sobre RYA ni cambies el esquema remoto para esta fase.

## Implementación

1. Audita los atributos efectivamente disponibles por rol y su procedencia. Registra qué reglas pueden evaluarse y qué datos faltan. No confundas una clave del diccionario con un atributo presente en los productos.
2. Define un contrato inmutable de componentes normalizados con UUID, rol, atributos tipados, unidad, procedencia y estado de revisión. Reutiliza las funciones puras existentes y conserva `None`; no inventes consumos, dimensiones, adaptadores ni evidencia técnica.
3. Define resultados por regla con código estable, componentes implicados, estado, explicación pública, condiciones y datos faltantes. Mantén separadas la conclusión lógica y la calidad de la evidencia. El estado final sigue `INCOMPATIBLE > POR_VERIFICAR > CONDICIONAL > VERIFICADA`; una lista vacía no equivale a verificación.
4. Implementa en Prolog las reglas que permitan los datos: socket CPU/placa, tipo y capacidad de RAM, plataforma/chipset genérico, formatos de placa/gabinete y límites físicos o eléctricos solo cuando existan magnitudes interpretables. Clasifica las reglas restantes como no evaluables y explica el dato necesario. No deduzcas compatibilidad física desde el nombre comercial.
5. Una incompatibilidad explícita en atributos puede producir un conflicto, declarando que usa datos de catálogo pendientes de revisión. Una coincidencia de fichas comerciales nunca certifica el ensamblaje. La matriz genérica no acredita modelo/revisión/BIOS. No seleccionar una revisión arbitraria ni convertir ausencia de fila en soporte o rechazo concluyente.
6. No mezcles TDP, potencia base, máxima y potencia continua de fuente; no certifiques suficiencia eléctrica con métricas incompletas. Las condiciones conocidas y los datos pendientes deben conservarse incluso si otro conflicto domina el resultado global.
7. Amplía `PrologEngine` con una operación de dominio tipada, compartida por Janus y subproceso. Usa objetivos fijos y parámetros enlazados; para el respaldo usa transporte estructurado de datos, nunca texto de usuario concatenado como código Prolog. Limita tamaño y tiempo de evaluación.
8. Aísla los hechos por evaluación: no permitas que hechos dinámicos de una solicitud contaminen otra, tampoco con llamadas concurrentes o tras una excepción. Prefiere datos pasados como argumentos; si usas estado temporal, justifica y prueba su aislamiento.

## Pruebas y aceptación

- PLUnit y Pytest verifican conflictos explícitos, coincidencias no certificadas, atributos faltantes, condiciones y las cuatro precedencias.
- Prueba entrada vacía y configuraciones parciales: los controles omitidos quedan visibles, no se presentan como un ensamblaje completo verificado.
- Prueba paridad semántica entre transportes disponibles, aislamiento entre evaluaciones, entradas maliciosas como datos y timeout/fallo controlado. Si un transporte no está disponible, declara qué no pudo probarse.
- Añade una prueba de adaptación con el lote real local, sin depender de disponibilidad de RYA y sin exigir que el catálogo comercial produzca `VERIFICADA`.
- Los fixtures sintéticos pertenecen exclusivamente a tests. Ningún archivo de hechos de producción contiene productos inventados.
- Ejecuta `scripts/test.ps1`. Actualiza `prolog/README.md`, documenta el contrato y crea `docs/logs/fase-04a-motor-compatibilidad.md` con cobertura, reglas no evaluables y evidencia de ejecución.

No crear endpoints ni UI, recomendaciones por presupuesto, IA externa, autenticación, persistencia, migraciones remotas, commit/push ni despliegues. Entrega código funcional y pruebas, no otro plan.
