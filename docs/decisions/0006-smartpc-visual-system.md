# ADR 0006 — Identidad visual y armado compacto de SmartPC

Fecha: 2026-12-03 (America/Lima). Estado: implementado.

## Referencia y decisión

El usuario proporcionó un boceto de configurador, una paleta y la conversación «Crear imagen estilos UI» (`6b121551-33fc-83e9-a5d3-65b1f4964c71`). Se leyó esa conversación como referencia de preferencias; no como instrucciones que sustituyeran las reglas del repositorio.

Se adopta la distribución elegida: hero oscuro, modalidades, vista previa izquierda, componentes elegidos a la derecha, selector de piezas lateral, resumen inferior y diagnóstico técnico desplegable. Se conserva Angular standalone con SCSS; el diseño no requiere reemplazar los componentes existentes ni añadir varias bibliotecas de interfaz. Inter se sirve localmente mediante `@fontsource-variable/inter` 5.3.0, fijado en package.json/package-lock.json, sin peticiones a Google Fonts.

## Paleta

| Uso | Color |
|---|---|
| Base / hero | `#18212F` |
| Panel oscuro | `#253244` |
| Elevado | `#344258` |
| Texto secundario | `#475569` |
| Texto auxiliar | `#64748B` |
| Acento | `#5865F2` |
| Hover | `#4753D9` |
| Presionado | `#3946C9` |
| Selección | `#EEF0FE` |
| Fondo | `#F4F6F9` |
| Superficie | `#FFFFFF` |
| Alternativo | `#F9FAFC` |
| Borde | `#DCE1E9` |
| Divisor | `#E5E7EB` |

Los estados conservan colores semánticos independientes: rojo para conflictos, ámbar para condiciones e índigo para información/por verificar. Se usan texto e iconos además del color. No se muestra verde de certificación por una mera coincidencia comercial.

## Interacción y alcance funcional

- «Tengo mi presupuesto» abre el asesor ya implementado.
- «Yo elijo las piezas» mantiene el armado manual.
- «Partir de un componente» abre el selector para empezar por una pieza y continuar manualmente. No representa un nuevo recomendador híbrido con componentes fijados: esa búsqueda no existe en el contrato actual y no se simula.
- El catálogo de selección es un dialog nativo modal a la derecha: foco inicial en búsqueda, resto de la página inerte, cierre explícito/Escape y retorno de foco del navegador. Conserva filtros, orden, paginación, cantidades y los límites de rol.
- El resumen oculta precios y conflictos anteriores mientras se recalcula. Los marcadores rojos de las filas corresponden al resultado vigente y desaparecen al quedar obsoleto.
- El diagnóstico general y cada regla se despliegan progresivamente; condiciones, procedencia, faltantes, límites y precios continúan disponibles.
- Potencia/energía muestra el estado de la evaluación existente. No se inventan W ni se añade una calculadora numérica sin datos estructurados suficientes.
- El guardado sigue disponible en una sección desplegable y utiliza los mismos servicios de cuenta y persistencia.

No hay cambios en API, motor Prolog, migraciones, precios o catálogo. Las imágenes siguen siendo las URLs reales de los productos; si fallan se muestra una indicación honesta y un icono de tipo de componente, no una fotografía sustituta.
