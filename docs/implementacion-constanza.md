# Carga masiva de calificaciones tributarias

**Constanza Vergara · CU-02.2 · HU-04 · Rama `feature/cargas-constanza`**

El corredor abre **Carga x Monto** o **Carga x Factor** desde el listado de calificaciones. El sistema valida el archivo completo y presenta hasta 20 filas con los factores que se aplicarán. Al confirmar, verifica el SHA-256 del original y guarda cada calificación con su evento de auditoría dentro de una transacción. La actualización conserva la identidad del evento y los datos descriptivos existentes. Cada corredor opera sobre sus propias calificaciones.

## Formato del archivo

Se definió un CSV UTF-8 separado por punto y coma. El mercado y el código deben coincidir con un instrumento del catálogo. Los importes admiten cuatro decimales y los factores ocho. Las columnas numéricas incluidas deben tener un valor en cada fila. La secuencia del corredor empieza en 10001. Ejemplo de montos para un instrumento de prueba llamado NUAM en el mercado Acciones:

```csv
mercado;instrumento;ejercicio;fecha_pago;secuencia_evento;monto_8;monto_9
Acciones;NUAM;2026;2026-11-19;10001;40;60
Acciones;NUAM;2026;2026-11-19;10002;45;55
Acciones;NUAM;2026;2026-11-19;10003;25;75
```

La primera fila produce 0,40000000 y 0,60000000. En modo factores se usan encabezados como `factor_8` y `factor_9`. Los números de fila en los errores empiezan en 1 después del encabezado.

## Configuración y comprobación

1. Instalar `requirements-dev.txt` en el entorno del proyecto y configurar Django y PostgreSQL según el README del grupo. Ejecutar `python manage.py migrate`.
2. Configurar `MONGODB_URI` con la cadena de conexión de MongoDB y `MONGODB_DB` con la base de destino (por defecto, nuam). Para Atlas se requiere acceso de red y un usuario con acceso a la colección CsvOriginal. Mantener las credenciales en el entorno.
3. En el despliegue, incluir `deploy/nginx/cargas.conf` dentro del bloque server de Nginx y validar con `nginx -t`. Django admite archivos de hasta 8 MiB.
4. Ejecutar `python -m pytest tests/test_cargas.py -q -s`. Para probar el repositorio con MongoDB real, definir `NUAM_TEST_MONGO_URI` apuntando al servidor de pruebas. El test crea y elimina una base temporal propia. Sin esa variable usa un sustituto en memoria.

## Evidencia de pruebas

Se ejecutaron siete pruebas con Django 5.2, PostgreSQL 18 y MongoDB 8.2 locales. PI-01 verificó la vista previa, tres ingresos y la confirmación repetida. PI-02 y PI-04 rechazaron el archivo completo por una fila inválida. PI-03 actualizó el factor de 0,40 a 0,45 y conservó el valor anterior en auditoría. PI-05 verificó el aislamiento entre dos corredores y el requisito de sesión. Una prueba adicional impidió la confirmación al detectar un hash distinto.

PR-01 procesó **5.000 eventos con dos factores por evento en 3,152 segundos**. La medición incluyó la petición de subida, validación, escritura y lectura de MongoDB, confirmación en PostgreSQL y auditoría. El resultado corresponde a una ejecución local sin latencia de Atlas. La revisión cruzada del plan corresponde a Valentina.
