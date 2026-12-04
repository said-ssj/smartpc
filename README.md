# SmartPC

El configurador utiliza la [identidad índigo de SmartPC](docs/decisions/0006-smartpc-visual-system.md), con selector lateral, armado compacto y diagnóstico desplegable. Ver el [registro de rediseño y pruebas](docs/logs/rediseno-smartpc-indigo.md).

## Acceso actual y entrega

Catálogo, configurador y asesor funcionan con Supabase SmartPC mediante el pooler de sesión IPv4. Se implementaron cuenta (Supabase Auth) y configuraciones guardadas por propietario. Abre `/cuenta`, registra tu correo, confírmalo e ingresa; desde `/configurador` puedes guardar y actualizar, y en `/mis-configuraciones` abrir, renombrar o eliminar. Al abrir se consultan de nuevo los precios y la compatibilidad.

Desarrollo: inicia backend y `scripts/start-frontend.ps1 -Port 4201`, luego abre `http://localhost:4201`. `/api` se reenvía a FastAPI mediante el proxy de Angular. Los tokens son cookies HttpOnly; no se almacenan en localStorage. El catálogo conserva el login SQL lector y sus tablas privadas.

La [guía de demostración académica](docs/course/entrega-tecnica.md) incluye paradigmas, pasos y límites. Ver [ADR 0005](docs/decisions/0005-auth-and-owned-configurations.md), [registro 6A](docs/logs/fase-06a-cuentas-y-configuraciones.md) y [verificación 6B](docs/logs/fase-06b-verificacion-y-entrega.md). Las pruebas de cuentas con proveedor simulado y RLS real local no sustituyen confirmar un correo e ingresar con una cuenta personal remota; ese ensayo no se declara realizado.

Próximos encargos de Antigravity: [5A — recomendación backend](docs/prompts/antigravity-fase-05a-recomendacion-backend.md), después [5B — asesor Angular](docs/prompts/antigravity-fase-05b-asesor-angular.md). Consultar la [revisión de las entregas 3B–4C](docs/logs/revision-3b-4c-y-preparacion-5.md) y el [plan actualizado](docs/prompts/plan-fases-smartpc.md).

Plataforma web académica (UTP — *Lenguajes de Programación*, Ingeniería de Sistemas e Informática) especializada en exploración técnica de componentes informáticos, visualización de fichas técnicas, configuración personalizada de computadoras, validación de compatibilidad, recomendación por presupuesto, comparación y análisis estadístico.

SmartPC reutilizará progresivamente la estructura de base de datos, catálogo y lógica técnica de **RYA-Tech** (`https://github.com/said-ssj/RYA-Tech`) sobre una base de datos independiente, excluyendo funcionalidades comerciales de e-commerce.

---

## Stack tecnológico

- **Backend**: Python `3.12`, FastAPI, Uvicorn, Pydantic v2, Pydantic Settings, SQLAlchemy 2, Psycopg 3, NumPy, cliente oficial de Supabase, Pytest, HTTPX, Ruff, gestor `uv` (`uv.lock`).
- **Frontend**: Angular `22` (standalone), TypeScript en modo estricto, SCSS, Angular Router, `HttpClient`, Reactive Forms, Vitest.
- **Programación lógica**: SWI-Prolog `10.0.2` con puente desacoplado (`janus_swi` como modo principal + respaldo por subproceso controlado).
- **Base de datos (fases siguientes)**: PostgreSQL, Supabase, Supabase Auth y Supabase Storage en un proyecto independiente.

---

## Arquitectura del monorepo

```text
smartpc/
├── backend/       # API FastAPI por capas (routers, services, repositories, functional, logic, analytics)
├── frontend/      # Aplicación Angular standalone (core, shared, features, layouts, services, models)
├── prolog/        # Módulo SWI-Prolog (main.pl, facts, rules, queries, tests)
├── database/      # Artefactos SQL futuros (source, schema, migrations, functions, views, triggers, policies, seeds, backups)
├── docs/          # Documentación de entorno, arquitectura, API, curso, decisiones (ADR) y plan de migración
├── scripts/       # Scripts PowerShell reproducibles (basados en $PSScriptRoot)
├── AGENTS.md      # Reglas permanentes para agentes de programación
└── README.md
```

Consulta más detalles en:
- `docs/environment.md`
- `docs/architecture/overview.md`
- `docs/migration/ryatech-migration-plan.md`
- `docs/migration/revision-rya-2026-12-03.md`
- `docs/decisions/0001-phase1-architecture-and-tooling.md`
- `docs/decisions/0002-phase2b-reduced-schema-and-migration-contract.md`

---

## Requisitos previos

