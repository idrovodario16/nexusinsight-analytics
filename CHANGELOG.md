# Cambios

## 2026-11-30 · Rango de paginación de PostgreSQL

- La consulta de operaciones rechaza con HTTP 422 los offsets mayores que el entero de 64 bits de PostgreSQL, antes de llamar al repositorio. Se conservan los offsets válidos y los valores por defecto de paginación.
- Dos regresiones fallaron antes de corregir. Pruebas de límites, precisión, restricciones existentes, OpenAPI y lectura del máximo con PostgreSQL restringido.
- README, contrato HTTP y hoja de ruta actualizados. No cambia el contrato compartido de eventos, la persistencia ni las dependencias; la interfaz conectada al backend sigue pendiente.

## 2026-11-25 · Booleanos en la versión de eventos

- La API rechaza `schema_version: true` con HTTP 422 en vez de convertirlo implícitamente en la versión `1`. Se valida el lote completo antes de llamar a la ingesta.
- Se mantiene la compatibilidad con los números `1` y `1.0`; el contrato compartido v1, la persistencia y las dependencias no cambian.
- Dos regresiones HTTP reproducidas antes de corregir y 12 casos de versiones válidas/inválidas. README, estrategia de pruebas y hoja de ruta actualizados; los requisitos funcionales y operativos pendientes conservan su estado.

## 2026-11-23 · Disponibilidad de PostgreSQL

- Nueva ruta pública GET /ready: consulta SELECT 1 con el pool existente y devuelve 200 si la base responde o 503 con mensaje genérico ante un error de base de datos.
- Respuestas sin caché, sin consultas a datos empresariales y con liberación de la conexión. /health conserva la señal de vida del proceso.
- Pruebas de fallo/recuperación, sanitización de errores, liberación de conexiones y PostgreSQL con rol restringido. OpenAPI, README y hoja de ruta actualizados; alertas, métricas del relay y recuperación de respaldos siguen pendientes.

## 2026-11-21 · Fechas con desplazamiento horario en la importación web

- Las demos admiten fechas UTC y offsets ISO 8601 en los tres campos temporales, conforme al contrato v1. Se conserva el texto original y la revisión más reciente.
- Pruebas de aceptación de offsets positivos/negativos, rechazo atómico de fechas inválidas y exportación/reimportación sin duplicados.
- Hoja de ruta revisada: los PRs anteriores ya están incorporados en main; siguen pendientes los requisitos funcionales y de operación documentados.

## 2026-11-20 · Fechas de eventos según el contrato v1

- Se rechazan fechas Unix numéricas o cadenas numéricas en `occurred_at`, `created_at` y `updated_at`, antes de invocar al repositorio. El lote completo devuelve 422.
- Se conservan las fechas ISO 8601 con zona horaria y los objetos datetime usados al leer PostgreSQL. La validación se ajusta al contrato v1 ya documentado; no requiere migración de esquema ni modifica registros existentes.
- Regresiones HTTP reproducidas antes de la corrección, pruebas de compatibilidad interna y hoja de ruta revisada con estados y criterios verificables.

## 2026-11-19 · Revalidación de dependencias

- GitHub retiró el aviso GHSA-fc5q-39xc-vjpf el 18/11: https://github.com/advisories/GHSA-fc5q-39xc-vjpf.
- npm audit web devuelve cero alertas en ambos productos en la revisión del 19/11. No se cambiaron paquetes ni locks por este aviso. El resultado no certifica la seguridad general del sistema.

## 2026-11-18 · Identidad de operaciones importadas

- La importación JSON normaliza los UUID antes de comparar empresas y fusionar revisiones. El mismo identificador en mayúsculas/minúsculas ya no duplica operaciones ni indicadores.
- En cada importación se reconcilian también las filas existentes, conservando la revisión mayor y sin modificar los datos de entrada. Un lote inválido sigue rechazándose completo.
- Regresiones reproducidas antes de corregir y hoja de ruta actualizada. Pendiente: alerta de seguridad en dependencias de desarrollo detectada por npm audit.

## 2026-11-17 · Fase 2

- RLS en tablas empresariales, contexto transaccional y roles de ejecución mínimos.
- Comprobación opcional al arranque para rechazar roles privilegiados o esquemas sin protección.
- Pruebas con rol restringido y conexiones reutilizadas; despliegue separado de migraciones.

## 2026-11-17 · Fase 1

- Autorización de integración extraída a un módulo con credenciales SHA-256 por empresa.
- Permisos read/write, rechazo de configuración ambigua y compatibilidad con API_KEY.
- Pruebas de aislamiento, permisos y configuración; instrucciones para Docker y relay.
- Inbox con deduplicación por empresa y migraciones registradas transaccionalmente.
