# Carga masiva de calificaciones tributarias

**Constanza Vergara · CU-02.2 · HU-04 · Rama `feature/cargas-constanza`**

El corredor abre **Carga x Monto** o **Carga x Factor** desde el listado de calificaciones. El sistema valida el archivo completo y presenta hasta 20 filas con los factores que se aplicarán. Al confirmar, verifica el SHA-256 del original y guarda cada calificación con su evento de auditoría dentro de una transacción. La actualización conserva la identidad del evento y los datos descriptivos existentes. Cada corredor opera sobre sus propias calificaciones.

## Formato del archivo

Las dos plantillas descargables usan UTF-8, punto y coma y exactamente 38 columnas. El archivo admite 20.000 filas de datos y 10 MB. El informe deja la estructura propuesta pendiente de confirmación con el profesor. Para esta revisión se adoptó la siguiente correspondencia:

- 1 a 7: mercado, instrumento, ejercicio, fecha_pago, secuencia_evento, numero_dividendo y descripcion. AC, CF y FM representan Acciones, CFI y Fondos mutuos. Usar un instrumento del catálogo, ejercicio de cuatro dígitos, fecha DD-MM-AAAA y secuencia desde 10001.
- 8 a 19: monto_8 a monto_19 para calcular factores, o factor_8 a factor_19 para ingresarlos directamente. Los montos admiten cuatro decimales y los factores ocho.
- 20 a 37: factor_20 a factor_37 en ambos modos.
- 38: isfut, con valores 0 o 1.

Todos los encabezados son obligatorios. Las celdas de factores vacías conservan los valores existentes al actualizar. Un cero explícito actualiza la columna a cero. La suma final de los factores 8 a 19 se verifica también cuando hay factores anteriores. La numeración de errores empieza en la primera fila de datos.

## Configuración y comprobación

1. Instalar `requirements-dev.txt` en el entorno del proyecto y configurar Django y PostgreSQL según el README del grupo. Ejecutar `python manage.py migrate`.
2. Configurar `MONGODB_URI` con la cadena de conexión de MongoDB y `MONGODB_DB` con la base de destino (por defecto, nuam). Para Atlas se requiere acceso de red y un usuario con acceso a la colección CsvOriginal. Mantener las credenciales en el entorno.
3. En el despliegue, incluir `deploy/nginx/cargas.conf` dentro del bloque server de Nginx y validar con `nginx -t`. Django admite archivos de hasta 10 MB.
4. Ejecutar `python -m pytest tests/test_cargas.py -q -s`. Para probar el repositorio con MongoDB real, definir `NUAM_TEST_MONGO_URI` apuntando al servidor de pruebas. El test crea y elimina una base temporal propia. Sin esa variable usa un sustituto en memoria.

## Evidencia de pruebas

Las 10 pruebas funcionales del módulo y las 16 pruebas del cálculo pasaron con PostgreSQL 18 y MongoDB 8.2 locales. Las regresiones verifican la conservación del factor 20 y su foto de auditoría, la aceptación de 20.000 filas y el rechazo de 20.001, la reversión de CargaMasiva ante un fallo simulado del repositorio Mongo y el rechazo del CSV reducido.

PR-01 mide desde la subida del archivo hasta la confirmación de 5.000 eventos con dos factores informados en una plantilla de 38 columnas. Incluye MongoDB, PostgreSQL y auditoría. En la versión revisada se midieron 5,433 s y 14,986 s. El criterio de aceptación sigue siendo inferior a 5 s. El test lo exige y comunica por separado el tiempo de vista previa y confirmación para la siguiente revisión.
La corrida desglosada registró 3,061 s de vista previa y 3,233 s de confirmación, para un total de 6,294 s.