- Windows con PowerShell.
- Python `3.12` (gestionado preferentemente con `uv`).
- Node.js `24.x`, npm `11.x` y Angular CLI `22.x`.
- SWI-Prolog (`swipl.exe`) para el módulo de programación lógica.
- Git.

Para verificar el entorno local sin realizar cambios:

```powershell
.\scripts\check-environment.ps1
```

---

## Instalación

```powershell
.\scripts\setup.ps1
```

Este script:
1. Crea/sincroniza `backend/.venv` con Python `3.12` usando `uv` (incluyendo `--extra prolog` si detecta SWI-Prolog).
2. Instala las dependencias de `frontend/` con `npm`.

---

## Comandos de ejecución

Iniciar el backend (puerto `8000`):

```powershell
.\scripts\start-backend.ps1
```

Iniciar el frontend (puerto `4200`) en otra terminal PowerShell:

```powershell
.\scripts\start-frontend.ps1
```

---

## Comandos de pruebas

Ejecutar todas las verificaciones de Fase 1 (Ruff, Pytest, SWI-Prolog PLUnit y pruebas unitarias de Angular):

```powershell
.\scripts\test.ps1
```

---

## Puertos locales

| Servicio | URL local |
| :--- | :--- |
| Backend FastAPI | `http://127.0.0.1:8000` |
| Health check API v1 | `http://127.0.0.1:8000/api/v1/health` |
| Documentación Swagger | `http://127.0.0.1:8000/docs` |
| Frontend Angular | `http://localhost:4200` |

---

## Variables de entorno

Plantilla documentada en `backend/.env.example`:

- `APP_NAME`: Nombre del servicio (`SmartPC`).
- `APP_ENV`: Entorno (`development`, `test`, `staging`, `production`).
- `API_HOST` / `API_PORT`: Host y puerto del backend (`127.0.0.1` / `8000`).
- `LOG_LEVEL`: Nivel de logging (`INFO`).
- `DATABASE_URL`: Cadena PostgreSQL (solo backend; vacía en Fase 1).
- `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`: Credenciales de Supabase (solo backend; vacías en Fase 1).
- `CORS_ORIGINS`: Lista JSON de orígenes permitidos (`["http://localhost:4200"]`).
- `SWIPL_PATH`: Ruta opcional al ejecutable `swipl.exe` si no está en `PATH`.

> **Seguridad**: Nunca versionar `backend/.env` ni almacenar secretos o cadenas PostgreSQL en `frontend/`.

---

## Estado actual (Fases 1, 2B, 2C, 2D, 3, 3B, 4A, 4B, 4C, 5A y 5B completadas)

- **Fase 1 (arquitectura base)**:
  - Monorepo inicializado con Git local, `.gitignore`, `.editorconfig` y `AGENTS.md`.
  - Backend FastAPI funcional en Python `3.12.0` (`GET /`, `GET /api/v1/health`, `/docs`, CORS, manejo centralizado de errores, logging, Ruff y Pytest).
  - Integración técnica de SWI-Prolog `10.0.2` y Janus (`janus-swi 1.5.3`) verificada, con interfaz desacoplada y respaldo por subproceso.
  - Módulo `analytics` con NumPy instalado y validado con pruebas unitarias aisladas.
  - Frontend Angular `22` standalone en modo estricto con layout mínimo y página de estado conectada a `GET /api/v1/health`.
- **Fase 2B (preparación de migración reducida y verificación local)**:
  - Revisión de fuentes de RYA-Tech documentada (`docs/migration/revision-rya-2026-12-03.md`) y ADR del esquema reducido `smartpc` (`docs/decisions/0002-phase2b-reduced-schema-and-migration-contract.md`).
  - Migración SQL aditiva del primer lote de 12 tablas en `database/migrations/20261203020000_create_smartpc_catalog_lot1.sql` y referencia en `database/schema/001_smartpc_catalog_schema.sql`.
  - Normalización funcional pura, diccionario técnico, roles canónicos y procedencia en `backend/app/functional/`.
  - Exportador solo lectura (`scripts/export-rya-lot1.ps1`, `REPEATABLE READ READ ONLY`, `dry-run` por defecto) e importador local idempotente (`scripts/import-local-lot1.ps1`, bloqueo automático del ref de RYA) verificados contra PostgreSQL 17.11 local independiente con fixtures sintéticos.

- **Fase 2C (catálogo real verificado localmente)**:
  - Extracción mediante el conector Supabase de Codex en una única instantánea de lectura; paquete real validado en `database/backups/rya-lot1-real-20261203.json` (excluido de Git).
  - 111 productos, 179 imágenes y 938 valores EAV; importación local con rollback comprobado, doble carga idempotente y comparación de todas las columnas.
  - Registro: `docs/logs/fase-02c-extraccion-real.md`. El clúster aislado de verificación está detenido; no es una base activa de la aplicación.

