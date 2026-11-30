# Implementación local para revisión

Referencia funcional: `informe_final.docx`, Informe de Diseño de la Unidad 2, entregado por Reinaldo. El plan PDF determina el reparto; las reglas y campos proceden del informe. Los archivos originales no se modifican ni se incorporan a Git.

## Correcciones de cuentas

Secciones 3.3.2, 3.5.2 y 3.6.1:

- Roles creados por migración, permisos de Django inicializados al migrar y decoradores comunes en `cuentas/permisos.py`.
- Bloqueo por combinación de usuario/IP tras cinco fallos, reinicio del contador tras un ingreso correcto y desbloqueo a los quince minutos.
- Sesión con treinta minutos de inactividad, HttpOnly y SameSite=Lax. Cookies Secure y HTTPS en la configuración separada del entorno de prueba.
- Contraseñas entre 12 y 128 caracteres, validadores de calidad, cambio obligatorio de clave temporal y mensaje genérico para usuarios inexistentes o inactivos.
- Eventos de autenticación, cambio de clave y gestión de cuentas registrados sin contraseñas ni tokens. Altas, roles y estados se guardan en la misma transacción que su evento de seguridad.
- Se conserva la administración de cuentas existente; se centraliza la autorización y se agrega navegación desde Inicio.
- El correo de recuperación no se expone: el diseño define recuperación mediante clave temporal entregada por el administrador.

## Módulo de Reinaldo

| Requisito | Implementación |
| --- | --- |
| HU-01 / CU-01 | Búsqueda por mercado, origen y ejercicio; limpiar filtros, paginación, treinta factores visibles con desplazamiento horizontal |
| HU-02 / CU-02.1 | Ingreso de montos o factores, cálculo y vista previa antes de guardar |
| HU-03 / CU-03 y CU-04 | Modificación propia y eliminación con confirmación por POST |
| HU-06 | Filtro por propietario; registros ajenos y de Bolsa no se pueden editar ni eliminar |
| Prioridad del corredor | Para un mismo evento se muestra la versión propia; al eliminarla vuelve a aparecer la de Bolsa |
| HU-05 | INGRESO, MODIFICACION y ELIMINACION con fotos antes/después dentro de la transacción de la calificación |
| 3.5.2 | Modelos Mercado, Instrumento, Calificacion y CalificacionFactor; montos NUMERIC(18,4), factores NUMERIC(9,8) y restricciones de rango/unicidad |
| 3.7.2 | PU-01 a PU-08 ejecutables con pytest, más acceso y regresión sobre Django |

El servicio vuelve a comprobar el rol, el propietario, la validez del modelo y los factores aunque sea llamado sin formulario. El navegador no decide el dueño ni el origen. El servicio bloquea la fila al modificar o eliminar para serializar escrituras concurrentes sobre una misma calificación.

## Decisiones de implementación

- La llave de negocio es corredor/instrumento/ejercicio/fecha de pago/secuencia. Una restricción única general y otra parcial para Bolsa implementan la semántica de NULLS NOT DISTINCT también en SQLite.
- Se usa el valor canónico SISTEMA para Bolsa, como en 3.6.1; la interfaz muestra «Bolsa».
- Solo las columnas 8 a 19 tienen montos. Su suma es el divisor. Los factores 20 a 37 se ingresan directamente y no forman parte de esa suma.
- El informe prescribe redondeo único a ocho decimales sin nombrar el modo. Se aplica ROUND_HALF_UP explícito y se prueba el resultado. La tolerancia de 0,00000006 de 3.5.2 se aplica exclusivamente a factores calculados; los ingresados directamente no pueden sumar más de uno.
- En ingreso manual, los campos numéricos vacíos de montos/factores se consideran cero. Los datos obligatorios del evento se validan antes de mostrar la vista previa.
- La confirmación de vista previa está firmada, ligada al usuario y a los datos y vence a los quince minutos. Si se modifica un campo hay que volver a calcular.
- Por dependencia de las claves foráneas y la transacción se incluyen únicamente los modelos base de auditoría y CargaMasiva. Sus futuras ramas deben reutilizar estas tablas, sin crear modelos duplicados. La vista del log, CSV y MongoDB no se implementan aquí.
- Los logs rechazan UPDATE/DELETE por triggers de base de datos; el despliegue debe además restringir los permisos del rol de ejecución según README.
- Las plantillas internas de calificaciones se cotejaron con el prototipo Figma del informe: listado PC/móvil, ingreso del evento, ingreso por montos/factores, modificación y eliminación. La plantilla común `templates/base.html` sigue correspondiendo a Maricel; habrá que integrar la herencia cuando exista. El detalle de correspondencia y las diferencias funcionales justificadas están en `docs/cotejo-figma.md`.

## Validación y límites

Verificación local del 19 de noviembre de 2026: **37 pruebas aprobadas**, incluyendo PU-01 a PU-08 y las seis pruebas originales de cuentas. `manage.py check` y `check --deploy` no reportaron problemas; `makemigrations --check --dry-run` no detectó cambios pendientes. Ruff verificó imports, errores básicos y formato. En Edge sin interfaz se probó inicio de sesión, ingreso, cálculo, vista previa y guardado con CSRF real; se inspeccionaron capturas de escritorio y móvil de 430 px sin desbordamiento de la página.

Posteriormente, a petición de Reinaldo, se instaló PostgreSQL 17.12 en esta máquina, se aplicaron todas las migraciones y se ejecutó la suite con **40 pruebas aprobadas**. Las tres pruebas adicionales verifican tipos NUMERIC reales, concurrencia con espera efectiva de bloqueo y permisos del rol restringido `nuam_app`. También se ejecutó un CRUD completo con ese rol, con sus tres eventos de auditoría, revirtiendo los datos de comprobación al terminar. El detalle reproducible está en `docs/pruebas-postgresql.md`.

Antes del cierre conjunto aún hay que probar el entorno HTTPS de Maricel y el caso CSV → calificación → auditoría con la app de Constanza. No se consideran realizadas las pruebas PI-01 a PI-04 de CSV ni PR-01 de cinco mil filas, ni los escaneos de seguridad o concurrencia HTTP del entorno integrado. Esas funciones y su infraestructura aún no están implementadas en esta rama. La concurrencia transaccional de las calificaciones sí quedó comprobada en PostgreSQL.

La rama y los commits se mantienen locales. Publicación, pull request y merge requieren la aprobación de Reinaldo.

## Reglas para la entrega integrada

Propuesta para el equipo sobre develop (412a3d2), pendiente de ratificación por el docente.

- Al eliminar un ajuste propio, se guarda su estado anterior y se elimina el ajuste en la misma transacción. Si existe una versión de Bolsa, vuelve a mostrarse. Reingresar el mismo evento genera un registro nuevo y conserva el historial anterior.
- Django valida la suma de los factores 8 a 19. Los ingresados directamente admiten un máximo de 1. Solo los calculados desde montos admiten una diferencia de hasta 0,00000006 por redondeo a ocho decimales. PostgreSQL controla el rango individual. Una escritura SQL directa no ejecuta la validación agregada del servicio.

Para la integración de cargas, verificar la suma en CSV de montos y factores y consultar el historial después de reingresar un evento eliminado.
