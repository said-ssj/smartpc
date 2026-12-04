# Registro Detallado — Fase 1: Inicialización y Arquitectura Base de SmartPC

- **Fecha**: 2026-12-03
- **Proyecto**: SmartPC (UTP — *Lenguajes de Programación*, Ingeniería de Sistemas e Informática)
- **Directorio de trabajo**: `C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc`
- **Estado**: Completada y verificada

---

## 1. Objetivo y alcance aplicado

En esta primera fase se construyó la base tecnológica completa del monorepo **SmartPC**, lista para recibir posteriormente el esquema SQL real, catálogo y lógica migrada desde **RYA-Tech** (`https://github.com/said-ssj/RYA-Tech`).

Se respetaron estrictamente los límites definidos:
- No se crearon funcionalidades comerciales fuera de alcance (carrito, pedidos, pagos, facturación, envíos, entregas ni historial de compras).
- No se inventaron tablas, columnas, funciones SQL, productos ni fichas técnicas de RYA-Tech.
- No se establecieron conexiones remotas ni se modificó el proyecto Supabase original de RYA-Tech.
- No se ejecutaron despliegues ni migraciones remotas.
- No se modificó el `PATH` global de Windows ni se instalaron herramientas del sistema con privilegios administrativos.

---

## 2. Inspección inicial del entorno

Se inspeccionó el directorio objetivo y las herramientas disponibles en el equipo Windows (PowerShell):

- **Directorio objetivo**: `C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc` existía previamente y se encontraba completamente vacío (`0` elementos).
- **Intérpretes de Python detectados**:
  - `Python 3.12.0` en `C:\Users\alvar\AppData\Local\Programs\Python\Python312\python.exe` (`pip 23.2.1`) — **Seleccionado** por coincidir con la versión preferida del proyecto.
  - `Python 3.14.7` en `C:\Python314\python.exe` (`pip 26.2.1`).
  - `Python 3.14.4` gestionado por `uv`.
- **Gestor `uv`**: `uv 0.11.7` (`C:\Users\alvar\.local\bin\uv.exe`).
- **Node.js / npm / Angular CLI**:
  - Node.js `v24.19.0`
  - npm `11.17.0`
  - Angular CLI `22.1.8` (`C:\Users\alvar\AppData\Roaming\npm\ng.ps1`)
- **Git**: `git version 2.51.2.windows.1`.
- **SWI-Prolog**:
  - No figuraba en el `PATH` global.
  - Se detectó instalado en `C:\Program Files\swipl\bin\swipl.exe` — versión `10.0.2` (`x64-win64`), incluyendo `libswipl.dll`, `libswipl.lib` y `janus.dll`.
- **Supabase CLI**: `2.120.0`.
- **Docker**: `29.5.3` (`build d1c06ef`).

Todo el inventario quedó documentado en `docs/environment.md`.

---

## 3. Estructura monorepo y configuración raíz

Se inicializó el repositorio Git local en la rama `main` (`git init -b main`, sin remotos ni `push`) y se crearon los directorios y archivos raíz:

- **`.gitignore`**: excluye `.env` y archivos de entorno con secretos (permitiendo explícitamente `.env.example`), `.venv/`, `node_modules/`, `frontend/dist/`, `frontend/.angular/`, cachés de Python/Pytest/Ruff, archivos temporales, volcados y respaldos privados de base de datos (`database/backups/*` salvo `.gitkeep`, y archivos `.sql/.dump/.csv/.json` en `database/source/`).
- **`.editorconfig`**: estandariza UTF-8, finales de línea (`lf` general, `crlf` para `.ps1`) e indentación (`4` espacios en `.py`, `.pl`, `.ps1`; `2` espacios en el resto).
- **`AGENTS.md`**: reglas permanentes de ingeniería, seguridad, alcance académico y reutilización de RYA-Tech para futuros agentes.
- **`README.md`**: guía completa del proyecto (descripción, stack, arquitectura, requisitos, instalación, ejecución, pruebas, puertos, variables de entorno, estado actual y pendientes).
- **`database/`**: documentación `database/README.md` y marcadores `.gitkeep` en `source/`, `schema/`, `migrations/`, `functions/`, `views/`, `triggers/`, `policies/`, `seeds/` y `backups/`.

---

## 4. Inicialización del backend (`backend/`)

### 4.1. Entorno virtual y dependencias

Se fijó Python `3.12` mediante `backend/.python-version` y se configuró `backend/pyproject.toml` con `uv`:

