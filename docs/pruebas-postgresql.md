# Validación con PostgreSQL real

Fecha local: 19 de noviembre de 2026. Rama local: `codex/calificaciones-reinaldo`. No se publicó código ni se integró a ramas remotas.

## Instalación

Se instalaron los binarios oficiales de PostgreSQL **17.12**, distribución EDB para Windows x64, en `%LOCALAPPDATA%/Programs/PostgreSQL-17.12/pgsql`.

Origen: https://get.enterprisedb.com/postgresql/postgresql-17.12-1-windows-x64-binaries.zip, enlazado por la página oficial de binarios de EDB. La versión se confirmó mediante `postgres.exe --version`.

El clúster y las claves están en `%LOCALAPPDATA%/nuam-postgresql17`, fuera del repositorio. La carpeta tiene herencia de permisos desactivada y acceso concedido al usuario de Windows y a SYSTEM. Se utiliza SCRAM-SHA-256 y el servidor escucha exclusivamente en `127.0.0.1:5432`. No se instala un servicio ni se requiere una cuenta administradora de Windows. `scripts/postgres_local.ps1` inicia el servidor y configura las variables del proceso actual al abrir una sesión nueva.

Roles separados:

| Rol | Uso y privilegios |
| --- | --- |
| nuam_admin | Administración privada del clúster; no lo usa Django |
| nuam_owner | Dueño de la base y migraciones; puede crear la base temporal de pruebas; no es superusuario ni crea roles |
| nuam_app | Ejecución de Django; sin superusuario, CREATEDB, CREATEROLE, propiedad de tablas ni permiso de TRUNCATE |

Se aplicaron los permisos de tablas y secuencias de la base `nuam`. Los logs permiten SELECT/INSERT al rol de ejecución, y rechazan UPDATE/DELETE/TRUNCATE. Los triggers de inmutabilidad también rechazan UPDATE/DELETE cuando se intenta hacerlo con el propietario.

## Resultados

Comandos ejecutados con `scripts/postgres_local.ps1 -Pruebas`:

```powershell
python manage.py migrate --noinput
python -m pytest -q --reuse-db --junitxml=artifacts/postgresql-pytest.xml
python manage.py check --database default
python manage.py makemigrations --check --dry-run
```

Resultado final: **40 passed in 46.59s**. Migraciones correctas, chequeo de Django sin problemas y ninguna migración pendiente. Ruff también verificó los imports, errores básicos y formato.

| Comprobación | Resultado |
| --- | --- |
| PU-01 a PU-08 y pruebas existentes de cuentas/calificaciones | Aprobadas sobre PostgreSQL real |
| Tipos físicos en information_schema | monto NUMERIC(18,4), factor NUMERIC(9,8) |
| Dos escrituras simultáneas sobre una calificación | La segunda esperó un bloqueo real observado en pg_stat_activity; el resultado y ambos logs conservaron el orden correcto |
| Usuario nuam_app | Sin privilegios administrativos, puede operar tablas normales e insertar eventos |
| Modificar, eliminar o vaciar cualquiera de los dos logs | Rechazado por permisos del rol de ejecución |
| Desactivar el trigger de seguridad como nuam_app | Rechazado por no ser dueño de la tabla |
| Inmutabilidad al operar como propietario | UPDATE/DELETE rechazados por el trigger |
| Falla simulada de auditoría durante creación, modificación o eliminación | Se deshace la operación sobre la calificación y sus factores |
| CRUD completo del servicio usando nuam_app | Creación con factor 0,40000000, modificación a 0,45000000, eliminación y tres eventos conservados; toda la comprobación se revirtió al finalizar |

La prueba del rol restringido revierte sus datos y el CRUD adicional también fue transaccional. No se crearon cuentas de usuario de demostración permanentes. Los reportes brutos están en `artifacts/postgresql-pytest.txt`, `artifacts/postgresql-pytest.xml` y `artifacts/postgresql-runtime.txt`; esa carpeta está ignorada por Git. `--reuse-db` conserva una base `test_nuam` separada para futuras ejecuciones.

## Pendientes del equipo

Esta validación completa las pruebas de PostgreSQL del módulo de Reinaldo y de las correcciones de cuentas presentes en la rama. CSV, MongoDB y la pantalla de auditoría todavía no están implementados aquí. Por ello no es posible ejecutar honestamente PI-01 a PI-04, PR-01 ni la integración conjunta de las cuatro apps. El despliegue Nginx/Gunicorn con HTTPS y los escaneos del entorno integrado también siguen pendientes de la rama correspondiente.

La conexión local de desarrollo usa loopback sin TLS; no constituye una validación de cifrado en tránsito de producción. La configuración HTTPS había pasado `manage.py check --deploy`, pero eso no sustituye probar el despliegue real.
