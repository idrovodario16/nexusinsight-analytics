# Desbordamiento numérico durante la ingestión

La revisión del evento v1 admite enteros positivos sin un máximo declarado en el JSON Schema compartido. El almacenamiento actual de Insight usa `integer` de PostgreSQL para `operation_facts.revision`: su máximo es 2147483647. Una revisión mayor puede superar la validación del evento y fallar después al persistir. Antes, ese fallo terminaba en HTTP 500.

## Corrección propuesta

La API convierte únicamente el error de datos SQLSTATE `22003` de `POST /v1/events` en HTTP 422 con `detail: Event exceeds supported storage range`. La respuesta no contiene SQL, parámetros, nombres de tablas ni detalles del controlador; conserva `Cache-Control: no-store`.

La excepción llega al transporte después de que el repositorio haya revertido su transacción. No se confirma ninguna parte del lote, aunque antes del desbordamiento se hubieran insertado eventos nuevos o actualizado una operación existente. Una solicitud válida posterior puede utilizar normalmente la conexión y el bloqueo por empresa.

Otros errores de datos, fallos de conexión y errores en lecturas no se convierten en entradas inválidas: mantienen su tratamiento como fallos de servidor. Se identifica la causa por SQLSTATE, no por textos de error que puedan variar por idioma.

## Compatibilidad y límites pendientes

La revisión 2147483647 sigue siendo almacenable y las revisiones anteriores no degradan facts. No se cambia el tipo de columna, el esquema/fixture del evento v1, la normalización, las credenciales ni la API de Core. Esta corrección hace explícito el límite operativo existente; no hace persistible todo entero admitido por el esquema compartido.

Ante este 422, el integrador no debe dar por recibido el lote ni repetirlo indefinidamente sin corregir la causa. Debe revisar el productor y la capacidad de almacenamiento; no recortar ni reiniciar revisiones para eludir el error. Admitir revisiones mayores requiere diseñar y validar una ampliación de almacenamiento por separado. No se migran ni corrigen datos automáticamente.

## Criterios verificables

`api/tests/test_event_storage_limits.py` contiene seis comprobaciones HTTP sin base: 422 genérico/no-store después de autorización, otros códigos y tipos de error sin reclasificación, y desbordamientos de lecturas que conservan HTTP 500. La nueva regresión de HTTP 422 falló antes de la corrección.

Tres integraciones con PostgreSQL y rol restringido verifican 2147483648 y un entero de 101 dígitos, rollback de altas/revisiones/inbox, conservación de otra empresa y una solicitud posterior válida; además comprueban el máximo actual y una revisión atrasada. Sin el entorno de base se omiten explícitamente. El cierre de esta entrega requiere CI aprobada e incorporación revisada; siguen pendientes la ampliación del rango, la interfaz conectada y la sincronización comercial completa.

Referencias: [tipos numéricos PostgreSQL 16](https://www.postgresql.org/docs/16/datatype-numeric.html) y [códigos SQLSTATE](https://www.postgresql.org/docs/16/errcodes-appendix.html).
