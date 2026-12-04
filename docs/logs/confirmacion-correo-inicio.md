# Confirmación de correo e inicio de sesión

El 4 de diciembre de 2026 se corrigió el flujo de autenticación de SmartPC. Después de ingresar con correo y contraseña, Angular abre la página de inicio. Al registrarse, el backend usa PKCE con un verificador temporal en una cookie HttpOnly y solicita a Supabase que redirija a la ruta pública `/cuenta`. Angular elimina de la URL el código de confirmación y la API lo intercambia por una sesión. Al completar el intercambio, Angular abre Inicio. Si el correo se abre en otro navegador, se puede ingresar con la contraseña una vez confirmado.

El frontend reconoce los fragmentos de los enlaces anteriores y orienta al usuario a iniciar sesión. Supabase mantiene la dirección pública de SmartPC y `/cuenta` dentro de sus redirecciones permitidas. El SMTP integrado restringe el envío a direcciones autorizadas del equipo. El envío a destinatarios generales requiere un SMTP propio.
