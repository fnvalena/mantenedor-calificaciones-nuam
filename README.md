# Mantenedor de calificaciones tributarias nuam

Aplicación Django de registro, cálculo, carga CSV y auditoría por corredora. El cálculo desde montos distribuye cien millones de unidades por mayores restos. En un empate tiene prioridad la columna de menor número.

## Desarrollo local en Windows

Requiere Python 3.12 o posterior. Desde PowerShell en la raíz:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
$env:DJANGO_SECRET_KEY = (python -c "import secrets; print(secrets.token_urlsafe(64))")
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

La clave se configura en cada sesión de PowerShell; para conservar sesiones entre reinicios se debe mantener la misma clave en una variable de entorno privada. Sin esa variable el proyecto falla al arrancar. `.env.example` es una referencia, no se carga automáticamente. Nunca guardar secretos en Git.

Entrar a http://127.0.0.1:8000/. El superusuario puede gestionar cuentas en `/cuentas/usuarios/` y los catálogos de instrumentos en `/admin/`. `migrate` crea los roles corredor/administrador, sus permisos y los tres mercados; no inventa instrumentos financieros. Crear al menos un instrumento en Django Admin antes de ingresar calificaciones.

Un administrador primero crea la entidad Corredor (RUT y razón social) desde /admin/, y luego crea la cuenta de usuario con rol "corredor" desde la gestión de cuentas, asignándola a ese corredor, con clave temporal. Ingresar con esa cuenta: debe cambiar su contraseña y después puede abrir /calificaciones/

SQLite sirve para desarrollo y pruebas rápidas. Los datos son locales; `db.sqlite3`, `.venv` y los secretos no se versionan.

## PostgreSQL y entorno HTTPS

PostgreSQL **17.12** ya está instalado localmente en este PC, dentro de `%LOCALAPPDATA%/Programs/PostgreSQL-17.12`. La base `nuam` y sus claves privadas están fuera del repositorio. No se creó un servicio de Windows; este comando inicia el servidor cuando hace falta y configura la sesión de PowerShell sin mostrar las claves:

```powershell
. ./scripts/postgres_local.ps1
python manage.py runserver
```

La conexión normal usa `nuam_app`, sin privilegios administrativos. Para migraciones, crear el primer superusuario o ejecutar las pruebas, usar el rol propietario:

```powershell
. ./scripts/postgres_local.ps1 -Pruebas
python manage.py migrate
python manage.py createsuperuser
python -m pytest -q --reuse-db
```

Para detenerlo: `./scripts/postgres_local.ps1 -Detener`. Escucha solo en `127.0.0.1:5432`; esta conexión local no usa TLS. No es un despliegue de producción. Las claves están protegidas por los permisos de Windows de tu usuario; no deben copiarse a Git. Corrida histórica inicial: **42 pruebas aprobadas en PostgreSQL**, incluidos tipos NUMERIC reales, concurrencia y restricciones del usuario de ejecución. Ver `docs/pruebas-postgresql.md`.

En otro equipo, para usar PostgreSQL 15 o posterior, definir estas variables antes de migrar:

```powershell
$env:POSTGRES_DB = 'nuam'
$env:POSTGRES_USER = 'nuam_owner'
$env:POSTGRES_PASSWORD = '<clave privada>'
$env:POSTGRES_HOST = 'localhost'
$env:POSTGRES_PORT = '5432'
$env:POSTGRES_SSLMODE = 'require'
python manage.py migrate
```

Crear primero la base con el rol propietario. Tras migrar, conceder al rol de ejecución los permisos de operación y las restricciones sobre logs descritas abajo. Para iniciar el servidor, cambiar POSTGRES_USER a nuam_app y POSTGRES_PASSWORD a la clave de ese rol. Configurar MONGODB_URI y MONGODB_DB para almacenar los CSV originales y NUAM_TEST_MONGO_URI para las pruebas. Consultar docs/implementacion-constanza.md para las plantillas y el flujo de confirmación.

En una instalación local sin TLS, se puede usar `POSTGRES_SSLMODE=disable` únicamente para desarrollo. El entorno HTTPS usa configuración separada:

```powershell
$env:DJANGO_SETTINGS_MODULE = 'config.settings_production'
$env:DJANGO_ALLOWED_HOSTS = 'nuam.local'
python manage.py check --deploy
python manage.py collectstatic --noinput
```

Maricel debe configurar Nginx, el certificado y Gunicorn en su entorno Linux/WSL. Si Nginx reemplaza `X-Forwarded-Proto` y el backend solo acepta tráfico desde el proxy, definir `DJANGO_TRUST_PROXY=1`. HSTS está limitado inicialmente a una hora. En este entorno se fuerza HTTPS y cookies Secure; no usar esta configuración con `runserver` en HTTP.

Las migraciones crean triggers que rechazan UPDATE/DELETE en los logs tanto en PostgreSQL como en SQLite. En PostgreSQL, además, el rol de ejecución debe ser distinto del dueño de las tablas y carecer de permisos para ALTER/TRUNCATE y de superusuario. El responsable del despliegue debe revocar UPDATE y DELETE sobre `log_auditoria` y `log_seguridad` y conceder únicamente SELECT/INSERT y USAGE de sus secuencias. Las migraciones se ejecutan con el rol de despliegue, no con el rol restringido de la aplicación.

