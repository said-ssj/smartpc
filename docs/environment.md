# Entorno de Desarrollo Detectado — SmartPC (Fase 1)

Registro de la inspección técnica del entorno local realizada durante la inicialización del proyecto en Windows (PowerShell). No se modificó el `PATH` global ni se instalaron herramientas del sistema con privilegios administrativos.

## Herramientas detectadas

| Herramienta | Estado | Versión detectada | Ubicación / Observaciones |
| :--- | :--- | :--- | :--- |
| **Sistema Operativo** | Detectado | Windows (win32 x64) | Terminal principal: PowerShell |
| **Python (preferido)** | Instalado | `3.12.0` | `C:\Users\alvar\AppData\Local\Programs\Python\Python312\python.exe` — Seleccionado para el `.venv` del backend |
| **Python (adicionales)** | Instalado | `3.14.7`, `3.14.4` | `C:\Python314\python.exe` y Python gestionado por `uv` |
| **pip** | Instalado | `23.2.1` (Py 3.12) / `26.2.1` (Py 3.14) | Disponible; gestionado preferentemente vía `uv` |
| **uv** | Instalado | `0.11.7` | `C:\Users\alvar\.local\bin\uv.exe` — Gestor principal y archivo de bloqueo `backend/uv.lock` |
| **Node.js** | Instalado | `v24.19.0` | Compatible con Angular CLI instalado |
| **npm** | Instalado | `11.17.0` | Gestor de paquetes del frontend |
| **Angular CLI** | Instalado | `22.1.8` | `C:\Users\alvar\AppData\Roaming\npm\ng.ps1` |
| **Git** | Instalado | `2.51.2.windows.1` | Repositorio local inicializado en la raíz del proyecto |
| **SWI-Prolog (`swipl`)** | Instalado (fuera de PATH) | `10.0.2` (x64-win64) | `C:\Program Files\swipl\bin\swipl.exe` (incluye `libswipl.dll` y `janus.dll`) |
| **Janus (`janus-swi`)** | Compatible y verificado | `1.5.3` | Instalado como extra opcional `[prolog]` en `backend/.venv` |
| **Supabase CLI** | Instalado | `2.120.0` | `C:\Users\alvar\AppData\Roaming\npm\supabase.ps1` (sin uso remoto en Fase 1) |
| **Docker** | Instalado | `29.5.3` (build `d1c06ef`) | `C:\Program Files\Docker\Docker\resources\bin\docker.exe` |

## Notas sobre SWI-Prolog y Janus en Windows

1. **Ubicación fuera de `PATH`**: `swipl.exe` está instalado en `C:\Program Files\swipl\bin\swipl.exe`, pero ese directorio no se encuentra en el `PATH` global del usuario ni del sistema.
2. **Resolución sin alterar Windows**: El módulo `backend/app/logic/engine.py` detecta automáticamente `SWIPL_PATH` (si se define en `backend/.env`), `shutil.which("swipl")` y las rutas estándar de instalación en Windows. Antes de importar `janus_swi`, registra el directorio de DLLs únicamente dentro del proceso actual de Python mediante `os.add_dll_directory` y el `PATH` local del proceso.
3. **Respaldo desacoplado**: Si en otro equipo o entorno de despliegue futuro (por ejemplo, Render) `janus-swi` no está compilado o disponible, la interfaz `PrologEngine` permite operar mediante `SubprocessPrologEngine` invocando `swipl` de forma controlada y segura.
4. **Compilación de `janus-swi`**: `janus-swi` se declaró como extra opcional (`prolog`) en `backend/pyproject.toml` para que `uv sync` funcione incluso en máquinas sin SWI-Prolog o sin herramientas de compilación C, mientras que `uv sync --extra prolog` (con `swipl\bin` en el entorno de proceso) instala el puente nativo.
