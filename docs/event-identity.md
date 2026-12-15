# Identidad de reintentos en la API

La API de Insight deduplica transporte por `(organization_id, event_id)`. Hasta esta corrección propuesta, encontrar esa identidad en inbox siempre se contaba como duplicado, aunque el contenido fuera distinto. Eso podía ocultar un error del productor y descartar una actualización sin avisarle.

## Comportamiento propuesto

Un reenvío equivalente conserva HTTP 200 y aumenta `duplicate_events` sin escribir otra fila. Si la misma empresa reutiliza un `event_id` con contenido distinto, `POST /v1/events` devuelve HTTP 409 con `detail: Event identifier already used with different content`, sin devolver el evento almacenado. La transacción revierte el lote completo, incluidas operaciones nuevas y revisiones actualizadas antes de detectar el conflicto. La respuesta conserva `Cache-Control: no-store`.

La comparación usa el modelo validado del evento guardado en inbox, no el estado actual de la operación. Por eso reenviar un evento anterior no entra en conflicto solo porque facts ya tenga una revisión mayor. Se mantiene la normalización existente: UUID equivalentes, orden de claves JSON, espacios de título que ya recorta el modelo, versión numérica 1/1.0 e instantes representados con UTC u otro desplazamiento equivalente siguen contando como el mismo evento. No se exige identidad de los bytes JSON.

Una revisión nueva se envía con un identificador de evento nuevo. La regla de revisión mayor y los eventos atrasados con identidades nuevas mantienen su comportamiento. Dos empresas pueden usar el mismo `event_id` con contenidos diferentes sin interferirse; las credenciales y RLS siguen limitando cada solicitud a su empresa.

## Recuperación del integrador

Ante 409, no dar por recibido el lote ni reintentarlo indefinidamente sin examinar su origen. Si era un reenvío, recuperar el evento original estable. Si representa un evento nuevo, corregir el productor para asignarle una identidad nueva y reenviar el lote consistente. No cambiar identificadores solo para eludir un error desconocido. No se corrigen ni borran automáticamente eventos históricos.

## Criterios y límites

`api/tests/test_event_identity.py` verifica HTTP 409 genérico después de autorización y sin detalles internos; seis variantes de contenido distinto con rollback de altas y revisiones; conflictos dentro de un lote nuevo; reenvíos equivalentes, revisiones fuera de orden y reenvío de un evento antiguo; identidad compartida entre empresas; y dos escrituras concurrentes con un único ganador. Las nueve integraciones requieren PostgreSQL con rol restringido; localmente se omiten de forma explícita si falta el entorno.

Se requieren CI aprobada e incorporación revisada. No cambian esquemas/fixtures del evento v1, tablas, migraciones ni dependencias con Core: se valida la coherencia de una identidad ya recibida y se precisa el 409 de la API de Insight. La demo web conserva su importación por revisión y no mantiene inbox persistente. La interfaz conectada y la sincronización comercial completa siguen pendientes.
