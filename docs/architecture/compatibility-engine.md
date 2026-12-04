# Contrato del Motor Explicable de Compatibilidad (Fase 4A)

## 1. Separación de responsabilidades

El motor de compatibilidad de SmartPC separa estrictamente tres capas:

1. **Normalización funcional pura (`backend/app/functional/compatibility_contract.py`)**:
   - Convierte filas EAV del catálogo en estructuras inmutables (`NormalizedComponent`, `NormalizedAttributeDatum`, `ChipsetMatrixEntry`).
   - Excluye notas internas y metadatos privados (`CATALOG_TECH_*_INTERNAL_NOTES`, `POWER_NOTES`, `VARIANT_NOTES`, `STATUS`, `SOURCE`).
   - Normaliza tokens de socket (`AM5`, `LGA1700`), generación (`INTEL 12`..`14`, `RYZEN 3000`..`9000`), chipset (`B550`, `B650`, `B760`, `Z790`), memoria (`DDR4`, `DDR5`), formato de placa (`E-ATX`, `ATX`, `MICRO-ATX`, `MINI-ITX` sin colisión de subcadenas) y bus de almacenamiento (`M2`, `SATA`) exclusivamente desde atributos explícitos.
   - Mantiene separados los atributos de potencia (`psu_continuous_w`, `gpu_recommended_psu_w`, `cpu_max_w`, `gpu_board_w`, `board_estimated_w`, `component_power_w`) y conserva ausencias como `None`.

2. **Inferencia lógica declarativa (`prolog/rules/compatibility.pl`)**:
   - Evalúa configuraciones vacías, parciales o completas de forma 100 % pura y sin estado global (sin `assertz`/`retract`).
   - Produce un `CompatibilityEvaluationResult` estructurado con estado global, completitud, roles presentes/faltantes, reglas omitidas, detalle explicable por regla, condiciones acumuladas y datos faltantes.

3. **Puente desacoplado (`backend/app/logic/engine.py`)**:
   - Expone `PrologEngine.evaluate_compatibility(components, chipset_matrix=(), *, timeout_seconds=3.0)`.
   - Implementa paridad semántica entre `JanusPrologEngine` (primario) y `SubprocessPrologEngine` (respaldo vía `stdin`/`stdout` JSON).
   - Aplica límites de seguridad antes de invocar Prolog: máximo 32 componentes, 500 filas de matriz de chipset, 256 KiB de payload UTF-8 y timeout acotado a `(0, 10]` segundos.
   - Envuelve errores mediante excepciones tipadas: `PrologEvaluationError`, `PrologTimeoutError` y `PrologPayloadTooLargeError`.

## 2. Estados, precedencia y evidencia

### Precedencia estricta del estado global

```text
INCOMPATIBLE (4) > POR_VERIFICAR (3) > CONDICIONAL (2) > VERIFICADA (1)
```

### Separación por regla

Cada `RuleEvaluation` distingue dos ejes independientes:

- **`logical_conclusion`**:
  - `COMPATIBLE`: los atributos disponibles satisfacen la regla física/lógica.
  - `CONFLICTO`: existe incompatibilidad directa demostrada por los atributos evaluados.
  - `CONDICIONAL`: la combinación depende de una condición técnica (ej. posible actualización de BIOS, perfil OC, falta de iGPU o falta de disipador incluido).
  - `INDETERMINADO`: falta uno o más atributos requeridos para decidir la regla.
  - `NO_EVALUABLE`: el catálogo actual no dispone de los datos estructurados o certificados necesarios para evaluar esa regla con rigor.
- **`evidence_quality`**:
  - `CERTIFICADA`: componentes respaldados por evidencia oficial certificada (`certified = true`).
  - `COMERCIAL_POR_VERIFICAR`: atributos provenientes de fichas comerciales `CATALOG_TECH_*` pendientes de revisión.
  - `MATRIZ_GENERICA_CHIPSET`: consulta contra `compatibilidad_cpu_chipset` (referencia genérica por socket + generación + chipset).
  - `INSUFICIENTE`: faltan datos o evidencia estructurada.

### Regla de no sobreafirmación

- Una coincidencia entre fichas comerciales (`certified = false`) o una fila sin aviso de BIOS en la matriz genérica **nunca** produce `status = VERIFICADA`; queda acotada a `POR_VERIFICAR`.
- Las condiciones (`conditions`) generadas por reglas `CONDICIONAL` se conservan siempre en el resultado global aunque otra regla eleve `overall_status` a `POR_VERIFICAR` o `INCOMPATIBLE`.

## 3. Límites hacia fases posteriores

- **Fase 4B** conectará `PrologEngine.evaluate_compatibility` a los endpoints REST del configurador leyendo productos reales y `compatibilidad_cpu_chipset` desde PostgreSQL/Supabase.
- **Fase 4C** construirá la interfaz Angular del configurador explicable consumiendo el contrato REST de 4B.
