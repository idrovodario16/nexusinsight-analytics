# Requisitos, alcance y backlog

## Objetivo y actores
Demostrar competencias de análisis de datos, ingestión, SQL y backend Python en una solución multisectorial. Actores: visitante de portafolio, operador demo, analista e integrador técnico. La API admite credenciales por empresa con permisos read/write y RLS con una cuenta restringida. La demo web permanece separada de la API. Cada producto conserva su propia base y puede funcionar de forma independiente.

## Requisitos funcionales implementados
| ID | Requisito | Criterio de aceptación |
| --- | --- | --- |
| RF01 | Muestra autónoma | Abre sin el otro producto y muestra 24 operaciones ficticias |
| RF02 | Ingesta de eventos | Rechaza contrato o tenant inválido antes de escribir |
| RF03 | Última revisión | Un evento repetido no duplica; una revisión vieja no degrada |
| RF04 | Filtrado y métricas demo | Sector, estado, mes y texto recalculan resultados |
| RF05 | Interoperabilidad | JSON v1 válido transporta instantáneas entre productos |
| RF06 | Persistencia y autonomía API | PostgreSQL propio; arranca sin el otro producto |

## No funcionales
Validación de entradas; secretos fuera del frontend; queries parametrizadas; límites de lotes; control de organización; código separado por responsabilidad; pruebas automatizadas y build reproducible con locks; diseño responsive y etiquetas accesibles. No se han certificado un SLA, carga máxima, WCAG completa ni rendimiento de producción.

## Hoja de ruta verificable

