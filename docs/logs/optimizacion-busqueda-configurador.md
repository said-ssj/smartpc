# Búsqueda de componentes compatibles

La búsqueda de CPU para una placa agotaba el plazo del servidor y devolvía HTTP 504 tras unos 11 segundos desde la web. El selector evaluaba y formateaba un diagnóstico completo por candidato. En el entorno de Render eso iniciaba un subproceso SWI-Prolog por pieza.

El selector ahora prepara cada pieza y cantidad una vez por solicitud y envía hasta 32 configuraciones por llamada al motor. Prolog reutiliza las reglas del diagnóstico y devuelve solo el estado de las reglas que involucran a cada pieza candidata. Se mantienen el orden, la exclusión de incompatibilidades antes de paginar y el estado de revisión de las fichas. Los diagnósticos completos siguen disponibles en el endpoint de evaluación.

Se ejecutó la suite del proyecto y se añadió una prueba del transporte por subproceso. La prueba comprueba selección compatible, conflicto relevante y conflicto ajeno al candidato dentro de una sola llamada al motor.
