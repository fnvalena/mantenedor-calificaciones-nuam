from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class Mercado(models.Model):
    nombre = models.CharField(max_length=30, unique=True)

    class Meta:
        db_table = "mercado"

    def __str__(self):
        return self.nombre


class Instrumento(models.Model):
    mercado = models.ForeignKey(Mercado, on_delete=models.PROTECT)
    codigo = models.CharField(max_length=20)
    nombre = models.CharField(max_length=120)

    class Meta:
        db_table = "instrumento"
        constraints = [
            models.UniqueConstraint(
                fields=["mercado", "codigo"], name="uq_instrumento_mercado_codigo"
            )
        ]

    def __str__(self):
        return f"{self.codigo} · {self.nombre}"


class Calificacion(models.Model):
    class Origen(models.TextChoices):
        SISTEMA = "SISTEMA", "Bolsa"
        MANUAL = "MANUAL", "Manual"
        CARGA = "CARGA", "Archivo"

    instrumento = models.ForeignKey(Instrumento, on_delete=models.PROTECT)
    # Apunta al Corredor (la casa de bolsa), no al Usuario que opera: así
    # todos los operadores de un mismo corredor comparten sus calificaciones.
    corredor = models.ForeignKey(
        "cuentas.Corredor", null=True, blank=True, on_delete=models.PROTECT
    )
    carga = models.ForeignKey(
        "cargas.CargaMasiva", null=True, blank=True, on_delete=models.PROTECT
    )
    ejercicio = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1000), MaxValueValidator(9999)]
    )
    fecha_pago = models.DateField()
    secuencia_evento = models.PositiveIntegerField()
    numero_dividendo = models.PositiveIntegerField(default=0)
    descripcion = models.CharField(max_length=200, blank=True)
    isfut = models.BooleanField(default=False)
    factor_actualizacion = models.DecimalField(
        max_digits=10, decimal_places=8, null=True, blank=True
    )
    valor_historico = models.DecimalField(
        max_digits=18, decimal_places=4, null=True, blank=True
    )
    origen = models.CharField(
        max_length=10, choices=Origen.choices, default=Origen.MANUAL
    )
    ultima_modificacion = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "calificacion"
        ordering = [
            "-ejercicio",
            "-fecha_pago",
            "instrumento__codigo",
            "secuencia_evento",
        ]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "corredor",
                    "instrumento",
                    "ejercicio",
                    "fecha_pago",
                    "secuencia_evento",
                ],
                name="uq_calificacion_corredor_evento",
            ),
            # Equivale a NULLS NOT DISTINCT también en SQLite de desarrollo.
            models.UniqueConstraint(
                fields=["instrumento", "ejercicio", "fecha_pago", "secuencia_evento"],
                condition=Q(corredor__isnull=True),
                name="uq_calificacion_bolsa_evento",
            ),
            models.CheckConstraint(
                condition=Q(ejercicio__gte=1000, ejercicio__lte=9999),
                name="ck_ejercicio_cuatro_digitos",
            ),
            models.CheckConstraint(
                condition=Q(corredor__isnull=True, origen="SISTEMA")
                | (
                    Q(
                        corredor__isnull=False,
                        origen__in=["MANUAL", "CARGA"],
                        secuencia_evento__gt=10000,
                    )
                ),
                name="ck_calificacion_dueno_origen",
            ),
        ]

    def clean(self):
        super().clean()
        if self.corredor_id and not self.corredor.activo:
            raise ValidationError({"corredor": "El corredor está inactivo."})


class CalificacionFactor(models.Model):
    calificacion = models.ForeignKey(
        Calificacion, on_delete=models.CASCADE, related_name="factores"
    )
    num_columna = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(8), MaxValueValidator(37)]
    )
    monto = models.DecimalField(
        max_digits=18,
        decimal_places=4,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal(0))],
    )
    factor = models.DecimalField(
        max_digits=9,
        decimal_places=8,
        validators=[MinValueValidator(Decimal(0)), MaxValueValidator(Decimal(1))],
    )

    class Meta:
        db_table = "calificacion_factor"
        ordering = ["num_columna"]
        constraints = [
            models.UniqueConstraint(
                fields=["calificacion", "num_columna"], name="uq_calificacion_columna"
            ),
            models.CheckConstraint(
                condition=Q(num_columna__gte=8, num_columna__lte=37),
                name="ck_columna_sii",
            ),
            models.CheckConstraint(
                condition=Q(factor__gte=0, factor__lte=1), name="ck_factor_maximo"
            ),
            models.CheckConstraint(
                condition=Q(monto__isnull=True)
                | Q(monto__gte=0, num_columna__gte=8, num_columna__lte=19),
                name="ck_monto_columna",
            ),
        ]
