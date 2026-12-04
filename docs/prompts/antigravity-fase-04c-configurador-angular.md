# Antigravity — Fase 4C: configurador visual Angular

Trabaja en `C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc`. Implementa esta fase después de verificar 3B y 4B. No amplíes el trabajo a recomendaciones o autenticación.

## Inspección

Lee `AGENTS.md`, ADR 0002/0003, registros 3B/4A/4B, `docs/api/README.md`, modelos/servicios de catálogo, rutas y estilos existentes. Respeta el diseño propio de SmartPC; no aplicar reglas de Canchero. Reutiliza Angular standalone, formularios y servicios HTTP existentes.

## Implementación

1. Añade una ruta de configurador integrada a la navegación. Presenta los siete roles CPU, PLACA, RAM, ALMACENAMIENTO, GPU, FUENTE y GABINETE usando solo productos activos del catálogo real.
2. Permite elegir, quitar y sustituir componentes, incluyendo cantidades conforme al contrato real de 4B. Los selectores usan filtros del catálogo; no cargues ni copies productos ficticios. Maneja carga, vacío, error y selección inválida.
3. Envía la selección al endpoint 4B. Muestra subtotal, total PEN y desglose recibidos del servidor. No añadas checkout, compra, stock ni pagos.
4. Presenta estado global, evaluación por regla, conflictos, condiciones, datos faltantes y completitud. Distingue claramente `POR_VERIFICAR` de un error y de una incompatibilidad. No muestres una etiqueta verde de compatibilidad certificada basada solo en fichas comerciales.
5. Al cambiar la selección, invalida el resultado anterior o señálalo como pendiente de recalcular. Cancela/descarta respuestas antiguas para que una evaluación lenta no reemplace la de la selección vigente. Evita solicitudes duplicadas y reintentos infinitos.
6. Usa controles accesibles, etiquetas, foco y mensajes comprensibles; no dependas únicamente del color. Comprueba tamaños de escritorio y móvil. Conserva avisos honestos de imágenes no disponibles.
7. Mantén la selección en memoria durante esta fase. No presentes un botón de guardar en cuenta ni persistencia inexistente. Angular habla únicamente con FastAPI, sin credenciales PostgreSQL ni acceso directo al esquema privado.

## Aceptación y entrega

- Pruebas de selección/sustitución/eliminación, cantidades según API, estados pendientes/conflictivos, respuesta antigua y fallo del backend/motor.
- `npm run build` y `scripts/test.ps1` correctos; explica cualquier advertencia relevante sin declarar como ejecutados controles que no corriste.
- Navegador: construir una selección parcial y otra con los roles disponibles, abrir al menos un conflicto o dato pendiente y confirmar que el resultado corresponde a la selección visible.
- Verificar Angular → FastAPI → login lector → Supabase y ejecución real de Prolog. Si falta una dependencia, documentar qué tramo está probado y cuál no.
- Actualizar README y crear `docs/logs/fase-04c-configurador-angular.md` con archivos, pruebas, evidencias y límites para decidir el encargo 5A.

No crear usuarios, guardar configuraciones en BD, generar recomendaciones, inventar benchmarks ni desplegar. No ejecutar `db push`, migraciones remotas, commit/push ni alterar RYA. Entrega la interfaz implementada, no solo diseños o un plan.
