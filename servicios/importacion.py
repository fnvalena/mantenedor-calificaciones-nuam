from auditoria.models import RegistroLog
from calificaciones.models import Calificacion, CalificacionFactor
from django.db import transaction

from servicios.calificaciones import ServicioCalificaciones


@transaction.atomic
def importar(carga, filas):
    usuario = carga.usuario
    ServicioCalificaciones.autorizar(usuario)
    # Serializa las cargas del corredor, incluidas las que crean la misma llave.
    type(usuario).objects.select_for_update().get(pk=usuario.pk)
    existentes = (
        Calificacion.objects.filter(
            corredor=usuario,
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
    nuevos, cambios, detalles, eventos = [], [], [], []
    for clave, codigo, factores, valores in filas:
        registro = por_clave.get(clave)
        antes = ServicioCalificaciones.foto(registro) if registro else None
        if registro is None:
            instrumento, ejercicio, fecha, secuencia = clave
            registro = Calificacion(
                corredor=usuario,
                instrumento_id=instrumento,
                ejercicio=ejercicio,
                fecha_pago=fecha,
                secuencia_evento=secuencia,
            )
            nuevos.append(registro)
        else:
            cambios.append(registro)
        registro.carga = carga
        registro.origen = "CARGA"
        detalles.append((registro, factores, valores, antes))
    Calificacion.objects.bulk_create(nuevos, batch_size=500)
    if cambios:
        from django.utils import timezone

        ahora = timezone.now()
        for registro in cambios:
            registro.ultima_modificacion = ahora
        Calificacion.objects.bulk_update(
            cambios, ["carga", "origen", "ultima_modificacion"], batch_size=250
        )
        CalificacionFactor.objects.filter(
            calificacion_id__in=[r.pk for r in cambios]
        ).delete()
    componentes = []
    for registro, factores, valores, antes in detalles:
        hijos = [
            CalificacionFactor(
                calificacion=registro,
                num_columna=c,
                factor=f,
                monto=valores[c] if carga.tipo == "montos" else None,
            )
            for c, f in sorted(factores.items())
        ]
        componentes.extend(hijos)
        despues = ServicioCalificaciones.foto(registro, componentes=hijos)
        eventos.append(
            RegistroLog(
                usuario=usuario,
                registro_id=registro.pk,
                accion="MODIFICACION" if antes else "INGRESO",
                forma="CARGA",
                antes=antes,
                despues=despues,
                carga=carga,
            )
        )
    CalificacionFactor.objects.bulk_create(componentes, batch_size=500)
    RegistroLog.objects.bulk_create(eventos, batch_size=500)
    carga.filas_ok = len(filas)
    carga.save(update_fields=["filas_ok"])
