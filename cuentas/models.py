from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    email = models.EmailField(max_length=120, unique=True)
    debe_cambiar_clave = models.BooleanField(default=False)