Revisión: 2026-11-30. Las fases 1/2 están incorporadas en main ([PR #1](https://github.com/idrovodario16/nexusinsight-analytics/pull/1) y [PR #2](https://github.com/idrovodario16/nexusinsight-analytics/pull/2)), con CI aprobada. Las filas parciales no anuncian sus criterios pendientes como terminados. Una prueba omitida no satisface el criterio correspondiente.

| Prioridad | Historia | Estado observado | Terminado cuando… |
| --- | --- | --- | --- |
| P0 | Notación de enteros del contrato JSON | Corrección propuesta el 2026-12-22 | Monto y revisión aceptan números JSON integrales como 1000.0/2e0, normalizados a int; booleanos, texto y fracciones rechazados sin ingerir el lote; límites y OpenAPI conservados; pruebas HTTP, compatibilidad web, reintentos equivalentes, revisión mayor/atrasada e independencia de otra empresa con PostgreSQL restringido, build y CI aprobados e incorporación revisada. [Alcance](integer-notation.md) |
| P0 | Desbordamiento numérico de ingestión | Corrección propuesta el 2026-12-10; rango de almacenamiento limitado | SQLSTATE 22003 en POST events devuelve 422 genérico/no-store con rollback de todo el lote; máximo actual, revisiones atrasadas, aislamiento y solicitud posterior válida probados con PostgreSQL restringido; otros fallos no se reclasifican; CI aprobada e incorporación revisada. Ampliar el rango requiere otra entrega. [Criterios](event-storage-limits.md) |
| P0 | Meses coherentes con fechas UTC en la demo | Corrección propuesta el 2026-12-15 | Selector y filtro usan el mes UTC de creación, igual que la tabla; límites de mes/año, offsets positivos/negativos, instantes equivalentes, indicadores y conservación del texto en JSON/CSV probados; pruebas, build y CI aprobados e incorporación revisada. No incorpora zona configurable por empresa ni filtros temporales en la API |
| P0 | Rango de paginación API | Corrección propuesta en esta rama | Offset mayor que 9223372036854775807 devuelve 422 sin consultar; 0/1/máximo y límites previos mantienen compatibilidad; OpenAPI coincide, lectura del máximo con PostgreSQL restringido y CI aprobados; incorporación revisada |
| P0 | Tipo de versión de eventos | Incorporado en Insight PR #7; CI aprobada | Booleanos, texto, null y otras versiones devuelven 422 sin llamar a la ingesta del lote; los números 1 y 1.0 siguen aceptados; regresiones HTTP, CI aprobada e incorporación revisada |
| P1 | Disponibilidad de PostgreSQL | Incorporado en Insight PR #6; CI aprobada | Pruebas verifican 200/503, ausencia de detalles sensibles, no-cache, recuperación y liberación de conexiones; CI comprueba SELECT 1 con rol restringido |
| P0 | Fechas con zona horaria en demos | Insight PR #5 y Core PR #6 incorporados; CI aprobada | UTC y offsets positivos/negativos se importan en los tres campos sin cambiar el texto; exportar/reimportar conserva revisión y unicidad; fechas sin zona o inválidas se rechazan sin modificar el estado; pruebas y build aprobados |
| P0 | Fechas del contrato v1 | Incorporado en PR #4; CI aprobada | Los tres campos temporales rechazan enteros, decimales y texto numérico con 422 sin invocar ingesta; ISO con zona horaria y lectura datetime de PostgreSQL conservan compatibilidad; CI con PostgreSQL aprobada |
| P0 | Identidad de operaciones importadas | Incorporado en Insight PR #3 y Core PR #4; CI aprobada | UUID equivalentes no duplican filas ni métricas, se conserva la revisión mayor, empresas distintas siguen separadas y un lote inválido no modifica el estado; pruebas web y compilación aprobadas |
| P0 | Dependencias de desarrollo | Revisión 19/11: aviso GHSA-fc5q-39xc-vjpf retirado el 18/11; npm audit web sin alertas, sin cambiar paquetes | Revalidar avisos vigentes y compatibilidad antes de actualizar; conservar locks reproducibles y pruebas/build aprobados |
| P0 | Administración de empresas y usuarios | Credenciales de integración configurables; sin administración de usuarios en Insight | Gestión de credenciales y permisos por empresa con revocación probada; identidad de usuarios integrada sin acceso directo a la base de Core |
| P0 | Insight conectado al backend | Demo e ingestión API disponibles; interfaz conectada pendiente | Modos demo/API explícitos, paginación y errores visibles, E2E de consulta e ingestión contra la API de Insight |
| P0 | Identidad OIDC y RBAC | Pendiente | Operador/analista/admin autorizados por claims y tenant; pruebas de expiración y revocación aprobadas |
| P0 | Aislamiento PostgreSQL | Incorporado; RLS y credenciales por empresa | CI valida con rol restringido lecturas/escrituras cruzadas, reutilización de conexiones y rollback |
| P0 | Auditoría de actor | Inbox conserva eventos; auditoría de usuario pendiente | Ingestiones y cambios de configuración persisten actor, fecha y trazabilidad, con pruebas de cobertura y permisos |
| P1 | Módulos configurables | Pendiente | Configuración persistente por empresa; módulos deshabilitados bloqueados también en API y probados por rol |
| P1 | Configuración multisectorial | Tres sectores fijos de ejemplo | Plantillas versionadas por empresa, validación en API y migración probada sin duplicar lógica de negocio |
| P1 | Sincronización de eventos comerciales | Ingestión de operaciones y relay externo; cobertura comercial parcial | Prueba Core → Insight de venta, cobro y cancelación con reintentos, duplicados y revisiones fuera de orden, manteniendo inicio independiente |
| P1 | Copias de seguridad | Ensayo sintético Insight propuesto el 2026-12-03; recuperación operativa pendiente | CI restaura copia lógica con igualdad de inbox/hechos/ledger, revisión mayor, reintentos y RLS verificados; incorporación revisada. Para completar recuperación operativa: almacenamiento/retención, servidor independiente, volumen representativo y RPO/RTO medidos; Core requiere ensayo propio. [Procedimiento y límites](backup-restore.md) |
| P1 | Monitoreo del relay y servicios | Salud y disponibilidad de base incorporadas; alertas y métricas pendientes | Pruebas verifican métricas de lag, fallos, reintentos, alertas y cola de errores |
| P1 | Importación CSV analítica | Pendiente | Mapeo de columnas, validación y reporte de errores probados |
| P2 | Análisis temporal y anomalías | Pendiente | Métricas explicables verificadas contra datasets conocidos |
| P2 | Extracción de microservicios | Pendiente de necesidad demostrada | Decisión soportada por carga o autonomía de equipos |
| P0 | Identidad de reintentos API | Corrección propuesta el 2026-12-09 | Identidad reutilizada con otro contenido devuelve 409 y revierte todo el lote; equivalencias normalizadas, revisión mayor, eventos atrasados, concurrencia y separación por empresa probadas con PostgreSQL restringido; CI aprobada e incorporación revisada. [Criterios](event-identity.md) |
| P0 | Caché de integración por empresa | Corrección propuesta el 2026-12-07 | Éxitos y errores controlados v1 incluyen no-store; lecturas sucesivas, denegaciones, validación y rutas inexistentes probadas; health/ready conservan su política; CI aprobada e incorporación revisada. [Alcance](api-cache-policy.md) |

El sistema no está completo: siguen pendientes requisitos funcionales y validaciones de seguridad, recuperación, carga y accesibilidad integral.
