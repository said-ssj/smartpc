# SmartPC — Guía de demostración y trazabilidad académica

Fecha: 2026-12-03. Curso: Lenguajes de Programación, UTP.

## Propósito y alcance

SmartPC explora un catálogo real, evalúa selecciones de componentes, propone alternativas por perfil/presupuesto y conserva configuraciones personales. No comercializa productos. Las fichas comerciales permanecen POR_VERIFICAR; una coincidencia de socket no certifica BIOS, revisión exacta o conectores.

## Paradigmas aplicados

| Área | Implementación verificable | Responsabilidad |
|---|---|---|
| SQL/PostgreSQL | `database/migrations/`, políticas de catálogo y configuraciones | Integridad, dinero decimal, aislamiento por propietario e índices |
| Python funcional | `backend/app/functional/compatibility_contract.py`, `recommendation_contract.py`, `provenance.py` | Normalización, unidades, procedencia y céntimos exactos sin mutar el origen |
| Programación lógica | `prolog/rules/compatibility.pl`, `recommendation.pl` | Reglas explicables, búsqueda por restricciones, poda y resultados parciales |
| Python multiparadigma | `PrologEngine`, routers/services/repositories, contratos Pydantic | Interfaces Janus/subproceso, validación y coordinación |
| NumPy | `backend/app/analytics/recommendation_stats.py` | Estadísticas descriptivas; catálogo y muestra de propuestas separados |
| Angular/TypeScript | Catálogo, configurador, asesor y cuenta | Estado reactivo, HTTP tipado, formularios y descarte de respuestas obsoletas |

Los precios se calculan con Decimal en Python y céntimos enteros en Prolog. Los arreglos float64 de NumPy son descriptivos y no deciden el cumplimiento del presupuesto. No se deduce rendimiento desde el precio ni se invocan modelos de IA para sustituir Prolog.

## Ejecución

Desde la raíz, en terminales separadas:

```powershell
.\scripts\start-backend.ps1 -NoReload
.\scripts\start-frontend.ps1 -Port 4201
```

Abrir `http://localhost:4201`. Angular reenvía `/api` al backend local mediante `frontend/proxy.conf.json`. No hace peticiones directas de datos a Supabase desde el navegador. `.env` queda exclusivamente en backend, excluido de Git. No ocupar ni detener otros proyectos en el puerto 4200.

## Secuencia de demostración

1. Catálogo: búsqueda, categoría, siguiente página y detalle. Mostrar `POR_VERIFICAR` y el estado honesto de una imagen no disponible.
2. Configurador: seleccionar una CPU AM5 y una placa LGA1700 para mostrar conflicto de socket. Sustituir placa; explicar diferencias entre coincidencia, evidencia y completitud.
3. Asesor: perfil Programación, presupuesto 3500.00 PEN, hasta tres propuestas. Explicar presupuesto exacto, almacenamiento sin rango porcentual y estadísticas de poblaciones separadas.
4. Abrir una propuesta en el configurador: observar la nueva evaluación y el total recalculado. Las propuestas no son cotizaciones comerciales ni certificaciones técnicas.
5. Cuenta: registrarse con un correo propio, confirmar el correo que envía Supabase y luego ingresar. No compartir contraseñas por chat. Si el enlace de correo abre el sitio predeterminado del proveedor, regresar a `/cuenta` para ingresar después de confirmar.
6. Guardar desde el configurador con un nombre. En Mis configuraciones, abrir/reevaluar, modificar componentes y actualizar el mismo guardado; cambiar nombre o eliminar con confirmación visible. Comprobar acceso desde otra sesión propia si se dispone de ella.
7. Sin sesión, Mis configuraciones pide ingresar y el backend rechaza el guardado. La prueba automatizada con dos identidades verifica el aislamiento sin requerir cuentas personales en producción.

La selección de trabajo vive en memoria hasta guardarla; recargar o salir antes de guardar puede perderla. Las credenciales de usuarios pertenecen a Supabase Auth. No confundir los permisos MCP del agente con la sesión de la app.

## Verificación reproducible

```powershell
.\scripts\test.ps1
cd frontend
npm run build
```

Las pruebas de integración crean clústeres PostgreSQL locales aislados, aplican SQL y usan el lote real existente. Los tests de seguridad de cuentas usan un transporte Auth controlado y una prueba SQL con dos propietarios, sin enviar correos ni crear usuarios remotos. Los registros de la intervención distinguen esos resultados de las comprobaciones reales contra Supabase y navegador.

## Límites para explicar en la entrega

- La búsqueda tiene límites de tiempo/nodos/candidatos; truncamiento no significa ausencia global de solución ni óptimo garantizado.
- La matriz chipset es genérica; BIOS/QVL/conectores y algunas medidas faltan. No inventar evidencia.
- No hay coolers dedicados en el catálogo; una condición de refrigeración externa permanece visible y su precio puede no estar incluido.
- Las imágenes conservan URLs de origen; enlaces rotos/licencias no se resuelven inventando imágenes del producto.
- No se implementaron restablecimiento de contraseña, proveedores sociales ni despliegue público en esta fase.
- La comprobación de confirmación de correo e ingreso con cuenta personal depende de completar el flujo real del proveedor; no se declara probada por mocks.
