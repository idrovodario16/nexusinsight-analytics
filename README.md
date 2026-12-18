# NexusInsight

MVP de análisis descriptivo de operaciones. Importa eventos, calcula indicadores y exporta resultados, con control de duplicados y revisiones.

**Stack:** React y JavaScript en la demo; Python/FastAPI, PostgreSQL y SQL en la API.

La API informa con HTTP 422 los desbordamientos numéricos al persistir eventos y revierte el lote completo. El rango de revisión almacenado sigue limitado; [alcance y criterios](docs/event-storage-limits.md).

**Estado:** demo autónoma con localStorage y API separada. La interfaz todavía no consume la API. No incluye analítica predictiva.

En la API, reutilizar una identidad de evento con otro contenido devuelve HTTP 409 y revierte el lote; los reenvíos equivalentes conservan su deduplicación. Ver [identidad de reintentos y criterios](docs/event-identity.md).

La propuesta de [ensayo de copia y restauración](docs/backup-restore.md) verifica datos y aislamiento en bases desechables de CI. La recuperación operativa y los objetivos RPO/RTO siguen pendientes.

[Demo web](https://idrovodario16.github.io/nexusinsight-analytics/)

## Qué puedes probar

1. Explora los indicadores de 24 operaciones ficticias de logística, comercio y servicios.
2. Filtra por sector, estado, mes o título; los indicadores se recalculan con los mismos filtros.
3. Importa un archivo JSON de eventos de NexusCore o usa [la muestra](examples/operations.events.json).
4. Reimporta el mismo archivo: las operaciones no se duplican. Una revisión antigua no sobrescribe una nueva.
5. Exporta el conjunto filtrado a CSV y restaura la muestra cuando quieras.

La exportación CSV añade un apóstrofo a celdas que comienzan con `=`, `+`, `-`, `@`, tabulación, CR, LF o sus variantes de ancho completo `＝`, `＋`, `－`, `＠`. Mantiene comillas escapadas y no cambia los datos originales ni el JSON. Es una protección de exportación con [límites según la aplicación de hojas de cálculo](docs/csv-export.md), no una garantía para cualquier programa o posterior guardado del archivo.

El filtro de mes usa la fecha de creación en **UTC**, igual que la fecha mostrada en la tabla. Por ejemplo, `2026-12-01T00:30:00+02:00` pertenece a noviembre de 2026 en UTC. El texto original se conserva al importar y exportar; no se convierte el almacenamiento a otra zona horaria.

La barra lateral incluye el enlace al otro producto y una vista que explica la integración. La muestra usa **Atlas Demo Group**, una organización inventada; no procede de clientes ni sistemas reales.

## Demo web frente a backend

| Capacidad | Web pública / React | API local / FastAPI + PostgreSQL |
| --- | --- | --- |
| Datos | Ficticios; localStorage del navegador | Persistentes en su propia base |
| Ingesta | Importación manual de eventos JSON | POST transaccional, inbox y revisión monotónica |
| Acceso | Sin inicio de sesión; demostración pública | Bearer API key y organización autorizada |
| Integración | Descargar/subir JSON entre demos | Relay HTTP con checkpoint y reintentos |
| Interfaz conectada a API | **No implementada en este MVP** | API utilizable con HTTP y scripts |

**Sites y GitHub Pages sirven aquí solo el frontend.** No ejecuta Python, PostgreSQL ni procesos de integración. Las claves nunca se introducen en la demo ni se incluyen en el código del frontend. La demo es una experiencia funcional autónoma; el backend es un servicio separado que debes ejecutar para probar sus rutas reales.

## Cómo se complementan

**NexusCore produce y administra las operaciones. NexusInsight recibe sus instantáneas y calcula indicadores.** No comparten base de datos ni requieren desplegarse juntos.

```mermaid
flowchart LR
 C[NexusCore / operaciones] --> O[(PostgreSQL Core + outbox)]
 O --> R[Relay HTTP / contrato v1]
 R --> I[NexusInsight / ingestión]
 I --> D[(PostgreSQL Insight / inbox + facts)]
 D --> M[Indicadores]
```

En el navegador, el usuario transporta el mismo contrato como archivo JSON. En servidores, el relay de [nexus-architecture](https://github.com/idrovodario16/nexus-architecture/tree/main/scripts) lee la outbox y confirma su cursor después de una transacción exitosa en Insight. Cada registro tiene una revisión creciente; el consumidor usa inbox para deduplicar eventos y un UPSERT condicional para evitar degradar el estado.

**Uso independiente:** importa eventos de otra fuente que implemente el contrato v1, o carga la muestra con el script seed; no se necesita NexusCore.

## Ejecutar solo la demo

Requisitos: **Node.js 22.12+** (Node 24 también es compatible) y npm.

```bash
git clone https://github.com/idrovodario16/nexusinsight-analytics.git
cd nexusinsight-analytics
npm ci
npm run dev -- --port 5174
```

Abre http://localhost:5174. Para producir archivos estáticos: `npm run build`. `npm run preview` sirve la compilación; `dist/` es el resultado. Vite usa rutas relativas, compatibles con el subdirectorio del repositorio en Pages.

## Ejecutar backend, base y demo con Docker

Requisitos: Docker Engine/Desktop activo y Docker Compose v2.

```bash
cp .env.example .env
docker compose up --build -d
docker compose exec api python seed.py
```

En PowerShell, usa `Copy-Item .env.example .env`. Las variables de ejemplo son **valores ficticios exclusivos para desarrollo local**. Cambia las claves y contraseñas antes de desplegar. Los puertos se vinculan a 127.0.0.1 para no exponer el entorno local a la red.

| Servicio | Dirección |
| --- | --- |
| Demo estática | http://localhost:8081 |
| API / salud | http://localhost:8000/health |
| PostgreSQL | localhost:5434 |
| OpenAPI interactivo | http://localhost:8000/docs |

La migración inicial se aplica antes de arrancar la API. Seed es explícito e idempotente; no necesita el otro proyecto. `docker compose down` detiene los servicios sin borrar los datos. **No uses `down -v` si quieres conservarlos.**

### API sin Docker

Con PostgreSQL 16 disponible, exporta las variables de `.env` en tu shell (o usa el cargador de variables de tu entorno); estos comandos no cargan ese archivo automáticamente.

```bash
cd api
python -m venv .venv
# Activa .venv según tu sistema operativo
python -m pip install -r requirements.txt
python migrate.py
python seed.py
uvicorn app.main:create_app --factory --port 8000
```

### Probar una ruta real

```bash
curl http://localhost:8000/v1/metrics \
  -H "Authorization: Bearer $API_KEY" \
  -H "X-Organization-ID: $ORGANIZATION_ID"
```

En PowerShell usa `curl.exe` y las variables `$env:API_KEY`, `$env:ORGANIZATION_ID`. Consulta el [contrato OpenAPI](docs/openapi.json) para cuerpos y respuestas. En modo anterior la API acepta una organización por instancia; el registro opcional de credenciales permite varias empresas con permisos independientes (ver fase 1). No hay un proveedor de identidad, gestión de usuarios ni RBAC de producción implementados aún.

## Arquitectura y archivos

```text
src/                     React, modelo de demo y muestra
api/app/domain.py        Contratos y cálculos puros
api/app/repository.py    PostgreSQL: inbox, facts y SQL analítico
api/app/main.py          Rutas HTTP y autorización
api/db/                  Esquema SQL inicial
api/tests/               Pruebas HTTP, dominio y PostgreSQL
```

Ambos incluyen `contracts/`, `examples/`, `docs/`, Dockerfiles y CI. Se empieza con **monolitos modulares**, uno por producto, para mantener reglas y transacciones claras. No se presentan como una red de microservicios ya implementada; las fronteras permiten extraer servicios cuando haya necesidad demostrada.

## Indicadores y reglas

- Sectores: logística (`logistics`), comercio (`retail`) y servicios (`services`). Son configuraciones de ejemplo del mismo modelo operativo.
- Monto: entero en centavos USD, entre 0 y 1.000.000.000 centavos; no se mezclan monedas.
- Valor completado: suma de montos con estado `completed`. **No equivale a ingresos contables, beneficio ni facturación.**
- Tasa de finalización: completadas / total × 100; con cero registros devuelve 0.
- Estados terminales: `completed` y `cancelled`. No se pueden reabrir en Core.
- Revisionado: inicia en 1; cada cambio de estado aumenta la revisión en la misma transacción que su evento.
- Importación JSON: los UUID se normalizan a minúsculas antes de comparar empresas y operaciones. Un reenvío que cambia solo la capitalización conserva una única fila y la revisión mayor. En la siguiente importación también se reconcilian duplicados equivalentes existentes en el navegador, sin modificar los datos originales; los lotes inválidos se rechazan completos.
- Versión de eventos JSON: `schema_version` requiere el número `1` (también `1.0`, equivalente según el esquema). Los booleanos `true`/`false`, el texto `"1"`, `null` y otras versiones devuelven 422; se rechaza el lote completo antes de llamar a la ingesta, aunque incluya eventos válidos.
- Fechas en eventos JSON: `occurred_at`, `created_at` y `updated_at` requieren texto ISO 8601 con fecha/hora separadas por `T` y zona horaria, por ejemplo `2026-11-20T09:00:00Z` o `2026-11-20T09:00:00-05:00`. Números Unix y cadenas numéricas devuelven 422 y se rechaza el lote completo antes de enviarlo al repositorio.
- Fechas en la importación web: se admite UTC (`Z`) y desplazamientos como `-05:00` o `+05:30` en `occurred_at`, `created_at` y `updated_at`. Se conserva el texto de la fecha; las entradas sin zona horaria, numéricas o inválidas se rechazan como lote completo.
- El esquema usa UUID, fechas ISO 8601 con zona horaria y contrato versionado. No hay borrado físico de operaciones en la API.

## Salud y disponibilidad de la API

- `GET /health` indica que el proceso está vivo y conserva su respuesta actual aunque PostgreSQL no esté disponible.
- `GET /ready` ejecuta `SELECT 1` mediante el pool de PostgreSQL. Devuelve 200 con `{"status":"ready","service":"nexusinsight","version":"0.1.0"}` si responde, o 503 con `{"detail":"Database unavailable"}` ante un error de base de datos.
- La señal de disponibilidad es pública, no requiere credencial ni organización y devuelve `Cache-Control: no-store` tanto con éxito como con error. No consulta tablas empresariales y libera la conexión al terminar.
- Para monitoreo local: `http://localhost:8000/ready`. Un monitor externo debe apuntar al origen de la API, no al alojamiento estático de la demo.
- Esta señal comprueba conectividad. La validación de migraciones, la disponibilidad de datos de negocio, el estado del relay, las alertas y los tiempos máximos de respuesta requieren verificaciones adicionales.

## Pruebas y CI

La consulta `GET /v1/operations` acepta `offset` entre 0 y `9223372036854775807`, el máximo del entero de 64 bits de PostgreSQL. Un valor superior devuelve HTTP 422 antes de consultar el repositorio. Conserva `offset=0` y `limit=100` por defecto; `limit` admite de 1 a 1000. El máximo permitido devuelve una página vacía cuando no hay filas en esa posición. Los permisos y filtros por empresa siguen aplicándose.

```bash
npm ci
npm test
npm run build
```

Para Python: `cd api`, `python -m pip install -r requirements.txt`, `python -m pytest -q`. Las pruebas de integración requieren PostgreSQL y `RUN_INTEGRATION=1`, junto con las variables de conexión y acceso. Sin ese indicador se omiten explícitamente; no se simula una validación real de PostgreSQL. CI levanta PostgreSQL 16 y ejecuta esas pruebas. Ver [estrategia y criterios](docs/testing.md).

La demo principal se publica en **GitHub Pages** mediante `.github/workflows/pages.yml` al actualizar `main`. El flujo ejecuta pruebas y compila React antes de desplegar `dist/`. GitHub Pages aloja solo el frontend; las APIs y PostgreSQL se ejecutan por separado. Las versiones previas de Sites son alojamientos independientes y no se actualizan con este flujo. El historial de Actions muestra el estado real de cada publicación.

## Alcance y evolución

Este MVP permite demostrar una solución completa en su flujo principal, con límites explícitos. No está listo para manejar datos sensibles ni operar como SaaS productivo. Ver [requisitos y backlog](docs/requirements.md), [arquitectura](docs/architecture.md) y [seguridad](SECURITY.md).

Siguientes etapas: interfaz conectada a API, identidad OIDC/RBAC, múltiples organizaciones por despliegue con pruebas de aislamiento, auditoría de actor y cambios, formularios configurables, métricas temporales avanzadas, broker de mensajes y observabilidad distribuida. La analítica predictiva no está implementada.

Autor: **Darío Idrovo** · Licencia [MIT](LICENSE).

Consulta [cómo se publicaron las demos](docs/deployment.md), sus límites y cómo actualizar el alojamiento.


## Integración

Consulta [Nexus Architecture](https://github.com/idrovodario16/nexus-architecture) para el recorrido de exportación/importación JSON y la ejecución del relay HTTP. Las demos no se sincronizan automáticamente.

## Fase 1 · acceso multiempresa de integración

La API v1 admite credenciales por empresa con permisos explícitos read/write y conserva el modo anterior de una empresa. Ver [configuración, revisión de arquitectura, migración y límites](docs/phase1-tenant-access.md). Core e Insight siguen siendo productos independientes; esta fase no incorpora identidad SaaS de producción.

## Fase 2 · aislamiento en PostgreSQL

Las tablas empresariales incorporan RLS y contexto de empresa por transacción. El modo REQUIRE_DATABASE_ISOLATION=1 exige una cuenta restringida y migraciones aplicadas. Consulta [despliegue, alcance y pruebas](docs/phase2-database-isolation.md); la cuenta administradora del Compose de desarrollo no aplica esta barrera.