- Entorno virtual creado en `backend/.venv` usando `CPython 3.12.0`.
- Archivo de bloqueo reproducible generado: `backend/uv.lock`.
- Paquetes principales instalados y fijados:
  - `fastapi==0.165.0`
  - `uvicorn==0.55.0` (con extras `standard`: `httptools`, `watchfiles`, `websockets`, `pyyaml`, `python-dotenv`)
  - `pydantic==2.14.4` y `pydantic-settings==2.16.3`
  - `sqlalchemy==2.1.9`
  - `psycopg==3.3.9` y `psycopg-binary==3.3.9`
  - `numpy==2.5.5`
  - `supabase==2.34.1`
- Extra opcional `[prolog]`:
  - `janus-swi==1.5.3` (compilado e instalado con éxito en `backend/.venv` pasando temporalmente `C:\Program Files\swipl\bin` en el entorno local del proceso de instalación).
- Dependencias de desarrollo (`dev`):
  - `pytest==9.2.0`
  - `httpx==0.28.1`
  - `ruff==0.17.6`

### 4.2. Arquitectura por capas implementada

- **`backend/app/core/config.py`**: clase `Settings` (`pydantic-settings`) que lee variables desde `backend/.env` si existe, convierte cadenas vacías en `None` y permite que el backend arranque sin credenciales de PostgreSQL ni de Supabase.
- **`backend/app/core/logging.py`**: configuración centralizada de logging en consola con formato timestamp/nivel/módulo.
- **`backend/app/core/exceptions.py`**: jerarquía `AppError` y `ServiceNotConfiguredError`, junto con manejadores globales para `AppError`, `RequestValidationError` y excepciones no controladas, devolviendo sobres JSON uniformes sin exponer trazas ni secretos.
- **`backend/app/core/database.py`**: `DeclarativeBase` y fábrica perezosa `get_engine()` / `get_db_session()`. Solo se inicializa bajo demanda cuando `DATABASE_URL` está configurada; no utiliza `create_all` ni define modelos ORM prematuros.
- **`backend/app/integrations/supabase_client.py`**: fábrica perezosa `get_supabase_client()` restringida al backend; no realiza llamadas remotas en Fase 1.
- **`backend/app/schemas/health.py`**: contratos Pydantic `RootResponse`, `SubsystemHealth` y `HealthResponse`.
- **`backend/app/repositories/system_repository.py`**: encapsula las comprobaciones no intrusivas de configuración de base de datos, Supabase y estado del runtime Prolog.
- **`backend/app/services/health_service.py`**: coordina `SystemRepository` para construir la respuesta de `GET /` y `GET /api/v1/health`.
- **`backend/app/api/v1/routers/health.py` y `router.py`**: expone exclusivamente `GET /api/v1/health` bajo `/api/v1`, usando inyección de dependencias moderna (`Annotated[..., Depends(...)]`).
- **`backend/app/main.py`**: fábrica `create_app()`, configuración de CORS para `http://localhost:4200`, registro de manejadores de excepciones, documentación automática Swagger (`/docs`), ReDoc (`/redoc`) y OpenAPI (`/openapi.json`), endpoint `GET /` y montaje del router `/api/v1`.
- **`backend/app/models/__init__.py` y `backend/app/functional/__init__.py`**: paquetes reservados y documentados para fases posteriores.
- **`backend/.env.example`**: plantilla documentada con `APP_NAME`, `APP_ENV`, `API_HOST`, `API_PORT`, `LOG_LEVEL`, `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`, `CORS_ORIGINS` y `SWIPL_PATH`.

---

## 5. Inicialización de SWI-Prolog y puente Python-Prolog

### 5.1. Módulo Prolog (`prolog/`)

- **`prolog/main.pl`**: módulo `smartpc_main` con dos predicados técnicos aislados y sin datos de catálogo ficticios:
  - `smartpc_engine_status(ready).`
  - `smartpc_smoke_add(A, B, Sum)` con validación estricta `integer(A), integer(B)`.
- **`prolog/tests/smoke_test.pl`**: suite PLUnit aislada (`smartpc_smoke`) con 3 pruebas (`engine_status_is_ready`, suma de enteros positivos y fallo esperado ante entradas no enteras).
- **`prolog/README.md`** y carpetas `facts/`, `rules/`, `queries/` listas para fases posteriores.

### 5.2. Puente desacoplado (`backend/app/logic/engine.py`)

