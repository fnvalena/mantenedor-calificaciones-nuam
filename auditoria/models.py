"""Base de bitácoras necesaria para los servicios transaccionales.

La consulta del log y el despliegue siguen siendo trabajo de la app auditoria.
"""

from django.conf import settings
from django.db import models


class RegistroLog(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    corredor = models.ForeignKey(
        "cuentas.Corredor", null=True, blank=True, on_delete=models.PROTECT
    )
    carga = models.ForeignKey(
        "cargas.CargaMasiva", null=True, blank=True, on_delete=models.PROTECT
    )
    registro_id = models.BigIntegerField(db_column="id_registro")
    accion = models.CharField(
        max_length=15,
        choices=[(x, x) for x in ("INGRESO", "MODIFICACION", "ELIMINACION")],
    )
    forma = models.CharField(
        max_length=10, choices=[("MANUAL", "Manual"), ("CARGA", "Carga")]
    )
    antes = models.JSONField(null=True, db_column="valores_antes")
    despues = models.JSONField(null=True, db_column="valores_despues")
    fecha_hora = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "log_auditoria"
        default_permissions = ("add", "view")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    accion__in=["INGRESO", "MODIFICACION", "ELIMINACION"]
                ),
                name="ck_log_accion",
            ),
            models.CheckConstraint(
                condition=models.Q(forma__in=["MANUAL", "CARGA"]), name="ck_log_forma"
            ),
        ]


LogAuditoria = RegistroLog


class LogSeguridad(models.Model):
    EVENTOS = (
        "LOGIN_OK",
        "LOGIN_FALLIDO",
        "BLOQUEO",
        "LOGOUT",
        "CAMBIO_CLAVE",
        "ALTA",
        "BAJA",
        "CAMBIO_ROL",
        "ACCESO_DENEGADO",
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.PROTECT,
        related_name="eventos_seguridad",
    )
    usuario_afectado = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.PROTECT,
        related_name="eventos_recibidos",
    )
    usuario_ingresado = models.CharField(max_length=150, blank=True)
    evento = models.CharField(max_length=20, choices=[(x, x) for x in EVENTOS])
    ip = models.CharField(max_length=45)
    detalle = models.JSONField(default=dict)
    fecha_hora = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "log_seguridad"
        default_permissions = ("add", "view")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    evento__in=[
                        "LOGIN_OK",
                        "LOGIN_FALLIDO",
                        "BLOQUEO",
                        "LOGOUT",
                        "CAMBIO_CLAVE",
                        "ALTA",
                        "BAJA",
                        "CAMBIO_ROL",
                        "ACCESO_DENEGADO",
                    ]
                ),
                name="ck_seguridad_evento",
            )
        ]
