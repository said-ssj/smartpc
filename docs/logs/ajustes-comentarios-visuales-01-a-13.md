# Ajustes de los comentarios visuales 1–13

Fecha: 2026-12-04 (America/Lima).

## Cambios solicitados y realizados

1. Inicio: eliminado «Estado de los servicios» y la consulta automática de salud que solo alimentaba ese bloque. El endpoint de salud sigue disponible para uso técnico.
2. Footer compartido: «SmartPC © 2026».
3. Inicio: eliminada la etiqueta «Tu próximo equipo empieza aquí».
4. Catálogo: controles de cantidad (12/24/48) y orden en la barra de resultados; eliminado el orden de la columna de filtros. Cambio de cantidad reinicia la página y cancela solicitudes anteriores.
5. Precios: controles nativos de rango mínimo/máximo entre S/0 y S/10,000, con etiquetas accesibles y límites que no se cruzan.
6. Catálogo: orden aleatorio predeterminado, estable por semilla durante la paginación; ordenación antes de OFFSET/LIMIT en el repositorio. Se conservan nombre, precio y fecha como alternativas.
7. Galería: tarjeta de 510 px y escenario de 320 px, ajuste contain, miniaturas de tamaño fijo y fondo blanco. También se unificaron a blanco las áreas de imagen del catálogo y del selector.
8. Aviso de ficha: «Ficha comercial por verificar. No certifica compatibilidad.»
9. Configurador: filas principales de 68 px y líneas de piezas de 56 px, con nombres truncados visualmente y nombre completo accesible. Las cantidades/líneas adicionales siguen disponibles sin depender de cuántas palabras tiene el producto.
10. Productos seleccionados: miniatura real de 44 px y ampliación mediante dialog nativo, fondo blanco, cierre y Escape. Si falla la imagen se muestra un guion, sin fotografía inventada. RAM/almacenamiento tienen imagen en cada línea de producto.
11. Potencia: nuevo resumen autoritativo del servidor en la evaluación; muestra watts publicados sumados por cantidades, capacidad de fuente separada y aviso de datos parciales. El total no se rellena con TDP/base ni se presenta como consumo real medido. ADR 0008 detalla el contrato.
12. Etiqueta confusa: «Revisión técnica pendiente» y explicación de que no se detectaron conflictos con los datos disponibles pero falta confirmar fichas y BIOS. Se mantienen las reglas/condiciones internas.
13. Login: reparto de columnas 40/60, formulario de hasta 34 rem y espaciado adaptable a la altura de escritorio. Se permite scroll cuando una pantalla pequeña o contenido excepcional lo requieran, en vez de ocultar controles.

## Archivos

Inicio HTML/TS/SCSS y su spec; layout principal; catálogo HTML/TS/SCSS y servicio/modelo; detalle HTML/SCSS; configurador HTML/TS/SCSS y modelo; nuevo componente compartido `product-image`; cuenta SCSS; estilos globales. Backend: catálogo (DTO, router, servicio y repositorio para sort/seed), configurador (DTO/resumen de potencia) y pruebas de integración/unidad. ADR 0008 y este registro.

## Verificación

- Suite completa `scripts/test.ps1` correcta: Ruff, 62 Pytest, 19 PLUnit y 21 Angular, salida 0. Se conserva el aviso conocido de TestClient/httpx.
- Nueva regresión de PostgreSQL: semilla repetible, páginas sin IDs repetidos y correspondencia de 12+12 con una página de 24. Nueva regresión de potencia: cantidades, TDP excluido, fuente separada y datos faltantes. Angular: 12/24/48, semilla, cancelación y precio máximo; tests anteriores adaptados a las eliminaciones/textos solicitados.
- Build final correcto: 493.61 kB iniciales, 122.66 kB de transferencia estimada. Avisos SCSS de cuenta 5.68 kB, configurador 7.11 kB, catálogo 4.70 kB y detalle 4.02 kB, por encima del aviso de 4 kB y bajo el error de 8 kB. No se elevaron presupuestos.
- Navegador real a 1484×678: login con altura de documento exactamente 678 px, ancho 1484 px, sin scroll en el caso normal. La columna derecha ocupa 60 %.
- Catálogo real: mezcla de categorías y fabricantes; menú de 24 devolvió 24 tarjetas / 5 páginas y menú de 48 devolvió 48 tarjetas. Ambos órdenes explícitos y filtros conservan el contrato de API.
- Galería del Ryzen 5 5600: antes y después de cambiar a imagen 2, tarjeta 510 px y escenario 320 px; aviso abreviado visible.
- Propuesta real transferida del asesor al configurador: siete filas principales de 68 px, sin desbordamiento horizontal en 1484 px. Miniatura del Ryzen 5 7600 abrió imagen grande real en un dialog de 800 px. El resumen presentó 148.8 W de carga publicada y fuente de 650 W para ese armado.
- La conexión CUA se cerró durante el intento de cerrar la imagen/restaurar viewport. Un intento de reconexión también falló. La revisión móvil de esta última versión no llegó a ejecutarse; el navegador de prueba puede conservar el tamaño 1484×678 y el dialog abierto. No se afirma haber restaurado ese viewport. La comprobación de escritorio y el build/suite anteriores sí concluyeron.

El backend local se reinició para cargar el nuevo contrato. Frontend en 4201 y backend en 8000 activos. Sin nuevas dependencias, cambios de esquema, escrituras a RYA, migraciones remotas, despliegue, commit ni push.
