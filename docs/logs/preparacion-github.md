# Preparación del repositorio GitHub

El 4 de diciembre de 2026 se preparó el primer commit de SmartPC para un repositorio privado en GitHub. La rama inicial es `main` y el repositorio incluye el frontend Angular, la API Python, el motor SWI-Prolog, las migraciones de PostgreSQL y la documentación técnica y académica.

Se amplió la regla de `.gitignore` de Supabase para excluir la caché de su CLI cuando se ejecuta desde la raíz o desde una carpeta como `backend/`. Los archivos de entorno locales, los respaldos y los directorios de dependencias y compilación se mantienen fuera del repositorio. La plantilla `backend/.env.example` documenta la configuración del proyecto.

El alcance de esta intervención es el control de versiones del código y su publicación en GitHub.
