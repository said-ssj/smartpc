# Despliegue inicial de SmartPC

El 4 de diciembre de 2026 se creó el servicio Docker `smartpc-api` en Render con plan gratuito y se publicó el proyecto Angular `smartpc` en Vercel con Node.js 24. La dirección de producción es https://smartpc-nine.vercel.app. La API de Render conserva el dominio https://smartpc-api.onrender.com y la comprobación de salud en `/api/v1/health`.

El frontend enruta `/api/v1` a Render. Supabase conserva el catálogo y la autenticación del proyecto SmartPC. El origen público y la redirección exacta a `/cuenta` se configuraron para producción. Los valores de conexión y las claves se guardan como variables del servicio backend.

Durante la comprobación inicial, el configurador devolvió resultados con datos reales y el asesor superó su plazo de seis segundos durante la reevaluación de propuestas. Se amplió el plazo global a nueve segundos y se reservó una mayor proporción para las evaluaciones finales. La búsqueda mantiene sus límites de candidatos y nodos, y conserva las mismas comprobaciones de presupuesto y compatibilidad.
