# SmartPC en Render y Vercel

El backend se prepara con el Blueprint de la raíz. Angular se prepara con el proyecto en `frontend`. Supabase sigue siendo la base independiente de SmartPC.

1. Publica el código revisado en un repositorio Git y conecta la raíz a Render usando `render.yaml`. El contenedor incluye SWI-Prolog y expone la API en el puerto que asigna Render. Verifica `/api/v1/health` y que Prolog figure como disponible.
2. Configura `DATABASE_URL` con el lector del catálogo. Para las escrituras usa `ADMIN_DATABASE_URL` con otro login que solo herede `smartpc_catalog_writer`. Aplica primero la migración de permisos del escritor en SmartPC, después de revisar el destino. Usa DSN con TLS para ambas conexiones. Configura `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` y, para el listado de usuarios, `SUPABASE_SECRET_KEY` en el backend.
3. En Vercel usa `frontend` como Root Directory, Node.js 24 y el comando definido en `vercel.json`. Define `SMARTPC_RENDER_ORIGIN` con el origen HTTPS de Render. El build genera la ruta a `/api/v1` antes del fallback de Angular, de modo que el navegador conserva las cookies de sesión en el dominio de Vercel.
4. En Render define `CORS_ORIGINS` como arreglo JSON con el origen público exacto de Vercel y `AUTH_EMAIL_REDIRECT_URL` con ese mismo origen más `/cuenta`. En Supabase Auth configura el origen público como **Site URL** y añade la URL completa de `/cuenta` a **Redirect URLs**. Los enlaces enviados previamente conservan su URL original.
5. Desde la publicación comprueba que funcionan catálogo, configurador y asesor. Confirma un registro nuevo desde el correo y comprueba el inicio de sesión. Prueba `/admin` con una cuenta estándar y una administradora. La cuenta estándar debe recibir 403.

Referencias oficiales

- [Blueprint de Render](https://render.com/docs/blueprint-spec)
- [Vercel Build Output API](https://vercel.com/docs/build-output-api)
- [Redirecciones de Supabase Auth](https://supabase.com/docs/guides/auth/redirect-urls)