## Verificación

```powershell
python -m pytest -q
python manage.py check
python manage.py makemigrations --check --dry-run
python -m ruff check . --select E4,E7,E9,F,I
python -m ruff format --check .
```

PU-01 a PU-08 están en `tests/test_calculo.py`. Las pruebas de acceso incluyen bloqueo, expiración configurada, cambio obligatorio, roles, CSRF, cuenta inactiva e inmutabilidad. Las de calificaciones cubren CRUD con auditoría, unicidad, aislamiento entre corredores, Bolsa de solo lectura, prioridad del ajuste propio, vista previa obligatoria y rollback ante una falla de auditoría.

La suite ya se verificó con PostgreSQL real en esta máquina. En otro entorno, definir las variables anteriores y ejecutar pytest con un usuario de pruebas que pueda crear una base temporal. La prueba del rol restringido requiere además el rol `nuam_app` y su clave en `NUAM_PG_RUNTIME_PASSWORD`; el script local con `-Pruebas` lo configura. La versión integrada b139dc8 registró 81 pruebas aprobadas el 1 de diciembre de 2026 en PostgreSQL local con MongoDB habilitado. PR-01 verifica 5.000 eventos.

## Validación del 3 de diciembre de 2026

La suite integrada pasó 83 casos en PostgreSQL local con MongoDB habilitado. La prueba concurrente comprueba el bloqueo de fila y el orden, autor y corredora de dos modificaciones sobre el mismo evento. La prueba de desconexión simula un fallo al leer el CSV original durante la confirmación y comprueba la recuperación sin escrituras parciales ni duplicados.

PR-01 verifica el ingreso de 5.000 eventos en menos de cinco segundos. El desglose de la vista previa se obtiene con `python -m pytest -q -s tests/test_cargas.py::test_pr01_cinco_mil`. Para abrir la conexión antes del cronómetro, configurar `NUAM_TEST_MONGO_URI` y agregar `-p tests.perfil_pr01` al comando. Las mediciones usan el mismo archivo sintético y una base temporal por corrida.

| Condición | Lectura CSV (s) | Validación (s) | Registro SQL (s) | Original Mongo (s) | Otros en previa (s) | Confirmación (s) | Total (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Primer acceso 1 | 0.000025 | 0.145943 | 0.000898 | 0.371308 | 0.022411 | 1.530 | 2.071 |
| Primer acceso 2 | 0.000048 | 0.199171 | 0.002298 | 0.259012 | 0.116155 | 0.755 | 1.332 |
| Primer acceso 3 | 0.000038 | 0.218027 | 0.001907 | 0.878094 | 0.120497 | 0.723 | 1.942 |
| Conexión abierta 1 | 0.000037 | 0.188750 | 0.001613 | 0.360654 | 0.895888 | 0.738 | 2.185 |
| Conexión abierta 2 | 0.000055 | 0.207313 | 0.001837 | 0.178876 | 0.106041 | 0.683 | 1.178 |
| Conexión abierta 3 | 0.000028 | 0.189847 | 0.001602 | 0.151757 | 0.109472 | 0.657 | 1.109 |
| Otro entorno virtual, conexión abierta | 0.000174 | 0.266956 | 0.001804 | 0.821183 | 23.345400 | 1.093 | 25.528 |

Las seis mediciones comparables cumplieron la meta. En otro entorno virtual del mismo equipo, una ejecución adicional tardó 25,528 s. El tiempo residual de la vista previa incluye la preparación del archivo de prueba, el procesamiento de la petición, el renderizado y el trabajo transaccional fuera del INSERT. Ese intento no permite asignar los 23,345 s residuales a un dispositivo o a una consulta concreta. El repositorio Mongo ya conserva el cliente entre cargas del mismo proceso.

## Organización y alcance

- `cuentas/`: roles y permisos compartidos, autenticación, gestión de cuentas y eventos de seguridad.
- `calificaciones/`: Mercado, Instrumento, Calificacion y CalificacionFactor; búsqueda, filtros, ingreso con vista previa, modificación y eliminación.
- `servicios/calculo.py`: aritmética Decimal, cálculo y validación sin depender de Django.
- `servicios/calificaciones.py`: propiedad, prioridad sobre Bolsa y transacciones con auditoría.
- `auditoria/models.py` y sus migraciones: base compartida necesaria para guardar los cambios y eventos de seguridad. Las vistas de historial y detalle se filtran por corredora.
- `cargas/models.py`: seguimiento de cargas CSV, originales en MongoDB, vista previa y confirmación transaccional.

Las templates de calificaciones se cotejaron directamente con el prototipo Figma del informe: listado PC/móvil, ingreso en dos pasos, montos/factores, modificación y eliminación. Se podrá hacer heredar la base interna de la plantilla común cuando Maricel la integre. Copiar, Opciones y Calificación Pendiente se muestran deshabilitados porque el informe deja su lógica sin definir. Ver `docs/cotejo-figma.md`.

Ver `docs/implementacion-reinaldo.md` para la correspondencia con el diseño y las decisiones de integración.