- **Fase 2D (Supabase SmartPC preparado)**:
  - Esquema privado `smartpc` y lote real cargados en `owigqwbyubyjctvikxga`: 12 tablas, 111 productos, 179 imágenes y 938 valores EAV.
  - RLS y rol NOLOGIN lector del catálogo; relectura remota de todas las filas/columnas coincidente con el paquete validado.
  - Guía: `docs/integrations/supabase-smartpc.md`.

- **Fase 3 (catálogo público de lectura FastAPI + Angular)**:
  - Modelos SQLAlchemy mapeados a `schema="smartpc"` (`backend/app/models/catalog.py`) sin `create_all`.
  - API pública de lectura `/api/v1/catalog/{categories,brands,filters,products,products/{identifier}}` con consultas en lote (sin N+1), precios `Decimal` en `PEN`, orden determinista, filtros técnicos tipados y exclusión estricta de notas internas y metadatos privados en todos los DTOs públicos.
  - Catálogo Angular (`/catalogo` y `/catalogo/:identifier`) con búsqueda, filtros dinámicos, paginación, galería con aviso de procedencia y manejo honesto de imágenes no disponibles, fichas incompletas (`SIN_FICHA` / `POR_VERIFICAR`) y estado `503` cuando falta `DATABASE_URL`.
  - Verificado localmente de extremo a extremo contra PostgreSQL 17.11 + RLS + rol heredado de `smartpc_catalog_reader` con el lote real de 111 productos. Registro: `docs/logs/fase-03-catalogo.md`.

- **Fase 3B (conexión runtime del catálogo cerrada)**:
  - Login PostgreSQL restringido `smartpc_fastapi_reader` provisionado en `owigqwbyubyjctvikxga` (heredando exclusivamente `smartpc_catalog_reader`, sin superusuario ni `BYPASSRLS`, con `CONNECTION LIMIT 10`, `statement_timeout = 10s` y `default_transaction_read_only = on`).
  - `DATABASE_URL` con TLS (`sslmode=require`) configurada exclusivamente en `backend/.env` (ignorado por Git).
  - Verificación end-to-end Angular → FastAPI → `smartpc_fastapi_reader` → Supabase `owigqwbyubyjctvikxga` (111 productos, 14 categorías, 38 marcas, paginación, búsqueda, filtro por categoría, detalle por slug/UUID, pruebas negativas de escritura bloqueadas y cero notas internas filtradas). Registro: `docs/logs/fase-03b-conexion-runtime.md`.

- **Fase 4A (motor explicable de compatibilidad en SWI-Prolog)**:
  - Contrato inmutable de normalización y serialización en `backend/app/functional/compatibility_contract.py` (tokens canónicos sin colisión `Micro-ATX`/`ATX`, separación estricta de métricas de potencia y exclusión de notas privadas).
  - Motor declarativo puro y sin estado global en `prolog/rules/compatibility.pl` (19 reglas evaluables/no evaluables, 4 estados con precedencia estricta `INCOMPATIBLE > POR_VERIFICAR > CONDICIONAL > VERIFICADA` y separación entre conclusión lógica y calidad de evidencia).
  - Puente `PrologEngine.evaluate_compatibility(...)` en `backend/app/logic/engine.py` con paridad semántica entre `JanusPrologEngine` y `SubprocessPrologEngine` (JSON vía parámetro/stdin), límites de payload y timeout estructurado.
  - Verificado con pruebas PLUnit (`smoke_test.pl` + `compatibility_test.pl`), Pytest (paridad, aislamiento concurrente, inyección Prolog como dato inerte, timeouts y adaptación sobre los 65 componentes reales + 100 filas de chipset del lote 1). Documentación: `prolog/README.md`, `docs/architecture/compatibility-engine.md` y `docs/logs/fase-04a-motor-compatibilidad.md`.

- **Fase 4B (API de evaluación del configurador)**:
  - Endpoint sin persistencia `POST /api/v1/configurator/evaluate` (`backend/app/api/v1/routers/configurator.py`, `services/configurator_service.py`, `repositories/configurator_repository.py`, `schemas/configurator.py`).
  - Valida UUIDs, duplicados, cardinalidad por rol (1 unidad para CPU/PLACA/GPU/FUENTE/GABINETE, hasta 4 kits para RAM sin multiplicar capacidad dos veces, hasta 8 unidades para ALMACENAMIENTO), rechaza periféricos, productos inactivos, roles incorrectos y campos manipulados (`extra="forbid"`).
  - Calcula precios y presupuesto opcional exactos en `PEN` con `Decimal` en el servidor y delega toda la inferencia a `PrologEngine` con errores diferenciados (`service_not_configured`, `database_unavailable`, `compatibility_engine_unavailable`, `compatibility_engine_timeout`, `compatibility_engine_error`).
  - Verificado con pruebas unitarias, integración PostgreSQL 17 + RLS + SWI-Prolog real y verificación HTTP en vivo contra Supabase `owigqwbyubyjctvikxga`. Documentación: `docs/api/README.md` y `docs/logs/fase-04b-api-configurador.md`.

