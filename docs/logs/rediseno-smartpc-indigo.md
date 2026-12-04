# Rediseño SmartPC — Índigo y configurador compacto

Fecha: 2026-12-03 (America/Lima).

## Solicitud

El usuario pidió rediseñar SmartPC con dos imágenes y enlazó la conversación de diseño `6b121551-33fc-83e9-a5d3-65b1f4964c71`. Se revisaron las preferencias y el código antes de modificarlo. ADR 0006 registra la paleta y el alcance.

## Cambios

- Variables globales con la paleta proporcionada; Inter autoalojada (paquete fijado 5.3.0), iconos SVG de hardware, botones/superficies coherentes.
- Navegación simplificada con marca de monitor, rutas principales y menú de cuenta accesible. Cuenta y configuraciones guardadas permanecen disponibles.
- Inicio orientado a comenzar un armado, explorar el catálogo o utilizar el asesor; estado técnico de servicios en un desplegable secundario.
- Configurador reorganizado con hero oscuro y franjas índigo, tres puntos de entrada funcionales, vista previa de componente real, filas compactas de los siete roles y resumen inferior.
- Selección de piezas en panel lateral mediante dialog nativo, con búsqueda, filtros, paginación, foco y cierre. Cantidades de RAM/almacenamiento y límites anteriores conservados.
- Diagnóstico progresivo con nombres legibles de reglas, condiciones, evidencia, detalle técnico, desglose de precios y datos pendientes. No se eliminaron reglas de evaluación.
- Marcadores de conflicto vinculados a las reglas vigentes. Al cambiar selección no quedan avisos rojos del resultado anterior. Se agregó comprobación de esa transición a la prueba de concurrencia existente.
- Guardado/actualización en un bloque desplegable; no se alteró autenticación ni persistencia.
- Ajustes de texto de catálogo/asesor para priorizar el uso de la herramienta sobre detalles de implementación.

## Archivos principales

`frontend/src/styles.scss`, `angular.json`, `package.json` y `package-lock.json`; layout principal; inicio; componente compartido `hardware-icon`; HTML/SCSS/TypeScript del configurador y su spec; textos de catálogo/asesor; ADR 0006 y este registro.

Se mantuvo el sistema de estilos SCSS existente. No se afirma haber instalado Taiga UI o Tailwind. La única dependencia nueva es la fuente Inter servida desde los archivos de la aplicación.

## Verificación

- `scripts/test.ps1`: Ruff correcto, 59 Pytest, 18 PLUnit y 17 Angular aprobados. Conserva el aviso conocido TestClient/httpx.
- Después del ajuste final de filas y de la comprobación de marcadores obsoletos: Angular 17/17 y build nuevamente correctos.
- Build final: 490.36 kB iniciales, 120.73 kB de transferencia estimada. Avisos de estilos: configurador 6.50 kB y catálogo 4.18 kB frente a aviso 4 kB; ambos bajo error 8 kB. No se modificaron presupuestos para ocultarlos.
- Navegador real contra FastAPI/Supabase: selector CPU cargó 14 productos; selección de Intel Core i3-12100F (389.00 PEN) y ASRock B550M-HDV (329.00 PEN), cierre automático del panel, nueva evaluación y total exacto 718.00 PEN. Conflicto real de socket señalado en CPU/placa y resumen (1 conflicto); diagnóstico abrió mostrando reglas y condición de GPU dedicada.
- Se comprobó el foco inicial del selector en búsqueda y retorno al botón del rol después de elegir.
- Revisión responsive a 390×844: sin desbordamiento horizontal (body y documento 375 px de contenido dentro del viewport de 390 px); se restauró el viewport de escritorio. Controles de cantidad/eliminación móviles ampliados posteriormente sin modificar distribución.

El bloque energético conserva «Pendiente» si faltan componentes/datos. El punto de entrada por componente no promete búsqueda híbrida no implementada. No se incluyeron precios ilustrativos de la maqueta en producción ni fotografías inventadas.

Sin cambios de backend/SQL, sin escrituras a RYA, sin migraciones, despliegues ni commit/push. Los servidores locales existentes se mantienen disponibles para revisar el diseño.
