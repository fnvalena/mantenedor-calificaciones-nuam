# Cotejo de templates con el prototipo del informe

Referencia: archivo Figma `UWFxr2VMBxTnnlO0gSvtcg` enlazado desde el Informe de Diseño. Se consultaron contexto de diseño y capturas directamente con el conector Figma antes de editar. Se adaptó el resultado a Django, HTML, CSS y JavaScript del proyecto, sin instalar React ni Tailwind.

| Pantalla | Frame de referencia | Aplicación |
| --- | --- | --- |
| Listado PC | 8:30, S03_con-datos | Barra naranja, identidad y sesión, ventana con acento superior, filtros, tabla, paginación y acciones inferiores |
| Listado móvil | 22:88, S03_movil | Cabecera de 65 px, paneles separados, filtros apilados, tabla desplazable y botones en dos columnas |
| Datos iniciales | 8:291, S04_normal | Ventana centrada, campos en dos zonas, cancelar e ingresar al cálculo |
| Cálculo por montos | 8:329, S05_calculado | Resumen del evento, factores agrupados en 8–19 y 20–37, suma y confirmación |
| Ingreso por factores | 8:2222, S06_normal | Misma estructura con factores ingresados directamente |
| Modificación | 8:1322, S07_normal | Resumen del evento y tres columnas de factores |
| Eliminación | 8:3102, S14_confirmar-eliminacion | Confirmación centrada con registro afectado, cancelar y eliminar |

Se conservaron las dimensiones naturales de referencia en escritorio (1920 × 1080) y la adaptación de 430 px en móvil. La maquetación es flexible, sin posicionar todos los campos con coordenadas absolutas. Los estilos comunes del módulo están en `calificaciones/static/calificaciones/nuam.css`, y la interacción en `nuam.js`.

## Recursos y comportamiento

El icono de filtro móvil es el SVG entregado por Figma, descargado como `filtro.svg` y mostrado a 14 × 14 px en su posición de referencia. No se utilizan imágenes de pantallas como interfaz. La fuente Inter se sirve localmente como WOFF2, con su licencia, sin depender de URLs temporales de Figma o peticiones externas al abrir la aplicación.

La selección de fila activa Modificar/Eliminar solo para un registro propio. Las rutas siguen validando el propietario en el servidor. Los filtros por columna se aplican en el servidor sobre todo el conjunto autorizado, no solo sobre las ocho filas de la página visible. Se conservan al paginar y se limpian con Limpiar. No hay filtros que consulten registros de otros corredores.

El ingreso separa primero los datos del evento y después los montos/factores, como los frames S04/S05. Continuar al cálculo no guarda datos. La confirmación firmada, los cálculos con Decimal, las transacciones y la auditoría se mantienen. Las ventanas pueden minimizar su contenido y cerrarse hacia el listado. El menú de la sesión permite volver a Inicio, cambiar contraseña y cerrar sesión por POST con CSRF.

## Diferencias justificadas frente a la simulación de Figma

- Los datos de las filas, los valores y los mensajes proceden de Django, no de los ejemplos estáticos del prototipo. El orden sigue el ordenamiento de negocio existente.
- El prototipo dibuja tres factores de muestra en el listado; se conservan además los factores 11 a 37 a la derecha mediante desplazamiento horizontal, porque el informe exige los treinta.
- Se conservan los orígenes Manual/Archivo/Bolsa para identificar la fuente; el filtro Corredor agrupa Manual y Archivo.
- Calificación Pendiente, Copiar y Opciones se muestran deshabilitados porque su lógica sigue sin definirse en el informe. Las cargas también se muestran deshabilitadas hasta integrar su módulo. No se simula que estas funciones ya existen.
- Año y secuencia siguen siendo editables y validados: el informe exige año de cuatro dígitos y secuencia superior a 10.000, pero no define un generador automático para los valores que Figma muestra en gris.
- Se usa un selector accesible para alternar montos/factores. Los montos se pueden introducir y volver a editar; al mostrar el cálculo se pliegan para conservar la disposición de factores del frame S05.
- Los factores 8–19 calculados desde montos se muestran como resultados; para modificarlos directamente se selecciona ingreso por factores y se vuelve a validar. La suma solo cambia como resultado de la validación del servidor.
- Ingreso y modificación conservan la revisión y confirmación obligatorias. Después de cambiar datos hay que recalcular; el botón de confirmación no elude esa comprobación.

Las pantallas de acceso/cuentas, CSV y consulta de auditoría no se rediseñaron en esta tarea: corresponden a otros módulos. Este cotejo cubre las templates del módulo de Reinaldo.

## Verificación

La suite final pasó en PostgreSQL: **42 pruebas, 0 fallos**, incluyendo las nuevas pruebas del paso de datos del evento al cálculo sin grabar y de filtros por columna aplicados en el servidor respetando el aislamiento entre corredores. Se mantuvieron las pruebas de cálculo, permisos, transacciones, concurrencia y logs.

En Edge se recorrieron selección de fila, modificación, confirmación de eliminación, ingreso en dos pasos, cálculo y guardado real con CSRF, así como búsqueda sin resultados. Se cotejaron las capturas de escritorio a 1920 × 1080 y móvil a 430 × 932 con las capturas de Figma. El cálculo vuelve a caber en la ventana de escritorio sin solapamiento; los montos quedan plegados tras calcular. La tabla mantiene desplazamiento horizontal y la página móvil no tiene desbordamiento lateral. La fuente Inter y el SVG se sirven desde el repositorio.

Las capturas y el reporte XML se guardan localmente en `artifacts/figma/` y `artifacts/figma-pytest.xml`, ignorados por Git. No se publicaron cambios ni se modificó el archivo Figma.
