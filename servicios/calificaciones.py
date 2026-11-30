"""Aislamiento por corredor, prioridad sobre Bolsa y escritura con auditoría."""

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404

from calificaciones.models import Calificacion, CalificacionFactor

from .auditoria import registrar_cambio
from .calculo import CalculadoraFactores

CAMPOS_EVENTO = ("instrumento", "ejercicio", "fecha_pago", "secuencia_evento")
CAMPOS_EDITABLES = CAMPOS_EVENTO + (
    "numero_dividendo",
    "descripcion",
    "isfut",
    "factor_actualizacion",
    "valor_historico",
)


class ServicioCalificaciones:
    @staticmethod
    def autorizar(usuario):
        if (
            not usuario.is_authenticated
            or not usuario.is_active
            or not usuario.groups.filter(name="corredor").exists()
            or usuario.corredor_id is None
        ):
            raise PermissionDenied(
                "Solo un operador con un corredor asignado puede gestionar calificaciones."
            )

    @classmethod
    def buscar(cls, usuario):
        cls.autorizar(usuario)
        propias = Calificacion.objects.filter(
            corredor_id=usuario.corredor_id,
            instrumento_id=OuterRef("instrumento_id"),
            ejercicio=OuterRef("ejercicio"),
            fecha_pago=OuterRef("fecha_pago"),
            secuencia_evento=OuterRef("secuencia_evento"),
        )
        return (
            Calificacion.objects.annotate(tiene_propia=Exists(propias))
            .filter(
                Q(corredor_id=usuario.corredor_id)
                | Q(corredor__isnull=True, origen="SISTEMA", tiene_propia=False)
            )
            .select_related("instrumento", "instrumento__mercado")
            .prefetch_related("factores")
        )

    @classmethod
    def propia(cls, usuario, pk, *, bloquear=False):
        cls.autorizar(usuario)
        consulta = Calificacion.objects
        if bloquear:
            consulta = consulta.select_for_update()
        return get_object_or_404(consulta, pk=pk, corredor_id=usuario.corredor_id)

    @staticmethod
    def foto(registro, componentes=None):
        return {
            "id": registro.pk,
            "corredor_id": registro.corredor_id,
            "instrumento_id": registro.instrumento_id,
            "ejercicio": registro.ejercicio,
            "fecha_pago": registro.fecha_pago.isoformat(),
            "secuencia_evento": registro.secuencia_evento,
            "numero_dividendo": registro.numero_dividendo,
            "descripcion": registro.descripcion,
            "isfut": registro.isfut,
            "origen": registro.origen,
            "factor_actualizacion": str(registro.factor_actualizacion)
            if registro.factor_actualizacion is not None
            else None,
            "valor_historico": str(registro.valor_historico)
            if registro.valor_historico is not None
            else None,
            "ultima_modificacion": registro.ultima_modificacion.isoformat(),
            "factores": [
                {
                    "columna": f.num_columna,
                    "factor": str(f.factor),
                    "monto": str(f.monto) if f.monto is not None else None,
                }
                for f in (registro.factores.all() if componentes is None else componentes)
            ],
        }

    @classmethod
    @transaction.atomic
    def guardar(cls, usuario, datos, *, modo, montos=None, factores=None, pk=None):
        cls.autorizar(usuario)
        if modo not in ("montos", "factores"):
            raise ValueError("Modo de ingreso inválido.")
        montos = montos or {}
        if modo == "montos":
            calculados = CalculadoraFactores.calcular_montos(montos)
            adicionales = {c: v for c, v in (factores or {}).items() if c >= 20}
            valores = CalculadoraFactores.validar_factores(
                {**calculados, **adicionales}, calculados=True
            )
        else:
            valores = CalculadoraFactores.validar_factores(factores or {})
        registro = (
            cls.propia(usuario, pk, bloquear=True)
            if pk is not None
            else Calificacion(corredor_id=usuario.corredor_id)
        )
        antes = cls.foto(registro) if registro.pk else None
        for campo in CAMPOS_EDITABLES:
            if campo in datos:
                setattr(registro, campo, datos[campo])
        registro.origen = Calificacion.Origen.MANUAL
        registro.full_clean()
        registro.save()
        registro.factores.all().delete()
        for columna, valor in valores.items():
            fila = CalificacionFactor(
                calificacion=registro,
                num_columna=columna,
                factor=valor,
                monto=montos.get(columna, 0)
                if modo == "montos" and columna <= 19
                else None,
            )
            fila.full_clean()
            fila.save()
        registrar_cambio(
            usuario=usuario,
            corredor_id=registro.corredor_id,
            registro_id=registro.pk,
            accion="MODIFICACION" if antes else "INGRESO",
            antes=antes,
            despues=cls.foto(registro),
        )
        return registro

    @classmethod
    @transaction.atomic
    def eliminar(cls, usuario, pk):
        registro = cls.propia(usuario, pk, bloquear=True)
        antes = cls.foto(registro)
        registrar_cambio(
            usuario=usuario,
            corredor_id=registro.corredor_id,
            registro_id=registro.pk,
            accion="ELIMINACION",
            antes=antes,
            despues=None,
        )
        registro.delete()
