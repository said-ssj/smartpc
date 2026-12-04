# Antigravity — Fase 3: catálogo SmartPC sobre Supabase preparado
Trabaja en C:\Users\alvar\Documents\Visual Studio Code\Clases\Python\smartpc.

Lee AGENTS.md, README.md, docs/decisions/0002-phase2b-reduced-schema-and-migration-contract.md, docs/integrations/supabase-smartpc.md, docs/logs/fase-02d-supabase-remoto.md y los módulos backend/app/functional existentes.

## Estado confirmado
El proyecto remoto SmartPC, ref owigqwbyubyjctvikxga, ya tiene el esquema privado smartpc y las 12 tablas cargadas: 111 productos (65 componentes y 46 periféricos), 179 imágenes y 938 valores técnicos. Se compararon todas las filas/columnas con el lote real validado.
No vuelvas a exportar, reinicializar, crear tablas ni cargar fixtures como catálogo.
RYA, ref rasudbiaxwyoojxxdutz, no debe recibir escrituras.

## Conexión
Configura tu MCP para owigqwbyubyjctvikxga y autentícate en tu entorno. La conexión MCP de Codex no representa una conexión del runtime de FastAPI.
El esquema privado se accede por SQLAlchemy/Psycopg. El rol NOLOGIN smartpc_catalog_reader tiene SELECT y políticas RLS en las 12 tablas; todavía falta provisionar un login backend que lo herede y configurar DATABASE_URL solo en backend/.env.
No uses postgres ni claves administrativas como credencial habitual. No expongas smartpc al navegador, no concedas privilegios a anon/authenticated y no pegues secretos en respuestas.
Si no hay una DATABASE_URL configurada, completa modelos/endpoints y pruebas locales con el paquete real existente; declara la integración remota pendiente sin simular que funciona. Revisa primero las capacidades ya conectadas y el entorno; no solicites secretos por chat.

## Implementación de esta fase
1. Inspecciona el código existente y los tipos reales del esquema. Reutiliza la arquitectura routers → services → repositories → models/integrations.
2. Define modelos SQLAlchemy con schema="smartpc", sin create_all ni DDL al arrancar.
3. Implementa API pública de lectura mediante FastAPI:
   - categorías y marcas;
   - listado paginado de productos activos;
   - búsqueda, filtro por categoría/marca/rango de precio y orden estable;
   - detalle por ID o slug, galería y ficha EAV pública;
   - filtros técnicos tipados donde estén disponibles.
   Ajusta nombres de rutas al estilo ya existente /api/v1/ y documenta contratos.
4. Usa Decimal en precios y validación de filtros. Evita N+1 con consultas en lote; no conviertas ordenamientos ni nombres de columnas de entrada libre en SQL.
5. Reutiliza el diccionario y procedencia funcional existente. Elimina notas internas y metadatos privados de todos los DTO públicos, no solo de las facetas.
6. Mantén POR_VERIFICAR en las fichas comerciales. La matriz chipset no certifica modelos ni BIOS. Una ficha incompleta no debe rellenarse con datos inventados.
7. Tras validar la API, implementa catálogo Angular con listado, filtros, detalle y galería sobre FastAPI. Usa el estilo de SmartPC existente; no aplicar reglas visuales de Canchero.
8. Maneja vacíos, errores y configuración ausente con estados claros. No uses productos ficticios como fallback.
9. No implementes carrito, pagos, pedidos ni inventario operativo. No amplíes esta fase al motor Prolog o a autenticación completa sin necesidad del flujo de lectura.
10. Ejecuta scripts/test.ps1 y pruebas apropiadas de API y UI. Prueba aislamiento de notas internas, paginación estable, filtros inválidos y datos incompletos. Comprueba el flujo Angular → FastAPI → BD cuando exista conexión real; distingue pruebas locales de esa comprobación.
11. Registra el trabajo en docs/logs/fase-03-catalogo.md y actualiza los estados de documentación.

## Cuidados
- La galería conserva URLs externas y 8 referencias al Storage de RYA; no se copiaron binarios. Informa enlaces no disponibles sin sustituirlos por imágenes que aparenten ser del producto.
- No ejecutar db push: las versiones remotas de migraciones y los nombres locales tienen el mapeo documentado; deben reconciliarse antes de introducir otro flujo de migración.
- No hacer commit/push ni desplegar como parte de este encargo.
- Usa pruebas con datos sintéticos únicamente dentro de tests, nunca como seeds de producción.
- Entrega archivos implementados, resultados de pruebas y límites verificables; no basta con otro plan.

