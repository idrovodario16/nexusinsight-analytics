# Recuperación de NexusInsight

## Alcance comprobado

La prueba `api/tests/test_backup_restore.py` propone un ensayo de copia lógica y recuperación en CI con PostgreSQL 16. Crea dos bases desechables nuevas en el servicio de CI, migra la primera e ingresa seis eventos ficticios de dos empresas con los mismos identificadores y revisiones 1, 3 y 2. No copia ni restaura la base indicada en `DATABASE_URL`: esa conexión se utiliza únicamente para crear y retirar las bases del ensayo.

El ensayo usa `pg_dump --format=custom` y `pg_restore --exit-on-error --no-owner --no-acl` del mismo contenedor PostgreSQL 16. Compara todas las filas de inbox, hechos y ledger de migraciones antes/después; repite el migrador sin cambiar las filas, reprovisiona los permisos y verifica RLS con `nexus_insight_runtime`. Cada empresa conserva su valor y revisión 3; reenviar el evento no duplica filas; una empresa ajena y las consultas sin contexto no ven datos.

Se ejecuta en CI con `RUN_BACKUP_RESTORE=1` y `PG_CONTAINER` apuntando al servicio desechable. Requiere Docker, permiso de crear bases y credenciales administrativas de prueba. Sin esa opción la omisión es explícita. No habilitar este ensayo contra infraestructura de producción. El archivo temporal se elimina al finalizar el entorno de CI y no se publica como artefacto.

## Procedimiento para un ensayo autorizado con una copia real

1. Registrar origen, versión PostgreSQL, tamaño y responsable. Usar una cuenta de respaldo que pueda leer todas las empresas: el rol runtime sujeto a RLS no sirve para una copia completa. Los roles de administración y las claves de integración se gestionan por separado de los datos.
2. Crear una copia en formato custom con `pg_dump`, utilizando cliente compatible con el servidor. Guardarla cifrada fuera del servidor de origen, con permisos limitados, retención definida y comprobación de integridad. No incluir credenciales en argumentos, registros ni repositorio; usar un archivo de servicio/password protegido.
3. Preparar un servidor aislado de igual versión, sin relay ni tráfico de usuarios. Crear una base vacía con un nombre nuevo. Restaurar con `pg_restore --exit-on-error --no-owner --no-acl`; ante cualquier error, no habilitar tráfico ni declarar recuperación exitosa. No utilizar `--clean` sobre una base existente.
4. Ejecutar el migrador contra la base recuperada y provisionar propietario y rol runtime mediante `api/runtime-role.sql`. La restauración sin ACL requiere este paso. Probar `REQUIRE_DATABASE_ISOLATION=1`, consultas de empresas distintas, revisiones, inbox idempotente y métricas conocidas. Comparar recuentos e integridad con un manifiesto obtenido junto con la copia.
5. Medir antigüedad de la copia (pérdida potencial/RPO) y tiempo de recuperación hasta superar todas las comprobaciones (RTO). Registrar resultados y evidencia sin datos sensibles. Cualquier cambio de destino de la aplicación requiere una decisión explícita posterior.

## Criterios y límites

El ensayo de CI termina cuando copia/restauración, igualdad de datos, ledger, revisión mayor, reintentos y aislamiento aprueban. El tiempo impreso corresponde solo al pequeño ensayo sintético desde el inicio de la copia hasta la última comprobación; no acredita RTO de producción.

Siguen pendientes almacenamiento externo cifrado, automatización y retención, alerta por copias fallidas, recuperación en un servidor independiente con roles propios, permisos reales, RPO/RTO acordados y mediciones con un volumen representativo. No hay copias programadas ni recuperación de producción certificada. NexusCore necesita su propio ensayo y procedimiento; ninguna base depende de la otra para recuperarse.
