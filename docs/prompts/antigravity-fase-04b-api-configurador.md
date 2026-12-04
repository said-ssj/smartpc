# Antigravity — Fase 4B: API de evaluación del configurador

Trabaja en `C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc`. Ejecuta solo esta fase tras revisar la entrega 4A. El flujo remoto requiere además cerrar 3B.

## Inspección y límites

Lee `AGENTS.md`, ADR 0002/0003, los registros 3B/4A, contratos de catálogo y contrato real de `PrologEngine`. Reutiliza routers → services → repositories → models/integrations. SmartPC: `owigqwbyubyjctvikxga`; nunca escribir sobre RYA. Conserva el login lector y el esquema privado.

## Implementación

1. Define y documenta un endpoint de evaluación bajo `/api/v1/`, siguiendo los nombres del proyecto. Es una operación sin persistencia aunque use POST. Admite configuraciones parciales.
2. La entrada contiene UUID de productos y cantidades acotadas donde corresponda. Decide y documenta cardinalidad por rol: CPU/placa/fuente/gabinete y GPU única para el alcance inicial; RAM y almacenamiento requieren semántica explícita. No interpretes un kit de RAM como módulos individuales ni multipliques su capacidad dos veces. Si faltan metadatos del kit, informa la limitación.
3. Valida UUID, tipos, duplicados, cantidades y tamaño de solicitud. Resuelve productos activos y roles canónicos en servidor mediante consultas en lote. Rechaza IDs inexistentes, periféricos o productos asignados a un rol incorrecto con errores públicos estables.
4. Obtén precios y atributos desde la BD, nunca del navegador. Calcula subtotales y total con Decimal en PEN. No conviertas dinero a float para decidir límites. Si se admite presupuesto opcional, muestra cumplimiento o exceso exacto sin iniciar un recomendador.
5. Adapta los datos al motor 4A; Prolog sigue siendo la autoridad de las reglas de compatibilidad. Devuelve evaluaciones, estado global, condiciones, campos faltantes, alcance y completitud separados. La ausencia de GPU puede ser admisible solo si existe una justificación evaluable; la ausencia de un rol no debe pasar inadvertida.
6. Conserva `POR_VERIFICAR` por procedencia comercial. No publiques notas internas, metadatos privados, SQL, trazas, rutas locales ni credenciales en respuestas o explicaciones.
7. Define errores distintos para configuración ausente, BD inaccesible y motor no disponible/timeout. Un fallo del motor no puede convertirse en un resultado compatible o en una lista vacía exitosa.

## Aceptación

- Pruebas HTTP de selección parcial y completa, cantidades, UUID inválido/inexistente, rol incorrecto, producto inactivo, conflicto, datos pendientes y fallo del motor.
- Pruebas de total Decimal, entrada manipulada y aislamiento de datos privados.
- Pruebas de integración con PostgreSQL local + RLS/login restringido; el motor ejecuta reglas reales, no solo mocks.
- Al cerrar 3B, comprobar por HTTP al menos una evaluación con IDs reales del destino remoto y diferenciarla de los tests locales. No prometer compatibilidad certificada.
- Ejecutar `scripts/test.ps1`, actualizar `docs/api/README.md` y crear `docs/logs/fase-04b-api-configurador.md`.

No implementar Angular, recomendaciones, autenticación, guardado, DDL remoto, `db push`, commit/push ni despliegues. No reconstruir catálogo ni duplicar las reglas Prolog en Python.
