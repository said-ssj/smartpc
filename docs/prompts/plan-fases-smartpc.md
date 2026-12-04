# SmartPC — Secuencia de trabajo después del catálogo

Actualización de fase 6: cuentas y configuraciones personales implementadas; comprobaciones técnicas y documentación de entrega en [6A](../logs/fase-06a-cuentas-y-configuraciones.md) y [6B](../logs/fase-06b-verificacion-y-entrega.md). Asesor comprobado contra Supabase por pooler IPv4. El ensayo con correo personal confirmado no se declara realizado; despliegue público fuera de alcance. La tabla siguiente conserva el orden de trabajo de las fases, no es una instrucción para repetirlas.

Fecha: 2026-12-03. Actualizado tras revisar las entregas 3B–4C; las fases 5 y 6 permanecen pendientes.

## Estado de partida

- Fases 1 y 2B–2D: arquitectura, extracción real y catálogo independiente en Supabase documentados.
- Fases 3 y 3B: catálogo implementado y conexión runtime configurada en el entorno local; login `smartpc_fastapi_reader` hereda `smartpc_catalog_reader`. Revisión actual: conexión remota TLS, 111 productos y ausencia de permiso INSERT comprobadas.
- Fases 4A–4C: motor Prolog, API y configurador Angular implementados. Suite repetida: 46 Pytest, 12 PLUnit y 9 Angular aprobados, build correcto. Evaluación FastAPI TestClient → Supabase → Prolog real comprobada; navegador documentado en la entrega anterior, sin repetirlo en esta revisión.
- El catálogo contiene 111 productos; 65 corresponden a los siete roles del configurador. Los periféricos permanecen en el catálogo.
- Las fichas comerciales siguen `POR_VERIFICAR`. No hay evidencia suficiente para certificar compatibilidad exacta de placa/revisión/BIOS.

## Orden de ejecución

| Fase | Resultado | Requisito para cerrarla | Encargo |
|---|---|---|---|
| 3B | Conexión real del catálogo | Angular → FastAPI → Supabase probado con login lector | [Fase 3B](antigravity-fase-03b-conexion-runtime.md) |
| 4A | Motor explicable de compatibilidad | Normalización y Prolog probados, sin UI nueva | [Fase 4A](antigravity-fase-04a-motor-compatibilidad.md) |
| 4B | API de evaluación de configuraciones | Resuelve IDs reales, calcula precios y llama al motor | [Fase 4B](antigravity-fase-04b-api-configurador.md) |
| 4C | Configurador Angular | Selección, evaluación y resumen funcionando desde el navegador | [Fase 4C](antigravity-fase-04c-configurador-angular.md) |
| 5A | Recomendación por presupuesto, backend | Búsqueda acotada con restricciones y totales exactos | [Fase 5A](antigravity-fase-05a-recomendacion-backend.md) |
| 5B | Asesor y comparación visual | Alternativas explicadas, presupuesto y limitaciones visibles | [Fase 5B](antigravity-fase-05b-asesor-angular.md), depende de 5A |
| 6A | Identidad y configuraciones guardadas | Autorización por propietario y aislamiento entre usuarios | Requiere diseño de acceso separado del rol lector |
| 6B | Integración final y entrega académica | Pruebas completas, accesibilidad y documentación por paradigma | Depende de las funcionalidades anteriores |

Entrega a Antigravity **un encargo por vez**, ahora empezando por **5A**. Revisar su registro y evidencias antes de 5B. Los encargos 3B–4C permanecen como referencia histórica; no volver a ejecutar su aprovisionamiento ni reconstruir lo implementado. Evidencia actual en [Revisión 3B–4C](../logs/revision-3b-4c-y-preparacion-5.md).

## Delimitación de las fases posteriores

### Fase 5A — Recomendación y análisis

Reutilizar los perfiles y reglas de presupuesto ya cargados. Primero auditar cobertura de datos y viabilidad real del catálogo. Prolog expresa restricciones y búsqueda; Python prepara datos y coordina; NumPy calcula estadísticas descriptivas sobre datos disponibles. Dinero contractual en Decimal o céntimos enteros: las aproximaciones estadísticas no deciden si se cumple el presupuesto.

Exigir `total <= presupuesto`, límites de tiempo/candidatos y orden determinista. Una búsqueda truncada no demuestra que no exista solución. No presentar precio como rendimiento ni inventar benchmarks. Alternativas con datos pendientes deben identificarse como propuestas por verificar, nunca como ensamblajes certificados. No añadir automáticamente opciones fuera del presupuesto.

### Fase 5B — Asesor visual

Perfil, presupuesto, alternativas, desglose y comparación de magnitudes con significado real. Distinguir dato ausente, condición y conflicto. Usar los contratos de 5A; no repetir en Angular las reglas del motor ni introducir puntuaciones sin sustento.

### Fase 6A — Identidad y persistencia

Diseñar autenticación y almacenamiento propios sin importar usuarios de RYA. Revisar tokens en backend y probar aislamiento entre dos usuarios. El login lector del catálogo no debe recibir escritura para resolver esta función. Preparar esquema y políticas locales; aplicar cambios remotos únicamente dentro del alcance autorizado para esta fase.

### Fase 6B — Cierre

Validar los flujos completos, estados de fallo, accesibilidad, límites de carga y trazabilidad de SQL, Python funcional, Prolog y NumPy. Resolver imágenes pendientes sin sustituirlas por fotografías engañosas. Desplegar solo mediante un encargo autorizado aparte.

## Reglas compartidas

Leer `AGENTS.md` y ADR 0002/0003. Nunca escribir sobre RYA (`rasudbiaxwyoojxxdutz`). SmartPC utiliza exclusivamente `owigqwbyubyjctvikxga`. No reiniciar ni reimportar el catálogo, no introducir comercio electrónico, no ejecutar `create_all`, `db push`, commit/push ni despliegues como parte de estos encargos. No publicar secretos. Cada fase termina con implementación, pruebas pertinentes y registro en `docs/logs/`; no basta con otro plan.
