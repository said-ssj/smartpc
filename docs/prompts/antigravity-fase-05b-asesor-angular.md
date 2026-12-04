# Antigravity — Fase 5B: asesor por presupuesto y comparación Angular

Trabaja en `C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc`. Comienza solo tras revisar la implementación y el registro de 5A. Implementa esta fase sin iniciar autenticación ni guardado en cuenta.

## Lectura y reutilización

Lee `AGENTS.md`, ADR 0002/0003 y ADR de 5A, `docs/api/README.md`, los registros 4C/5A, modelos/servicios de catálogo/configurador y los estilos actuales. Reutiliza Angular standalone, contratos estrictos y Reactive Forms. La arquitectura sigue Angular → FastAPI → PostgreSQL/Prolog; ninguna credencial de BD llega al navegador.

## Implementación

1. Integra una pantalla de asesor en la navegación SmartPC, con perfil cargado desde la API, presupuesto PEN y solicitud acotada de alternativas. No hardcodear perfiles ni reglas de reparto que ya devuelve el backend.
2. Consume los contratos reales de 5A. No generes combinaciones, precios ni compatibilidad en Angular. Formulario con validación exacta de formato monetario, mensajes claros y control de solicitudes repetidas.
3. Muestra alternativas con componentes/cantidades, total y margen, requisitos cumplidos, criterios de selección y evaluación. Usa «propuesta por verificar» cuando corresponda; nunca anunciar rendimiento superior por precio ni compatibilidad certificada desde fichas comerciales.
4. Presenta condiciones, datos ausentes, necesidad de refrigeración no incluida y desviaciones de reparto. Almacenamiento debe verse aunque no tenga rango de presupuesto configurado; no inventar ese porcentaje en pantalla.
5. Diferencia: perfiles sin datos, presupuesto insuficiente demostrado en el dominio evaluado, búsqueda limitada sin propuestas, resultados parciales por límite, error de BD, timeout y fallo del motor. No generalizar una búsqueda truncada a «no existe una PC para tu presupuesto».
6. Compara hasta tres propuestas con diferencias de selección, RAM total por kits, almacenamiento conocido, precio y estados. Compara solo magnitudes con igual significado/unidad. Campos ausentes permanecen ausentes; no introducir score global ni barras de rendimiento sin mediciones reales.
7. Presenta las estadísticas descriptivas que exponga 5A con población/muestra, unidades, cantidad y limitaciones visibles; no recalcular con un subconjunto paginado ni mezclar muestra de propuestas y catálogo completo. El gráfico es opcional si una tabla explica mejor la información.
8. Permite abrir una propuesta en el configurador existente pasando solo IDs/roles/cantidades en un estado temporal tipado compartido. No uses precios/veredictos del asesor como autoridad: el configurador reevalúa con FastAPI. No transportar payload arbitrario como código ni crear persistencia en BD/localStorage como supuesto guardado en cuenta. La navegación normal no pierde los componentes antes de transferirlos.
9. Ante cambios de perfil/presupuesto, cancela solicitudes obsoletas o descarta sus resultados. Señala cuándo los resultados corresponden a parámetros anteriores y no los transfiere como si fueran vigentes. Conserva la protección equivalente ya aplicada al configurador.
10. Respeta diseño SmartPC, teclado, foco, etiquetas y estados que no dependan solo del color. Móvil y escritorio sin desbordamiento; errores de imágenes con representación honesta.

## Pruebas y aceptación

- Tests Angular de validación, lectura de perfiles, resultados por verificar, condiciones, búsqueda truncada, cero propuestas y errores diferenciados; respuesta antigua no sobrescribe una solicitud nueva.
- Tests de comparación con faltantes y unidades; transferencia a `/configurador` conserva IDs/cantidades y provoca una evaluación nueva con precios del servidor.
- `npm run build` y `scripts/test.ps1`; registra avisos sin aumentar presupuestos de compilación solo para ocultarlos.
- Navegador con datos reales: pedir alternativas en un perfil/presupuesto viable encontrado durante 5A, comparar y transferir una al configurador. Probar también presupuesto inviable o búsqueda limitada y un fallo del backend. Comprobar móvil, teclado y ausencia de acceso directo a Supabase desde Angular.
- Actualiza README y crea `docs/logs/fase-05b-asesor-angular.md` con archivos, resultados, evidencia real y límites antes de redactar 6A.

No añadir usuarios, favoritos persistentes, guardado en cuenta, comercio, benchmarks ficticios, nuevas migraciones remotas, `db push`, `create_all`, commit/push ni despliegues. No tocar RYA `rasudbiaxwyoojxxdutz`; destino exclusivo `owigqwbyubyjctvikxga`. Entrega código y pruebas verificables.
