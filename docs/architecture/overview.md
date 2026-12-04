# Arquitectura Base — SmartPC (Fase 1)

SmartPC adopta una arquitectura **monorepo modular por capas**, preparada para integrar progresivamente el catálogo y la lógica migrada desde RYA-Tech junto con los módulos académicos de programación funcional, programación lógica y ciencia de datos.

## Capas principales

### 1. Backend (`backend/`)
- **Framework**: FastAPI sobre Python 3.12, servido con Uvicorn en el puerto `8000`.
- **Separación de responsabilidades**:
  - `app/api/v1/routers/`: Definición de endpoints HTTP y validación de contratos.
  - `app/schemas/`: Contratos Pydantic de entrada y salida.
  - `app/services/`: Casos de uso y coordinación de lógica de negocio.
  - `app/repositories/`: Acceso a datos e inspección de infraestructura.
  - `app/models/`: Reservado para modelos ORM SQLAlchemy tras analizar el SQL real de RYA-Tech (sin `create_all`).
  - `app/functional/`: Reservado para transformaciones funcionales puras e inmutables.
  - `app/logic/`: Interfaz desacoplada `PrologEngine` con soporte para `janus_swi` y respaldo por subproceso controlado.
  - `app/analytics/`: Primitivas de análisis numérico y estadístico con NumPy.
  - `app/integrations/`: Clientes externos perezosos (Supabase).
  - `app/core/`: Configuración (`pydantic-settings`), logging, excepciones centralizadas y fábrica perezosa de SQLAlchemy.

### 2. Frontend (`frontend/`)
- **Framework**: Angular standalone con TypeScript estricto, SCSS, Angular Router y `HttpClient`, servido en el puerto `4200`.
- **Organización interna (`frontend/src/app/`)**:
  - `core/`: Configuración de entorno e infraestructura transversal.
  - `shared/`: Componentes, directivas y utilidades reutilizables.
  - `layouts/`: Contenedor y estructura visual general (`MainLayoutComponent`).
  - `features/`: Módulos funcionales por dominio (en Fase 1 solo la página de inicio provisional `home`).
  - `services/`: Servicios HTTP desacoplados (`BackendHealthService`).
  - `models/`: Interfaces TypeScript tipadas de contratos con la API.

### 3. Programación Lógica (`prolog/`)
- Punto de entrada único `prolog/main.pl`, con separación de `facts/`, `rules/`, `queries/` y `tests/`.
- En Fase 1 contiene únicamente predicados técnicos de verificación y pruebas PLUnit aisladas.

### 4. Base de Datos (`database/`)
- Estructura preparada para recibir artefactos SQL revisados tras la inspección de RYA-Tech.

## Frontera de seguridad

- Las credenciales `DATABASE_URL` y `SUPABASE_SECRET_KEY` pertenecen exclusivamente al backend (`backend/.env`, excluido de Git).
- El frontend solo conoce la URL base configurable del backend (`apiBaseUrl`) y nunca almacena secretos ni cadenas PostgreSQL.
- Ninguna consulta Prolog concatena entradas sin validar de usuarios.