- **Fase 4C (configurador visual Angular)**:
  - Ruta `/configurador` integrada en la navegación (`frontend/src/app/features/configurator/configurator-page/`, `models/configurator.model.ts`, `services/configurator-api.service.ts`).
  - Presenta los 7 roles consumiendo únicamente productos activos del catálogo real vía FastAPI, permite elegir, sustituir, quitar, ajustar cantidades (RAM kits / almacenamiento) y comparar presupuesto exacto en `PEN` en memoria (sin compras ni guardado en cuenta).
  - Cancela respuestas antiguas al cambiar la selección, distingue claramente `POR_VERIFICAR` de conflictos (`INCOMPATIBLE`) y de fallos técnicos del servidor/motor, y conserva avisos honestos de imágenes no disponibles.
  - Verificado con pruebas unitarias Vitest, `npm run build`, `scripts/test.ps1` y flujo completo en navegador Angular → FastAPI → `smartpc_fastapi_reader` → Supabase `owigqwbyubyjctvikxga` + SWI-Prolog real (`janus`). Registro: `docs/logs/fase-04c-configurador-angular.md`.

- **Fase 5A (recomendación declarativa por presupuesto y análisis descriptivo NumPy en backend)**:
  - ADR 0004 (`docs/decisions/0004-phase5a-budget-recommendation-and-analytics.md`) documentando restricciones duras (presupuesto exacto `Decimal` / céntimos enteros, roles mínimos incluyendo `ALMACENAMIENTO`, RAM mínima conocida por kits, regla iGPU vs GPU obligatoria y cero conflictos) frente a orientación de `reglas_presupuesto_perfil`.
  - Búsqueda declarativa acotada en SWI-Prolog (`prolog/rules/recommendation.pl`) con poda de cota inferior exacta en céntimos enteros, límite explícito de nodos/tiempo y reutilización directa de `compatibility.pl`.
  - Plazo global con adquisición acotada de `RLock` (`timeout=remaining`) en `JanusPrologEngine` (`backend/app/logic/engine.py`) y paridad con `SubprocessPrologEngine`.
  - Endpoints sin persistencia `GET /api/v1/advisor/profiles` y `POST /api/v1/advisor/recommend` (`backend/app/api/v1/routers/advisor.py`, `services/advisor_service.py`, `repositories/advisor_repository.py`, `schemas/advisor.py`) con reevaluación obligatoria vía `ConfiguratorService` y estadísticas descriptivas NumPy (`backend/app/analytics/recommendation_stats.py`) separando catálogo completo por rol y muestra de propuestas devueltas.
  - Registro: `docs/logs/fase-05a-recomendacion-backend.md`.

- **Fase 5B (asesor por presupuesto y comparación visual Angular)**:
  - Ruta `/asesor` integrada en la navegación (`frontend/src/app/features/advisor/advisor-page/`, `models/advisor.model.ts`, `services/advisor-api.service.ts`).
  - Carga perfiles y reglas orientativas exclusivamente desde `GET /api/v1/advisor/profiles`, valida presupuesto exacto en `PEN`, cancela solicitudes obsoletas y marca resultados previos como pendientes impidiendo transferir selecciones vencidas.
  - Presenta hasta 3 `"Propuesta por verificar #N"` con condiciones, aviso de refrigeración no incluida, desviaciones de reparto (mostrando `ALMACENAMIENTO` sin inventar porcentaje), tabla de comparación lado a lado (solo magnitudes equivalentes con unidades, sin puntajes ficticios) y tablas separadas de estadísticas descriptivas NumPy (`catálogo completo por rol` vs `muestra de propuestas`).
  - Transferencia temporal en memoria (`ConfiguratorDraftTransferService`) hacia `/configurador` enviando únicamente IDs, roles y cantidades para provocar una reevaluación independiente con FastAPI (sin `localStorage`, sin guardado en cuenta y sin acceso directo a Supabase).
  - Registro: `docs/logs/fase-05b-asesor-angular.md`.

## Funcionalidades pendientes (fases posteriores)

La implementación de cuentas/guardados y la revisión técnica se registran en fases 6A–6B. Quedan como comprobaciones operativas la confirmación e ingreso con correo propio, y para un eventual despliegue la configuración SMTP/URLs/HTTPS del proveedor. Las imágenes externas y la evidencia técnica incompleta conservan los límites documentados; no se inventaron datos para cerrarlos. No se ha desplegado públicamente la aplicación.
