# SmartPC — Informe del proyecto

**Universidad Tecnológica del Perú · Ingeniería de Sistemas e Informática**  
**Curso:** Lenguajes de Programación

## Índice

1. [Resumen](#1-resumen)
2. [Problema y objetivos](#2-problema-y-objetivos)
3. [Alcance y requisitos](#3-alcance-y-requisitos)
4. [Arquitectura y tecnologías](#4-arquitectura-y-tecnologías)
5. [Base de datos y procedencia del catálogo](#5-base-de-datos-y-procedencia-del-catálogo)
6. [Módulos y recorridos](#6-módulos-y-recorridos)
7. [Paradigmas de programación](#7-paradigmas-de-programación)
8. [API y seguridad](#8-api-y-seguridad)
9. [Pruebas y demostración](#9-pruebas-y-demostración)
10. [Ejecución y arquitectura de publicación](#10-ejecución-y-arquitectura-de-publicación)
11. [Conclusiones](#11-conclusiones)
12. [Referencias y anexos](#12-referencias-y-anexos)

## 1. Resumen

SmartPC es una aplicación web académica para explorar componentes informáticos, armar configuraciones de PC y comparar alternativas según un presupuesto en soles. Reúne un catálogo con fichas técnicas, un configurador que filtra incompatibilidades confirmadas antes de la selección y un asesor que busca propuestas según el uso previsto. Una cuenta permite guardar y reabrir configuraciones. El panel administrativo permite mantener productos, fichas y perfiles de uso.

Angular organiza la interacción con el usuario. FastAPI y Python validan las solicitudes, coordinan la lógica y consultan PostgreSQL en Supabase. SWI-Prolog evalúa reglas de compatibilidad y busca combinaciones bajo restricciones, mientras NumPy resume los precios del catálogo y de las propuestas. El recorrido de demostración conecta una edición de ficha en Administración con la selección y evaluación de piezas en el configurador.

## 2. Problema y objetivos

Armar una computadora exige relacionar fichas que usan distintas unidades y nombres comerciales. Elegir un procesador y una placa por separado puede producir un conflicto de socket. La memoria debe corresponder al tipo y a las ranuras admitidas por la placa. El tamaño de la GPU y el formato de la placa también influyen en la elección del gabinete. A estas condiciones se suma un presupuesto que el usuario quiere respetar al comparar alternativas.

**Objetivo general.** Facilitar la selección y comparación de componentes de PC con un catálogo consultable, evaluación explicable y propuestas bajo un presupuesto máximo.

**Objetivos específicos**

1. Organizar componentes y especificaciones técnicas con una estructura que admita distintos atributos por categoría.
2. Evaluar relaciones entre componentes mediante reglas declarativas y comunicar el resultado con una explicación.
3. Ofrecer alternativas dentro de un presupuesto en PEN según los requisitos de un perfil de uso.
4. Permitir que cada usuario guarde y reabra sus selecciones con la información vigente del catálogo.
5. Centralizar el mantenimiento del inventario de referencia y de los perfiles del asesor bajo un rol administrativo.

## 3. Alcance y requisitos

El alcance es la exploración técnica y la asesoría para el armado. Los precios son referenciales en PEN. La aplicación trabaja con siete roles de armado: procesador, placa madre, RAM, almacenamiento, GPU, fuente y gabinete. El catálogo también muestra periféricos como elementos de consulta.

| Rol | Funciones disponibles |
|---|---|
| Visitante | Consultar fichas y precios, filtrar el catálogo, armar una configuración y solicitar propuestas. |
| Usuario registrado | Guardar, renombrar, actualizar, eliminar y reabrir sus propias configuraciones. |
| Administrador | Consultar indicadores, crear y editar productos y perfiles, administrar estados activos y consultar la lista de usuarios. |

| Requisito | Criterio de aceptación |
|---|---|
| Búsqueda de productos | El listado responde a filtros y conserva un orden estable durante la paginación. |
| Selección preventiva | Una combinación que contradice una regla aplicable se excluye de las opciones del selector. |
| Diagnóstico | La evaluación explica el resultado por regla y distingue conflictos, condiciones y estados de revisión técnica. |
| Asesor | Cada propuesta devuelta cumple el máximo de gasto y los requisitos comprobados del perfil. |
| Privacidad | Una cuenta accede a sus propias configuraciones. La API rechaza el acceso administrativo de una cuenta estándar. |
| Mantenimiento | Los cambios de producto, atributos y perfil se validan en el servidor antes de persistirse. |

## 4. Arquitectura y tecnologías

### 4.1 Vista general

```mermaid
flowchart LR
    U[Visitante, usuario o administrador] --> A[Angular]
    A -->|HTTP y JSON| F[FastAPI y Uvicorn]
    F -->|SQLAlchemy y Psycopg| P[(PostgreSQL en Supabase)]
    F -->|HTTPX| S[Supabase Auth y Data API]
    F -->|Janus o subproceso| L[SWI-Prolog]
    F --> N[NumPy]
```

El repositorio reúne cinco áreas principales. [Frontend](../frontend/) contiene la aplicación Angular. [Backend](../backend/) contiene API, servicios, acceso a datos, normalización y analítica. [Prolog](../prolog/) concentra las reglas y sus pruebas. [Database](../database/) reúne las migraciones SQL. [Scripts](../scripts/) contiene comandos de instalación, arranque y pruebas.

En Angular las **features** representan páginas por dominio, los **layouts** organizan la navegación, los **servicios** encapsulan solicitudes HTTP, los **modelos** tipan los contratos y los componentes **shared** concentran elementos visuales reutilizables. En FastAPI los **routers** exponen operaciones, los **servicios** coordinan casos de uso y los **repositorios** concentran el acceso a datos. Los módulos funcionales normalizan atributos y los adaptadores de lógica controlan la frontera con Prolog.

### 4.2 Inventario tecnológico

| Área | Tecnología | Aplicación concreta |
|---|---|---|
| Interfaz | Angular 22, componentes standalone y Angular Router | Páginas del catálogo, configurador, asesor, cuenta y Administración. Carga diferida de cuenta y panel. |
| Tipado y reactividad | TypeScript, Angular Signals y RxJS | Contratos del cliente, estado visual reactivo, manejo de respuestas y cancelación de consultas obsoletas. |
| Formularios y HTTP | Angular Forms, Reactive Forms, FormsModule y HttpClient | Filtros, credenciales, selección, presupuesto y formularios administrativos. El interceptor agrega el encabezado de solicitud y coordina la renovación de sesión. |
| Presentación | HTML, CSS/SCSS e Inter Variable mediante Fontsource | Paleta índigo, diseño adaptable, cuadros de diálogo nativos y tipografía empaquetada con la aplicación. |
| Compilación web | Node.js, npm, Angular CLI, compilador Angular y tslib | Instalación, compilación, servidor de desarrollo y utilidades que usa el código compilado. `package-lock.json` fija el árbol de dependencias. |
| Servicio web | Python 3.12, FastAPI y Uvicorn | API REST, servidor ASGI, rutas versionadas y manejo centralizado de errores. |
| Contratos y configuración | Pydantic v2 y Pydantic Settings | Validación de UUID, entradas tipadas, presupuesto, respuestas y variables de entorno. |
| Acceso relacional | SQL, PostgreSQL, SQLAlchemy 2 y Psycopg 3 | Persistencia relacional, consultas ORM, transacciones, roles, RLS y conexión a PostgreSQL. |
| Plataforma de datos | Supabase, Supabase Auth, PostgREST/Data API y pooler de sesión | Base independiente, identidad, guardado autorizado por JWT y conexión PostgreSQL con TLS. |
| Integraciones Python | HTTPX y cliente oficial de Supabase | HTTPX realiza las llamadas del gateway de cuenta y guardados. El cliente oficial forma parte de la integración Python disponible en el backend. |
| Imágenes | URLs HTTPS y referencias a Storage de origen o proveedores externos | Galerías y miniaturas por URL con registro de procedencia. |
| Motor lógico | SWI-Prolog, Janus con `janus-swi` y ejecución por subproceso | Evaluación declarativa y búsqueda por restricciones. El transporte por subproceso usa JSON por entrada y salida estándar. |
| Analítica | NumPy; `Decimal` de Python y céntimos enteros para dinero | NumPy calcula estadística descriptiva. `Decimal` calcula importes y el presupuesto llega a Prolog en céntimos. |
| Contrato de API | OpenAPI, Swagger UI y ReDoc | Exploración de rutas, esquemas de datos y respuestas. |
| Calidad | Pytest, HTTPX, PLUnit, Vitest, jsdom, Ruff y Prettier | Pruebas Python, HTTP, Prolog y Angular. Ruff analiza y formatea Python. Prettier formatea el frontend. |
| Entorno y control de versiones | Git, EditorConfig, PowerShell, Supabase CLI y uv | Convenciones del repositorio, scripts reproducibles, herramientas de migración y dependencias Python registradas en `uv.lock`. |
| Publicación | Docker, Render Blueprint y Vercel Build Output API | Contenedor de la API con SWI-Prolog, definición del servicio web y paquete estático de Angular con rutas hacia la API. |

Versiones y dependencias declaradas en [package.json](../frontend/package.json) y [pyproject.toml](../backend/pyproject.toml). La configuración de compilación vive en [angular.json](../frontend/angular.json).

## 5. Base de datos y procedencia del catálogo

### 5.1 Entidades

| Grupo | Tablas o servicio | Responsabilidad |
|---|---|---|
| Catálogo | `categorias`, `marcas`, `tipos_producto`, `productos`, `imagenes_producto` | Clasificación, referencias de marca, precios, estado activo y medios con procedencia. |
| Fichas | `atributos_tecnicos`, `atributos_categoria`, `valores_atributo_producto` | Diccionario de atributos, asociación con categorías y asignación de valores tipados por producto. |
| Asesor | `familias_perfil_asesoria`, `perfiles_asesoria`, `reglas_presupuesto_perfil` | Perfiles de uso, RAM mínima, requisito de GPU, referencias de presupuesto y asignación orientativa por rol. |
| Conocimiento | `compatibilidad_cpu_chipset` | Matriz genérica de socket, generación y chipset consultada para la evaluación. |
| Cuenta | Supabase Auth y `public.smartpc_configurations` | Identidad administrada por Auth y selecciones de PC asociadas a su propietario. |

Las primeras doce tablas pertenecen al esquema privado `smartpc`. Las claves UUID identifican filas y las claves foráneas enlazan productos, atributos e imágenes. Las configuraciones guardadas conservan la selección como JSON, con identificadores, roles, cantidades y presupuesto si se indicó.

### 5.2 Fichas EAV

EAV significa entidad, atributo y valor. La entidad puede ser un procesador, el atributo puede ser «socket» y el valor textual puede ser `AM4`. Otro atributo del mismo procesador podría ser numérico, como el número de núcleos. La tabla de valores exige que cada registro tenga exactamente un valor de texto, número o booleano. Se puede reutilizar el modelo para fichas distintas y usar un diccionario canónico para interpretar unidades y nombres.

### 5.3 Lote y migraciones

El catálogo incorpora un lote de referencia extraído de RYA-Tech y cargado en una base independiente de SmartPC. La trazabilidad del lote registra **111 productos, 179 imágenes y 938 valores EAV**. Son cifras de la carga documentada y se distinguen de los contadores dinámicos del panel administrativo.

La extracción se realizó sobre una instantánea de lectura. La validación revisó relaciones, procedencia y exclusión de datos comerciales o privados ajenos al alcance. La importación local se ensayó con reversión e idempotencia. Las migraciones versionadas cubren el catálogo reducido, el rol de lectura, la persistencia por propietario y el rol escritor administrativo. La referencia original y la aplicación operan en proyectos de base de datos separados. [Registro de extracción](logs/fase-02c-extraccion-real.md) · [Migraciones](../database/migrations/) · [Integración Supabase](integrations/supabase-smartpc.md)

## 6. Módulos y recorridos

### 6.1 Catálogo

El usuario busca por texto, filtra por categoría, marca, alcance, rol, precio o facetas técnicas, y elige ver 12, 24 o 48 productos. Puede ordenar por nombre, precio, fecha o en orden aleatorio. Para este último, la aplicación conserva una semilla y el servidor aplica el orden antes de paginar. Así se evita que un mismo listado cambie arbitrariamente al pasar de página. La ficha detalla el SKU, marca, precio referencial, atributos y galería de imágenes.

### 6.2 Configurador

1. El usuario empieza eligiendo piezas manualmente o desde un componente.
2. El selector muestra las opciones del rol solicitado para la selección actual. FastAPI prueba cada incorporación o sustitución con el motor de compatibilidad y filtra antes de paginar.
3. El usuario puede cambiar, quitar y ajustar cantidades. RAM y almacenamiento admiten varias unidades, de acuerdo con los límites del servidor.
4. FastAPI valida productos y roles, consulta datos autorizados, calcula importes y ejecuta Prolog.
5. La interfaz presenta el resumen, el diagnóstico por regla y la potencia de referencia. Distingue la suma de potencias publicadas de la capacidad continua de la fuente y marca la suma como parcial cuando corresponde.

El presupuesto opcional sirve para comparar el total con el máximo indicado. El precio se calcula en el servidor desde las piezas y cantidades. En RAM se distingue la capacidad del kit de la cantidad de módulos para evitar cálculos duplicados. [Filtrado preventivo](decisions/0007-preventive-compatibility-and-price-alternatives.md) · [Potencia publicada](decisions/0008-catalog-order-and-published-power.md)

### 6.3 Asesor por presupuesto

El flujo comienza en `/asesor`: seleccionar perfil, establecer el presupuesto máximo y pedir de una a tres alternativas. El servidor usa los requisitos del perfil y el catálogo activo. Prolog busca combinaciones, revisa las reglas y mantiene opciones de diferentes precios dentro del dominio explorado. El asesor permite compararlas lado a lado y llevar una al configurador para una nueva evaluación.

La recomendación separa las restricciones de las preferencias. Presupuesto, roles requeridos, RAM mínima y ausencia de conflictos explícitos son condiciones de la búsqueda. Los porcentajes por rol orientan la selección. La interfaz informa los resultados y ofrece información avanzada para consultar cobertura y estadísticas.

### 6.4 Cuenta y configuraciones guardadas

La cuenta se usa con correo y contraseña. Supabase Auth verifica las credenciales y FastAPI administra las cookies de sesión. El guardado registra el nombre y la selección. Al volver a abrirla, SmartPC obtiene los precios y el diagnóstico con los datos vigentes del catálogo. En «Mis configuraciones» el propietario puede consultar, renombrar y eliminar sus selecciones.

### 6.5 Administración

El enlace **Administración** se añade a la navegación para una sesión con rol de administrador. El dashboard resume productos activos, fichas por verificar, productos sin imagen registrada y distribución por categoría. Los productos se pueden crear, editar, activar o desactivar. Los formularios técnicos se adaptan a la categoría y el rol de armado se deriva de ella. La verificación administrativa de una ficha registra su fuente HTTPS y se distingue del resultado de compatibilidad de un armado.

El módulo de perfiles gestiona familias existentes, perfiles, RAM mínima, requisito de GPU, rango orientativo y reglas de reparto. El listado de usuarios, de solo lectura, muestra el rol y el estado de confirmación del correo. [Registro del panel](logs/fase-07-panel-admin-y-preparacion-deploy.md) · [Navegación y migración aplicada](logs/admin-navegacion-y-migracion-aplicada.md)

## 7. Paradigmas de programación

### 7.1 Funcional con Python

El backend utiliza funciones de transformación en el dominio. Un ejemplo es clasificar una categoría por su slug y nombre para obtener su rol canónico y familia técnica. Otro es normalizar el tipo de RAM para que entradas procedentes de distintas fichas se comparen como valores de un mismo vocabulario. Las estructuras normalizadas reducen la dependencia de los formatos de presentación. Los servicios reúnen los datos y los módulos funcionales realizan las transformaciones reproductibles. [Código funcional](../backend/app/functional/)

### 7.2 Lógico y declarativo con SWI-Prolog

La base de reglas recibe componentes normalizados y una matriz de chipset en cada solicitud. Los predicados expresan relaciones de socket y chipset, memoria y ranuras, interfaces de almacenamiento, tamaños, potencia, salida de video y refrigeración. La implementación contempla 19 reglas y devuelve un resultado por regla con conclusión lógica, calidad de evidencia y explicación.

Ejemplo conceptual: una CPU `LGA1700` y una placa `AM4` incumplen la igualdad requerida por la regla de socket. Ese conflicto se puede explicar y la CPU queda fuera del selector de la placa. Una coincidencia de socket permite evaluar otras condiciones de la configuración. Janus enlaza términos sin construir consultas por concatenación. La alternativa por subproceso ejecuta las mismas reglas con un protocolo JSON. [Reglas](../prolog/rules/compatibility.pl) · [Puente Python](../backend/app/logic/engine.py)

En el asesor, Prolog descarta ramas cuando el costo acumulado más el mínimo de las piezas restantes supera el presupuesto. Trabajar con céntimos permite tratar exactamente el límite monetario. La exploración se acota por candidatos, nodos y tiempo, y el servicio reevalúa las alternativas que devuelve el motor antes de presentarlas. [Búsqueda declarativa](../prolog/rules/recommendation.pl) · [Diseño del asesor](decisions/0004-phase5a-budget-recommendation-and-analytics.md)

### 7.3 Multiparadigma y estadística

Python combina clases de servicios y repositorios, flujo imperativo de validación, funciones de transformación y llamadas a un motor declarativo. NumPy procesa arreglos finitos para estadísticas descriptivas como media, mediana, mínimos, máximos y percentiles. El informe estadístico mantiene separados los precios del catálogo por rol y los totales de las alternativas encontradas. Cada conjunto describe una población distinta. El cálculo de compatibilidad continúa en Prolog y el cálculo monetario exacto conserva su contrato numérico. [Servicios](../backend/app/services/) · [Estadísticas de recomendación](../backend/app/analytics/recommendation_stats.py)

## 8. API y seguridad

| Método y ruta bajo `/api/v1` | Función |
|---|---|
| `GET /health` | Estado del servicio y de sus subsistemas. |
| `GET /catalog/categories`, `/brands`, `/filters`, `/products`, `/products/{identifier}` | Explorar el catálogo, sus filtros y sus fichas. Las rutas abreviadas de esta fila comparten el prefijo `/catalog`. |
| `POST /configurator/candidates`, `POST /configurator/evaluate` | Consultar opciones filtradas y evaluar una selección parcial o completa. |
| `GET /advisor/profiles`, `POST /advisor/recommend` | Cargar perfiles y buscar alternativas por presupuesto. |
| `POST /auth/register`, `/login`, `/refresh`, `/logout` y `GET /auth/session` | Gestionar cuenta y sesión. Las rutas abreviadas de esta fila comparten el prefijo `/auth`. |
| `GET/POST /configurations`, `GET/PUT/DELETE /configurations/{id}`, `POST /configurations/{id}/evaluate` | Gestionar y reevaluar configuraciones del propietario. |
| `GET /admin/access`, `/dashboard`, `/lookups`, `/users` | Consultar autorización, indicadores, opciones de formulario y usuarios. Las rutas abreviadas de esta fila comparten el prefijo `/admin`. |
| `GET/POST /admin/products`, `GET/PUT /admin/products/{id}`, `GET/POST /admin/profiles`, `PUT /admin/profiles/{id}` | Consultar y mantener productos, fichas y perfiles. |

La API valida tipos y campos admitidos con Pydantic. Usa consultas parametrizadas mediante SQLAlchemy. Los datos internos del catálogo se excluyen de las respuestas públicas. Cookies HttpOnly transportan la sesión y se marcan como seguras en producción. Las operaciones de escritura de cuenta y administración verifican el origen y el encabezado de solicitud. La autorización del panel se comprueba en FastAPI y el rol se obtiene de metadatos de aplicación administrados por Supabase Auth.

PostgreSQL aplica seguridad por fila (RLS). El acceso a guardados se comprueba por propietario y el catálogo usa conexiones de lectura y escritura separadas. La cuenta lectora consulta las tablas privadas. El escritor tiene permisos acotados y la desactivación conserva las referencias de cada producto. Las claves y conexiones sensibles se configuran en el backend. [Routers](../backend/app/api/v1/routers/) · [Contrato HTTP](api/README.md)

## 9. Pruebas y demostración

| Verificación | Cobertura |
|---|---|
| Python y API | Validación de campos, importes exactos, filtrado antes de paginar, paridad de motores, restricciones de roles y operaciones administrativas. |
| PostgreSQL y RLS | Lectura con el rol restringido, escrituras con el rol del panel y acceso a guardados limitado por propietario. |
| Prolog | Estado del runtime, evaluación de reglas, cálculo de RAM por kits, presupuesto exacto y búsqueda acotada. |
| Angular | Renderizado y contratos HTTP, estados del selector, transferencia al configurador y visibilidad del enlace Administración según la sesión. |
| Verificación del entorno | Compilación Angular de producción y comprobación del escritor dedicado mediante una actualización revertida en Supabase. |

El 4 de diciembre de 2026, la suite de verificación se completó correctamente en el entorno local con **105 pruebas aprobadas**: 64 en Pytest, 19 en PLUnit y 22 en Angular con Vitest. Ruff también aprobó las comprobaciones de análisis y formato.

### Guion de exposición

1. Abrir el catálogo, buscar una pieza y mostrar su ficha técnica.
2. Seleccionar una placa AM4 y observar el selector de CPU. Elegir un procesador de la lista y abrir el diagnóstico para explicar qué condiciones evaluó el sistema.
3. Buscar alternativas desde el asesor con un presupuesto máximo. Comparar costos y abrir una propuesta para reevaluarla.
4. Iniciar sesión con una cuenta de demostración y guardar la configuración.
5. Entrar a Administración, mostrar los indicadores y explicar cómo una edición de ficha alimenta el catálogo y el configurador.

Para la evidencia visual, registrar una captura por recorrido con pie descriptivo, versión y resultado observado. [Guía académica](course/entrega-tecnica.md) · [Suite reproducible](../scripts/test.ps1)

## 10. Ejecución y arquitectura de publicación

### Entorno local

El entorno de referencia usa Windows, PowerShell, Python 3.12, uv, Node.js 24, npm 11 y SWI-Prolog. Desde la raíz del repositorio:

```powershell
.\scripts\check-environment.ps1
.\scripts\setup.ps1
.\scripts\start-backend.ps1
```

En otra terminal:

```powershell
.\scripts\start-frontend.ps1 -Port 4201
```

La interfaz local se abre en [localhost:4201](http://localhost:4201/). FastAPI escucha en el puerto 8000 y ofrece [Swagger UI](http://127.0.0.1:8000/docs), [ReDoc](http://127.0.0.1:8000/redoc) y el [estado de la API](http://127.0.0.1:8000/api/v1/health). El proxy de desarrollo reenvía las rutas `/api` a FastAPI. Los nombres de las variables de configuración están en la [plantilla de entorno](../backend/.env.example).

### Arquitectura preparada para publicación

- **Render** es el destino de la API mediante el contenedor definido en Dockerfile. El Blueprint declara el servicio, la comprobación de salud y las variables que se configuran en el backend.
- **Vercel** es el destino del frontend Angular. El build genera la salida estática y las rutas para solicitudes `/api/v1` hacia Render. Las rutas de la aplicación usan el documento principal de Angular, lo que permite abrir directamente páginas como `/cuenta` y `/admin`.
- **Supabase** proporciona PostgreSQL y Auth. La configuración del entorno publicado vincula el origen frontend permitido para las solicitudes de sesión y la redirección de confirmación de correo.

[Dockerfile](../Dockerfile) · [Blueprint](../render.yaml) · [Build de Vercel](../frontend/scripts/build-vercel.mjs) · [Guía de publicación](environment/render-vercel.md)

## 11. Conclusiones

SmartPC integra catálogo, diagnóstico, recomendación y gestión en un mismo recorrido de armado. La selección preventiva aplica las reglas antes de elegir una pieza, mientras el diagnóstico permite explicar el resultado de cada comprobación. El asesor incorpora el presupuesto como máximo y ofrece alternativas comparables según el uso previsto.

La organización por capas permite relacionar una acción de Angular con un contrato de FastAPI, una operación de PostgreSQL y una regla de SWI-Prolog. NumPy aporta una lectura descriptiva de los precios y el panel administrativo conecta el mantenimiento de fichas y perfiles con las funciones que utiliza el usuario. La propuesta demuestra cómo combinar distintas herramientas y paradigmas dentro de una aplicación con un objetivo común.

## 12. Referencias y anexos

- **Fuente del catálogo:** [RYA-Tech](https://github.com/said-ssj/RYA-Tech) y [revisión de origen](migration/revision-rya-2026-12-03.md).
- **Fundamento técnico:** [arquitectura](architecture/overview.md), [motor de compatibilidad](architecture/compatibility-engine.md) y [decisiones arquitectónicas](decisions/).
- **Operación:** [README](../README.md), [entorno local](environment.md), [migraciones](../database/migrations/) y [publicación](environment/render-vercel.md).
- **Evidencias:** [guion de exposición](course/entrega-tecnica.md), [registros de desarrollo y pruebas](logs/) y [referencia de API](api/README.md).