- Interfaz abstracta `PrologEngine` con dos implementaciones intercambiables:
  1. **`JanusPrologEngine`** (modo principal): carga `prolog/main.pl` con `janus.consult(...)` y ejecuta consultas parametrizadas (`{"A": left, "B": right}`), evitando cualquier concatenación de texto. En Windows agrega temporalmente el directorio `bin` de SWI-Prolog solo dentro del proceso Python (`os.add_dll_directory` + `os.environ["PATH"]`) para localizar `libswipl.dll` sin alterar el `PATH` del sistema operativo.
  2. **`SubprocessPrologEngine`** (respaldo seguro): invoca `swipl.exe` con `shell=False`, timeout de 5 segundos y validación estricta de tipos enteros para impedir inyección de consultas.
- **`detect_swipl_executable()`**: busca en orden `SWIPL_PATH`, `shutil.which("swipl")` y rutas estándar de instalación de SWI-Prolog en Windows.
- **`probe_prolog_runtime()`**: reporta disponibilidad, modo activo (`janus` / `subprocess` / `unavailable`) y resultado del predicado técnico de verificación.

---

## 6. Inicialización de NumPy (`backend/app/analytics/`)

- **`backend/app/analytics/stats.py`**: implementa primitivas numéricas aisladas y puras sobre arreglos NumPy 1D y 2D sin datos comerciales ni de catálogo:
  - `DescriptiveStats` (dataclass inmutable) y `compute_descriptive_stats()` (conteo, mínimo, máximo, media, mediana y desviación estándar, con validación de dimensión, no vacío y finitud).
  - `normalize_matrix_min_max()` para normalización vectorizada por columnas `[0, 1]` manejando columnas constantes sin división por cero.

---

## 7. Inicialización del frontend Angular (`frontend/`)

- Generado con Angular CLI `22.1.8` usando:
  `ng new smartpc-frontend --directory frontend --routing --style=scss --strict --standalone --ssr=false --skip-git --ai-config=none --defaults`
- Configuraciones aplicadas:
  - **`frontend/tsconfig.json`**: `"strict": true` y `"strictTemplates": true` explícitos.
  - **`frontend/angular.json`**: puerto `4200` por defecto en `serve` y `fileReplacements` en `development` para intercambiar `environment.ts` por `environment.development.ts`.
  - **`frontend/src/environments/`**: `environment.model.ts`, `environment.ts` y `environment.development.ts` con `apiBaseUrl: 'http://127.0.0.1:8000'` (sin ninguna credencial ni secreto).
  - **`frontend/src/app/`** estructurado en las divisiones requeridas:
    - `core/config/api.token.ts`: `InjectionToken` `API_BASE_URL`.
    - `models/health.model.ts`: interfaces tipadas `BackendHealthResponse` y `SubsystemHealth`.
    - `services/backend-health.service.ts`: servicio HTTP con `HttpClient` que consulta `GET /api/v1/health`.
    - `shared/components/status-badge/status-badge.component.ts`: insignia standalone reutilizable de estado.
    - `layouts/main-layout/`: layout general mínimo (cabecera SmartPC, `<router-outlet />` y pie académico).
    - `features/home/`: página inicial provisional que muestra únicamente el nombre **SmartPC**, descripción breve del proyecto, estado en vivo de conexión con el backend (con botón de reintento) e indicador de que el catálogo y el configurador están pendientes de migración desde RYA-Tech.
  - Se eliminaron los archivos vacíos/plantilla sin uso (`app.html`, `app.scss`) dejados por el generador inicial.

---

## 8. Documentación y scripts de PowerShell

### 8.1. Documentación creada en `docs/`

- `docs/environment.md`: registro de versiones y notas de compatibilidad de SWI-Prolog/Janus en Windows.
- `docs/architecture/overview.md`: descripción por capas del monorepo y fronteras de seguridad.
- `docs/api/README.md`: contrato inicial de endpoints y convenciones para `/api/v1`.
- `docs/course/README.md`: espacio reservado para el material académico del curso en Markdown y mapeo de paradigmas.
- `docs/migration/ryatech-migration-plan.md`: plan detallado de 15 pasos para migrar RYA-Tech sin inventar nombres de tablas ni funciones, incluyendo tabla de equivalencias Java/Spring Boot → Python/FastAPI.
- `docs/decisions/0001-phase1-architecture-and-tooling.md`: ADR formal de decisiones técnicas de Fase 1.

### 8.2. Scripts PowerShell en `scripts/`

