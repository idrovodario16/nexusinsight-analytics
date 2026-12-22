# Notación de números enteros en eventos v1

El esquema compartido ya declara `amount_cents` y `revision` como `integer`. Según la [referencia de JSON Schema](https://json-schema.org/understanding-json-schema/reference/numeric), un número con parte fraccionaria nula conserva ese tipo aunque se escriba `1.0`. La API de Insight usaba int estricto de Python/Pydantic y rechazaba esas representaciones con 422, mientras el modelo web las aceptaba.

La corrección permite que Pydantic convierta números integrales en int, después de exigir que la entrada sea un número y excluir explícitamente booleanos. No convierte texto numérico ni redondea fracciones. Por ejemplo, `1000.0` y `1e3` se normalizan a `1000`; `2e0` a `2`. Siguen vigentes monto entre 0 y 1000000000 y revisión mínima 1.

No cambia JSON Schema, OpenAPI documentado, migraciones ni contrato v1: corrige la implementación del contrato existente. El parser JSON y su precisión no cambian. Tampoco amplía la capacidad PostgreSQL de revisión; el [desbordamiento de almacenamiento](event-storage-limits.md) conserva su respuesta 422 y rollback.

## Criterios verificables

- Cinco formas integrales válidas devuelven HTTP 200 y llegan al modelo como int.
- Booleanos, cadenas, null, fracciones, negativos y límites inválidos devuelven 422 sin llamar a la ingesta del lote.
- OpenAPI mantiene tipo integer y límites anteriores; la demo mantiene compatibilidad y reimportación.
- PostgreSQL restringido confirma que la representación equivalente de un evento es un duplicado, una revisión mayor avanza el hecho y una atrasada no lo degrada. Otra empresa permanece intacta y un lote con parte inválida no escribe.
- Las pruebas, build y CI pasan; incorporación revisada.

La integración utiliza dos empresas y eventos ficticios de la prueba y limpia exclusivamente esos datos. Sin PostgreSQL queda omitida explícitamente. Core y los PRs pendientes conservan sus ramas independientes.
