# ADR 0008 — Catálogo aleatorio estable y potencia publicada

Fecha: 2026-12-04 (America/Lima).

## Orden del catálogo

El catálogo se inicia en orden aleatorio para evitar favorecer nombres que comiencen por A. La interfaz genera una semilla por instancia de catálogo y la conserva al paginar, cambiar el tamaño o filtrar. El backend ordena mediante `md5(id || semilla)` con parámetros enlazados de SQLAlchemy y desempate por ID, antes de aplicar OFFSET/LIMIT. No se utiliza `ORDER BY random()` independiente en cada página: produciría duplicados y omisiones entre solicitudes. Se conservan los órdenes explícitos de nombre, precio y fecha. La API valida la semilla entre 0 y 2147483647.

Los nuevos controles de resultados admiten 12, 24 y 48 productos; al cambiar reinician en página 1. El rango de precios abarca S/0–S/10,000 mediante controles nativos accesibles de mínimo y máximo. Se cancelan las solicitudes de página obsoletas.

## Potencia en el configurador

La respuesta de evaluación incluye `power_summary`, calculado a partir de los componentes normalizados que el servidor ya cargó. Se suman, con Decimal y multiplicación por cantidad, CPU `max_w`, GPU `board_w`, placa `estimated_w`, RAM/almacenamiento `power_w`. Son las magnitudes publicadas que utiliza el contrato existente; no se sustituyen por TDP, potencia base ni capacidad de la fuente.

La potencia continua de la fuente se informa separadamente. Si faltan componentes consumidores obligatorios o sus valores, el total queda nulo y se presenta la suma conocida como parcial con el número de datos pendientes. Una CPU con iGPU permite omitir GPU dedicada. La interfaz denomina el dato «Carga de referencia» o «Potencia registrada (parcial)»: representa potencias publicadas, no consumo eléctrico real medido ni energía en kWh.

Este resumen sirve para presentar datos; las decisiones de compatibilidad y suficiencia continúan en Prolog. No se modifica el catálogo ni el esquema de PostgreSQL.