Todos resuelven sus rutas a partir de `$PSScriptRoot` (ejecutables desde cualquier directorio), no requieren activación manual de `.venv` y no contienen comandos destructivos:

- `scripts/check-environment.ps1`: inspecciona Python, `.venv`, `uv`, Node, npm, Angular CLI, Git, Supabase CLI, Docker, SWI-Prolog y el estado del puente backend.
- `scripts/setup.ps1`: sincroniza dependencias Python (`uv sync --python 3.12 --extra prolog` si detecta SWI-Prolog, o respaldo `venv + pip`) e instala paquetes del frontend (`npm ci` / `npm install`).
- `scripts/start-backend.ps1`: levanta Uvicorn en `http://127.0.0.1:8000` usando directamente `backend\.venv\Scripts\python.exe`.
- `scripts/start-frontend.ps1`: levanta Angular en `http://localhost:4200`.
- `scripts/test.ps1`: ejecuta en secuencia Ruff (`check` + `format --check`), Pytest, pruebas PLUnit de SWI-Prolog y pruebas unitarias de Angular (Vitest).

---

## 9. Incidentes encontrados y cómo se resolvieron

1. **Reglas de lint de Ruff (`B008` e `I001`)**:
   - *Causa*: `Depends(...)` usado como valor por defecto en firmas de endpoints y orden de imports en `tests/`.
   - *Solución*: se migró a `Annotated[T, Depends(...)]` en `health.py` y `main.py`, y se agregó `[tool.ruff.lint.isort] known-first-party = ["app"]` en `backend/pyproject.toml`. Ruff quedó con `0` errores.
2. **Importación circular de tipos en Angular (`TS2303` / `TS2459`)**:
   - *Causa*: `environment.development.ts` importaba `EnvironmentConfig` desde `./environment`, pero `fileReplacements` sustituye `./environment` por `./environment.development.ts` durante `ng test`.
   - *Solución*: se extrajo `EnvironmentConfig` a `frontend/src/environments/environment.model.ts`, resolviendo tanto `ng build` (dev y prod) como `ng test`.
3. **SWI-Prolog instalado fuera del `PATH` global**:
   - *Causa*: `swipl.exe` reside en `C:\Program Files\swipl\bin` y no en el `PATH` del sistema.
   - *Solución*: autodetección y registro de directorio DLL solo en el proceso Python actual dentro de `backend/app/logic/engine.py` y en `scripts/setup.ps1`, sin alterar configuraciones globales de Windows.

---

## 10. Resumen de verificaciones ejecutadas

Todas las verificaciones finalizaron exitosamente con código de salida `0`:

1. **`scripts/check-environment.ps1` (desde `C:\Users\alvar`)**: detectó Python `3.12.0` en `.venv`, `uv 0.11.7`, Node `v24.19.0`, Angular CLI `22.1.8`, SWI-Prolog `10.0.2` y `backend probe: mode=janus available=True janus=True smoke=True`.
2. **`scripts/test.ps1` (desde `C:\Users\alvar`)**:
   - Ruff lint & format: `All checks passed!`, `30 files already formatted`.
   - Pytest: **12/12 pruebas aprobadas** (`test_api_health.py`, `test_analytics.py`, `test_config.py`, `test_prolog_engine.py`).
   - SWI-Prolog PLUnit: **3/3 pruebas aprobadas** (`smoke_test.pl`).
   - Angular Vitest: **2/2 pruebas aprobadas** (`app.spec.ts`).
3. **Compilación Angular**: `npm run build` (producción) y `npx ng build --configuration development` exitosos.
4. **Verificación en vivo de servidores (Uvicorn `8000` + Angular `4200`)**:
   - `GET http://127.0.0.1:8000/` → `200 OK`.
   - `GET http://127.0.0.1:8000/api/v1/health` con cabecera `Origin: http://localhost:4200` → `200 OK` y cabecera `Access-Control-Allow-Origin: http://localhost:4200`, reportando `prolog: available (janus)` y `analytics: ready`.
   - `GET http://127.0.0.1:8000/docs` → `200 OK` (Swagger UI operativo).
   - `GET http://localhost:4200/` → `200 OK` (`<title>SmartPC</title>`).
   - Ambos procesos fueron detenidos limpiamente tras la comprobación.
5. **Auditoría de seguridad y Git**: solo existe `backend/.env.example`, no hay archivos `.env` ni secretos, no se crearon remotos Git y `.gitignore` excluye correctamente entornos virtuales, `node_modules`, compilados y cachés.
