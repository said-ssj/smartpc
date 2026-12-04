# Corrección del panel izquierdo y sección del diagnóstico

Fecha: 2026-12-04 (America/Lima).

El usuario aclaró que quería ampliar el panel izquierdo del login y solicitó eliminar el desplegable «Datos faltantes y alcance de la evaluación».

- `frontend/src/app/features/account/account.component.scss`: invertido el reparto de escritorio a 60 % para el panel izquierdo y 40 % para el formulario. Se conservan la adaptación a la altura de pantalla y el apilado móvil existentes.
- `frontend/src/app/features/configurator/configurator-page/configurator-page.component.html`: retirado el bloque visual completo indicado. La evaluación, sus datos de API y los estados de cada regla no cambian.
- Verificación: build de producción correcto (492.90 kB iniciales) y 21/21 pruebas Angular aprobadas. Se mantienen los avisos conocidos de tamaño de estilos, bajo el umbral de error y sin modificar presupuestos. Comprobación de código confirma el reparto 1.2fr/0.8fr y ausencia del bloque solicitado.

Intervención limitada a HTML/SCSS; sin cambios de backend, datos, dependencias ni despliegues.
