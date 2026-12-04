# Acceso al panel y permisos de escritura

El encabezado muestra Administración cuando la sesión restaurada, iniciada o renovada recibe `is_admin` del servidor. El servidor obtiene ese valor de los metadatos de aplicación de Supabase Auth. Cada operación del panel sigue comprobando el permiso por separado.

Se aplicó y comprobó en SmartPC la migración `admin_catalog_writer`. El escritor puede actualizar productos y no puede eliminarlos. El lector sigue sin permisos de escritura y el rol del navegador no puede usar el esquema privado. Se provisionó un login dedicado y se verificó su conexión y una actualización revertida. También se verificó el listado de Auth en modo lectura. Las credenciales se guardaron exclusivamente en el archivo local ignorado del backend.

Verificación: suite de backend y Prolog aprobada. Compilación Angular correcta y 22 pruebas Angular aprobadas, incluida la aparición y desaparición del enlace según la sesión. Las configuraciones de Render y Vercel siguen preparadas para la publicación futura.
