# ADR 0001: Arquitectura base y selección de herramientas (Fase 1)

- **Estado**: Aceptado
- **Fecha**: 2026-12-03

## Contexto

SmartPC inicia como una adaptación modular de RYA-Tech orientada a un proyecto universitario de *Lenguajes de Programación* (UTP) que integra FastAPI, Angular, SWI-Prolog, NumPy y PostgreSQL/Supabase, excluyendo funcionalidades comerciales de e-commerce.

## Decisiones tomadas

1. **Python 3.12.0 + `uv` (`backend/uv.lock`)**
   - Se seleccionó Python 3.12.0 (disponible localmente junto a Python 3.14) por ser la versión preferida del stack y ofrecer amplia compatibilidad de paquetes nativos (`psycopg`, `numpy`, `janus-swi`).
   - Se utiliza `uv` para gestionar el entorno virtual aislado `backend/.venv` y generar un `uv.lock` reproducible.
2. **Puente Prolog desacoplado (`JanusPrologEngine` + `SubprocessPrologEngine`)**
   - `janus-swi 1.5.3` se compiló y verificó con éxito junto a SWI-Prolog `10.0.2` y Python `3.12.0`, por lo que actúa como modo principal en desarrollo local.
   - Se declara como extra opcional (`prolog`) en `backend/pyproject.toml` y se conserva `SubprocessPrologEngine` como respaldo seguro ante entornos sin compilador C o despliegue futuro en Render.
   - Dado que `swipl.exe` no está en el `PATH` global de Windows, `engine.py` resuelve su ruta y registra el directorio DLL solo dentro del proceso de Python sin modificar configuraciones del sistema operativo.
3. **Inicialización perezosa de PostgreSQL y Supabase**
   - El backend arranca y responde `GET /api/v1/health` sin exigir `DATABASE_URL` ni credenciales de Supabase.
   - No se crean modelos ORM ni se utiliza `Base.metadata.create_all()` hasta inspeccionar la estructura SQL real de RYA-Tech.
4. **Angular standalone en modo estricto (`frontend/`)**
   - Generado con Angular CLI `22.1.8` (compatible con Node `v24.19.0`) con TypeScript estricto, SCSS, Router y `HttpClient`, manteniendo en Fase 1 únicamente el layout mínimo y la página de estado conectada al backend.
5. **Exclusión explícita de alcance comercial**
   - No se incluyen módulos de carrito, pagos, pedidos, envíos ni facturación.

## Consecuencias

- La base tecnológica es verificable de extremo a extremo desde el día 1 sin acoplarse a la base de datos original de RYA-Tech.
- Las fases posteriores podrán incorporar el esquema SQL real, las reglas Prolog y los análisis NumPy sin refactorizaciones estructurales.
