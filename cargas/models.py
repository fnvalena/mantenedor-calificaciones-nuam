"""Contrato relacional para enlazar calificaciones y auditoría con una carga.

El procesamiento CSV y MongoDB se implementan en la rama de cargas.
"""

from django.conf import settings
from django.db import models


class CargaMasiva(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    tipo = models.CharField(
        max_length=10, choices=[("factores", "Factores"), ("montos", "Montos")]
    )
    nombre_archivo = models.CharField(max_length=255, blank=True)
    hash_sha256 = models.CharField(max_length=64)
    filas_ok = models.PositiveIntegerField(default=0)
    filas_error = models.PositiveIntegerField(default=0)
    fecha_hora = models.DateTimeField(auto_now_add=True)
    id_documento_mongo = models.CharField(max_length=24, null=True, blank=True)

    class Meta:
        db_table = "carga_masiva"
