# Mantenedor de calificaciones tributarias nuam

Aplicación Django 5.2 basada en el Informe de Diseño de la Unidad 2. Esta rama contiene correcciones de cuentas y el módulo de Reinaldo; todos los cambios quedan locales hasta su aprobación.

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

Desde la gestión de cuentas crear un corredor con clave temporal. Ingresar con esa cuenta: debe cambiar su contraseña y después puede abrir `/calificaciones/`. Un administrador no puede consultar calificaciones. Para probar el aislamiento, crear dos corredores y comprobar que cada uno solo ve sus datos y la información pública de la Bolsa.

SQLite sirve para desarrollo y pruebas rápidas. Los datos son locales; `db.sqlite3`, `.venv` y los secretos no se versionan.

## PostgreSQL y entorno HTTPS

Para usar PostgreSQL 15 o posterior, definir estas variables antes de migrar:

```powershell
$env:POSTGRES_DB = 'nuam'
$env:POSTGRES_USER = 'nuam_app'
$env:POSTGRES_PASSWORD = '<clave privada>'
$env:POSTGRES_HOST = 'localhost'
$env:POSTGRES_PORT = '5432'
$env:POSTGRES_SSLMODE = 'require'
python manage.py migrate
```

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

Para verificar con PostgreSQL real, definir las variables anteriores y volver a ejecutar pytest con un usuario de pruebas que pueda crear una base temporal. Las pruebas no sustituyen el despliegue HTTPS, la integración CSV/MongoDB ni las mediciones de rendimiento que corresponden a las otras ramas.

## Organización y alcance

- `cuentas/`: roles y permisos compartidos, autenticación, gestión de cuentas y eventos de seguridad.
- `calificaciones/`: Mercado, Instrumento, Calificacion y CalificacionFactor; búsqueda, filtros, ingreso con vista previa, modificación y eliminación.
- `servicios/calculo.py`: aritmética Decimal, cálculo y validación sin depender de Django.
- `servicios/calificaciones.py`: propiedad, prioridad sobre Bolsa y transacciones con auditoría.
- `auditoria/models.py` y sus migraciones: base compartida necesaria para guardar los cambios y eventos de seguridad. La pantalla de consulta es trabajo pendiente de auditoría.
- `cargas/models.py`: contrato de CargaMasiva para las claves foráneas; CSV, MongoDB y su validación quedan para la rama de cargas.

La plantilla de calificaciones es interna del módulo y sigue la paleta de 3.4.4. Se podrá hacer heredar de la plantilla común cuando Maricel la integre. No se incorporan Copiar, Opciones o Calificación pendiente, que el informe deja sin definición.

Ver `docs/implementacion-reinaldo.md` para la correspondencia con el diseño y las decisiones de integración.
