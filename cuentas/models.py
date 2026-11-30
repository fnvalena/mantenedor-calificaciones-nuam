from django.contrib.auth.models import AbstractUser
from django.db import models


class Corredor(models.Model):
    """Entidad propia del corredor de bolsa (la "casa"), independiente de
    los usuarios que operan por su cuenta. Varios Usuario con rol
    "corredor" pueden pertenecer a un mismo Corredor y así compartir las
    calificaciones registradas para ese corredor (ver servicios.calificaciones)."""

    rut = models.CharField(max_length=12, unique=True)
    razon_social = models.CharField(max_length=150)
    activo = models.BooleanField(default=True)

    class Meta:
        db_table = "corredor"
        ordering = ["razon_social"]

    def __str__(self):
        return self.razon_social


class Usuario(AbstractUser):
    email = models.EmailField(max_length=120, unique=True)
    debe_cambiar_clave = models.BooleanField(default=False)
    # Solo se usa para el rol "corredor": identifica a qué corredor
    # pertenece este operador. Un administrador no tiene corredor.
    corredor = models.ForeignKey(
        Corredor,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="operadores",
    )
