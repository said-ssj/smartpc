# Material Académico — Curso de Lenguajes de Programación (UTP)

La guía actual de entrega está en [Demostración y trazabilidad](entrega-tecnica.md), con los paradigmas ya implementados, pasos reproducibles y límites de verificación. El texto siguiente conserva la planificación original de Fase 1.

Este directorio está reservado para incorporar posteriormente el material académico del curso **Lenguajes de Programación** (Ingeniería de Sistemas e Informática — Universidad Tecnológica del Perú) en formato **Markdown**.

## Vínculo entre los temas del curso y la arquitectura de SmartPC

Cada paradigma exigido por el curso se aplicará posteriormente sobre problemas reales del dominio de SmartPC (nunca mediante código artificial):

1. **Programación funcional (`backend/app/functional/`)**
   - Transformaciones puras e inmutables del catálogo, filtrado declarativo de componentes, composición de criterios de búsqueda, funciones de orden superior (`map`, `filter`, `reduce`), funciones genéricas y expresiones lambda.
2. **Programación lógica (`prolog/` y `backend/app/logic/`)**
   - Hechos generados a partir de PostgreSQL, reglas declarativas de compatibilidad eléctrica/física/arquitectónica y recomendación por presupuesto aprovechando unificación, recursividad, listas, backtracking y control de ejecución en SWI-Prolog (vía Janus o subproceso desacoplado).
3. **Programación multiparadigma con Python (`backend/app/`)**
   - Diseño modular por capas, tipos de datos y colecciones (`list`, `tuple`, `dict`), programación orientada a objetos, herencia e interfaces abstractas (`PrologEngine`, jerarquía de excepciones y futuros servicios de dominio).
4. **Ciencia de datos (`backend/app/analytics/`)**
   - Uso de **NumPy** con arreglos multidimensionales, operaciones vectorizadas, estadísticas descriptivas y comparaciones cuantitativas de configuraciones y presupuestos.
