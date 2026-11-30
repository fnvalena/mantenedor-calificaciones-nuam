from django.db import connection, transaction
from django.utils import timezone
from psycopg.types.json import Jsonb

from auditoria.models import RegistroLog
from calificaciones.models import Calificacion, CalificacionFactor
from cuentas.models import Corredor
from servicios.calculo import CalculadoraFactores
from servicios.calificaciones import ServicioCalificaciones


def insertar_nuevos(carga, filas):
    """Inserta eventos, factores y fotos de auditoría en un viaje a PostgreSQL."""
    datos = []
    for (instrumento, ejercicio, fecha, secuencia), _, factores, valores, meta in filas:
        hijos = [
            {
                "columna": c,
                "factor": str(f),
                "monto": str(valores[c])
                if carga.tipo == "montos" and c <= 19
                else None,
            }
            for c, f in factores.items()
        ]
        datos.append(
            {
                "instrumento_id": instrumento,
                "ejercicio": ejercicio,
                "fecha_pago": fecha.isoformat(),
                "secuencia_evento": secuencia,
                "numero_dividendo": meta.get("numero_dividendo", 0),
                "descripcion": meta.get("descripcion", ""),
                "isfut": meta.get("isfut", False),
                "factores": hijos,
            }
        )
    with connection.cursor() as cursor:
        cursor.execute(
            """
            WITH filas AS MATERIALIZED (
                SELECT nextval(pg_get_serial_sequence('calificacion', 'id')) AS id,
                    %s::bigint AS corredor_id, %s::bigint AS usuario_id, 'CARGA'::text AS origen,
                    statement_timestamp() AS ultima_modificacion, NULL::numeric AS factor_actualizacion,
                    NULL::numeric AS valor_historico, f.*
                FROM jsonb_to_recordset(%s) AS f(
                    instrumento_id bigint, ejercicio int, fecha_pago date, secuencia_evento int,
                    numero_dividendo int, descripcion text, isfut boolean, factores jsonb)
            ), creadas AS (
                INSERT INTO calificacion (id, instrumento_id, ejercicio, fecha_pago, secuencia_evento,
                    numero_dividendo, descripcion, isfut, corredor_id, carga_id, origen, ultima_modificacion)
                SELECT id, instrumento_id, ejercicio, fecha_pago, secuencia_evento, numero_dividendo,
                    descripcion, isfut, corredor_id, %s, origen, ultima_modificacion FROM filas
            ), detalles AS (
                INSERT INTO calificacion_factor (calificacion_id, num_columna, factor, monto)
                SELECT r.id, f.columna, f.factor, f.monto FROM filas r
                CROSS JOIN LATERAL jsonb_to_recordset(r.factores)
                    AS f(columna int, factor numeric, monto numeric)
            )
            INSERT INTO log_auditoria (usuario_id, corredor_id, id_registro, accion, forma,
                valores_antes, valores_despues, carga_id, fecha_hora)
            SELECT usuario_id, corredor_id, id, 'INGRESO', 'CARGA', NULL, to_jsonb(r),
                %s, ultima_modificacion FROM filas r
        """,
            [
                carga.usuario.corredor_id,
                carga.usuario_id,
                Jsonb(datos),
                carga.pk,
                carga.pk,
            ],
        )


@transaction.atomic
def importar(carga, filas):
    usuario = carga.usuario
    ServicioCalificaciones.autorizar(usuario)
    # Serializa las cargas del corredor (no solo del usuario que sube el
    # archivo): dos operadores del mismo corredor cargando a la vez también
    # deben quedar en fila, porque ahora comparten las mismas calificaciones.
    Corredor.objects.select_for_update().get(pk=usuario.corredor_id)
    existentes = (
        Calificacion.objects.filter(
            corredor_id=usuario.corredor_id,
            instrumento_id__in={clave[0] for clave, *_ in filas},
            ejercicio__in={clave[1] for clave, *_ in filas},
        )
        .select_for_update()
        .prefetch_related("factores")
    )
    por_clave = {
        (r.instrumento_id, r.ejercicio, r.fecha_pago, r.secuencia_evento): r
        for r in existentes
    }
    if connection.vendor == "postgresql" and not por_clave:
        insertar_nuevos(carga, filas)
        carga.filas_ok = len(filas)
        carga.save(update_fields=["filas_ok"])
        return
    nuevos, cambios, detalles, eventos = [], [], [], []
    for clave, codigo, factores, valores, metadata in filas:
        registro = por_clave.get(clave)
        antes = ServicioCalificaciones.foto(registro) if registro else None
        if registro is None:
            instrumento, ejercicio, fecha, secuencia = clave
            registro = Calificacion(
                corredor_id=usuario.corredor_id,
                instrumento_id=instrumento,
                ejercicio=ejercicio,
                fecha_pago=fecha,
                secuencia_evento=secuencia,
            )
            nuevos.append(registro)
        else:
            cambios.append(registro)
        for campo, valor in metadata.items():
            setattr(registro, campo, valor)
        registro.carga = carga
        registro.origen = "CARGA"
        detalles.append((registro, factores, valores, antes))
    Calificacion.objects.bulk_create(nuevos, batch_size=500)
    if cambios:
        ahora = timezone.now()
        for registro in cambios:
            registro.ultima_modificacion = ahora
        Calificacion.objects.bulk_update(
            cambios,
            [
                "carga",
                "origen",
                "ultima_modificacion",
                "numero_dividendo",
                "descripcion",
                "isfut",
            ],
            batch_size=250,
        )
    componentes = []
    for registro, factores, valores, antes in detalles:
        hijos = [
            CalificacionFactor(
                calificacion=registro,
                num_columna=c,
                factor=f,
                monto=valores[c] if carga.tipo == "montos" and c <= 19 else None,
            )
            for c, f in sorted(factores.items())
        ]
        componentes.extend(hijos)
        conservados = (
            [f for f in registro.factores.all() if f.num_columna not in factores]
            if antes
            else []
        )
        completos = sorted(hijos + conservados, key=lambda f: f.num_columna)
        if conservados:
            CalculadoraFactores.validar_suma(
                (f.factor for f in completos if f.num_columna <= 19),
                calculados=carga.tipo == "montos",
            )
        despues = ServicioCalificaciones.foto(registro, componentes=completos)
        eventos.append(
            RegistroLog(
                usuario=usuario,
                corredor_id=registro.corredor_id,
                registro_id=registro.pk,
                accion="MODIFICACION" if antes else "INGRESO",
                forma="CARGA",
                antes=antes,
                despues=despues,
                carga=carga,
            )
        )
    CalificacionFactor.objects.bulk_create(
        componentes,
        batch_size=1000,
        update_conflicts=True,
        unique_fields=["calificacion", "num_columna"],
        update_fields=["factor", "monto"],
    )
    RegistroLog.objects.bulk_create(eventos, batch_size=500)
    carga.filas_ok = len(filas)
    carga.save(update_fields=["filas_ok"])
