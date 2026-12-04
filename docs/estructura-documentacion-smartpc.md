# SmartPC — Estructura del informe y documentación técnica

**Uso de esta plantilla:** completa los campos entre corchetes y agrega evidencias reproducibles. Usa el informe como documento principal de la entrega y los enlaces como respaldo técnico.

## Índice propuesto

1. [Portada y resumen](#1-portada-y-resumen)
2. [Problema, objetivos y alcance](#2-problema-objetivos-y-alcance)
3. [Requisitos y roles](#3-requisitos-y-roles)
4. [Arquitectura y datos](#4-arquitectura-y-datos)
5. [Módulos y recorridos](#5-módulos-y-recorridos)
6. [Paradigmas de programación](#6-paradigmas-de-programación)
7. [Pruebas y resultados](#7-pruebas-y-resultados)
8. [Instalación y publicación](#8-instalación-y-publicación)
9. [Resultados, límites y siguientes pasos](#9-resultados-límites-y-siguientes-pasos)
10. [Referencias y anexos](#10-referencias-y-anexos)

## 1. Portada y resumen

| Campo | Completar |
|---|---|
| Proyecto | SmartPC |
| Universidad, curso y sección | [Completar] |
| Docente e integrantes | [Completar] |
| Fecha y versión presentada | [Fecha, etiqueta o commit] |

**Resumen:** [En un párrafo, describe el problema de elegir componentes, la solución de SmartPC, las tecnologías principales y qué casos se demostraron].

## 2. Problema, objetivos y alcance

- **Problema:** [Describe cómo una persona que quiere armar una PC decide si las piezas encajan y cuánto puede gastar].
- **Objetivo general:** [Formula un resultado verificable, como facilitar el armado y la comparación de configuraciones dentro de un presupuesto].
- **Objetivos específicos:** [Vincula cada objetivo con una función y una prueba o captura].
- **Alcance:** catálogo con precios referenciales en soles, configurador, asesor por presupuesto, cuenta con configuraciones guardadas y panel administrativo. Delimita que el proyecto es una herramienta de asesoría y armado, fuera del flujo comercial de una tienda.

## 3. Requisitos y roles

Documenta visualización del catálogo, selección de piezas, recomendaciones, guardado y administración con criterios de aceptación.

| Rol | Acciones que debe cubrir el informe |
|---|---|
| Visitante | Explorar catálogo, evaluar un armado y obtener propuestas. |
| Usuario registrado | Guardar, consultar y reabrir sus propias configuraciones. |
| Administrador | Acceder a Administración, revisar indicadores, gestionar productos y perfiles, y consultar el listado de usuarios. |

Añade requisitos de seguridad, usabilidad y tiempos de respuesta si los vas a medir. Ejemplo de criterio de aceptación: «El enlace Administración solo aparece para una sesión con rol admin y el servidor rechaza una petición directa de un usuario estándar».

## 4. Arquitectura y datos

- **Diagrama general:** [Dibuja Angular → FastAPI → PostgreSQL en Supabase y las conexiones de FastAPI con Supabase Auth, SWI-Prolog y NumPy]. Identifica dónde corre cada parte en local y dónde correría al publicar.
- **Flujo de una evaluación:** [Sigue un conjunto de IDs desde el navegador hasta la lectura de fichas, normalización, evaluación en Prolog y respuesta al configurador].
- **Modelo de datos:** [Incluye un diagrama con productos, imágenes, categorías, atributos técnicos, perfiles, reglas de reparto y configuraciones guardadas]. Explica EAV con un ejemplo, como el socket de un procesador.
- **Origen y permisos:** identifica el lote de catálogo obtenido de RYA-Tech, la base independiente de SmartPC, las migraciones, las conexiones de lectura y escritura, la verificación del rol y cómo se protege el acceso a cada configuración guardada.

Fuentes internas: [arquitectura](architecture/overview.md), [migración del catálogo](migration/ryatech-migration-plan.md), [contrato de cuentas y configuraciones](decisions/0005-auth-and-owned-configurations.md) y [permisos de administración](logs/admin-navegacion-y-migracion-aplicada.md).

## 5. Módulos y recorridos

Para cada módulo incluye el propósito, quién lo usa, un flujo de principio a fin, una captura del resultado y un caso de error o límite.

| Módulo | Recorrido que conviene documentar |
|---|---|
| Inicio y catálogo | Buscar, filtrar por precio o categoría, cambiar el orden y abrir una ficha. |
| Configurador | Elegir una placa, mostrar cómo se filtran procesadores incompatibles y abrir el diagnóstico. Distinguir los conflictos confirmados de los casos pendientes de revisión. |
| Asesor | Elegir un perfil, fijar un presupuesto máximo, comparar propuestas y abrir una en el configurador. Incluir una búsqueda sin resultados. |
| Cuenta y guardados | Registrar o iniciar sesión, guardar una selección y volver a abrirla. |
| Administración | Entrar desde el encabezado, revisar el dashboard, editar una ficha o perfil y verificar el cambio donde se usa. Mostrar el listado de usuarios como vista de solo lectura. |

Consulta la [referencia de API](api/README.md) y el [registro del panel](logs/fase-07-panel-admin-y-preparacion-deploy.md).

## 6. Paradigmas de programación

Para cada caso identifica qué problema resuelve, un fragmento breve del código, sus entradas y salidas y cómo se verifica el resultado.

| Enfoque | Caso de SmartPC | Código |
|---|---|---|
| Programación funcional | Clasificación de roles y normalización de especificaciones. | [Funciones del dominio](../backend/app/functional/) |
| Programación lógica | Reglas de compatibilidad y búsqueda por restricciones. | [Reglas Prolog](../prolog/rules/) |
| Python multiparadigma | Servicios que coordinan la API, el catálogo y la evaluación. | [Servicios](../backend/app/services/) |
| Análisis con NumPy | Estadísticas descriptivas del catálogo y de las propuestas, como muestras separadas. | [Analítica](../backend/app/analytics/) |

Parte de la [guía académica](course/entrega-tecnica.md) y del [diseño del motor de compatibilidad](architecture/compatibility-engine.md).

## 7. Pruebas y resultados

Incluye la versión, el entorno, el comando ejecutado, su salida y la evidencia funcional. Distingue pruebas automatizadas, revisión manual en navegador y comprobaciones posteriores a publicar.

| Caso | Resultado esperado | Evidencia | Estado |
|---|---|---|---|
| Placa AM4 y selector de CPU | Se ocultan los procesadores con socket incompatible. | [Captura y prueba] | [Completar] |
| Asesor con un tope en soles | Cada propuesta devuelta queda dentro del máximo. | [Entrada, precios y captura] | [Completar] |
| Permisos de administración | Cuenta estándar sin enlace y API con 403. La cuenta admin sí puede entrar. | [Prueba de ambos roles] | [Completar] |
| Edición de una ficha | El dato actualizado se ve en el catálogo y se usa en una nueva evaluación cuando corresponda. | [Antes, después y evaluación] | [Completar] |
| Guardado privado | La configuración reaparece para su propietario y se rechaza el acceso de otra cuenta. | [Prueba] | [Completar] |

Registra aquí la ejecución de `scripts/test.ps1` y la compilación del frontend correspondiente a la versión de entrega. Evita reutilizar cifras de una versión anterior como resultados de una nueva.

## 8. Instalación y publicación

- **Local:** [Requisitos, instalación, arranque y URLs]. Usa el [README](../README.md) y la [guía de entorno](environment.md).
- **Publicación:** [Estado, commit y URLs reales de Vercel y Render cuando existan]. Registra variables requeridas por nombre, migraciones aplicadas, redirección de correo de Supabase y pruebas del entorno publicado. Consulta la [guía Render y Vercel](environment/render-vercel.md).
- **Antes de publicar:** [ ] Registrar versión y resultado de pruebas. [ ] Revisar que el repositorio y las capturas no incluyan credenciales ni datos personales. [ ] Preparar evidencias de catálogo, asesor, guardado y panel.
- **Después de publicar:** [ ] Abrir rutas directas de Angular. [ ] Confirmar y probar una cuenta de demostración. [ ] Verificar ambos roles, evaluación Prolog y guardado desde el dominio público.

## 9. Resultados, límites y siguientes pasos

- **Resultados:** [Indica qué objetivos se alcanzaron y con qué evidencia].
- **Límites:** [Explica qué depende de fichas incompletas, por qué la potencia publicada es una referencia y cómo interpreta el usuario una búsqueda truncada o sin propuestas].
- **Siguientes pasos:** [Prioriza mejoras con base en los resultados, por ejemplo ampliar el catálogo o documentar el manejo de piezas inactivas en armados guardados].

## 10. Referencias y anexos

- **Referencias:** fuente del catálogo, documentación oficial usada y decisiones de diseño del proyecto. Indica qué decisión o funcionalidad respalda cada referencia.
- **Anexo A:** diagramas de arquitectura, datos y flujo de evaluación.
- **Anexo B:** capturas numeradas con pie, versión y recorrido probado.
- **Anexo C:** salida de pruebas y ejemplos de API con datos de muestra.
- **Anexo D:** [guion de exposición](course/entrega-tecnica.md), [decisiones técnicas](decisions/) y [registros por fase](logs/).
