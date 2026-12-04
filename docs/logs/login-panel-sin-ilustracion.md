# Panel del login sin ilustración

Fecha: 2026-12-04 (America/Lima).

Por solicitud del usuario se eliminó el monitor decorativo del panel izquierdo del login y sus estilos exclusivos. Se actualizó el título a «Tu PC, a tu medida.» y se reescribieron la introducción y los tres beneficios con lenguaje directo, eliminando «builds»: retomar configuraciones, comparar componentes/precios y recibir propuestas según el uso.

Archivos: `frontend/src/app/features/account/account.component.html` y `.scss`. Se conserva el reparto 60/40 y la adaptación a la altura de pantalla. El símbolo de la marca SmartPC en el formulario permanece; el comentario señalaba la ilustración del panel izquierdo.

Verificación: formateo Prettier y build de producción correctos; comprobación de ausencia de `computer-art` en HTML/SCSS. El paquete diferido de cuenta baja a 14.61 kB y los estilos a 5.17 kB. Se mantienen los avisos conocidos de presupuesto SCSS, sin errores ni ajustes de límites. No se añadieron pruebas para este cambio de texto/ilustración ni se modificó autenticación.
