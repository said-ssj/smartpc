# Panel administrativo y preparación de publicación

La ruta `/admin` muestra dashboard, productos, perfiles y usuarios. Cada operación administrativa valida la sesión contra Auth y lee `smartpc_role` de los metadatos de aplicación. Las escrituras verifican el origen y usan una conexión de permisos acotados. Las cuentas normales no pueden enviar ni asignarse su rol.

El formulario técnico usa el diccionario del configurador. El administrador puede registrar una verificación de ficha con fuente HTTPS. Este registro editorial no cambia el veredicto de compatibilidad. Los productos se desactivan sin eliminar sus referencias. Hoy los armados guardados que incluyen una pieza inactiva dejan de reevaluarse y requieren rearmar la selección.

El rol administrativo de la cuenta confirmada indicada por el usuario se actualizó y verificó en SmartPC. Las credenciales personales no forman parte del repositorio ni de la migración. El listado de usuarios se limita a correo, rol, confirmación y fecha. Es de solo lectura y requiere la clave de servidor.

Se añadió el Blueprint, el contenedor, el build de Vercel y la variable de redirección de registro. La migración del escritor se prueba en PostgreSQL aislado y queda preparada para revisión antes de su aplicación remota. El proyecto local todavía no tiene remoto Git configurado. Docker Desktop no tenía el servicio activo para construir la imagen en esta sesión.

La suite incluye autorización, rechazo de metadatos de usuario manipulables, origen de escrituras y persistencia bajo permisos del escritor. El build de Vercel se verificó localmente con un destino de muestra.
