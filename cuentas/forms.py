from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import Group

from .models import Corredor, Usuario


class _ValidaCorredorSegunRol:
    """Mixin común: si el rol elegido es "corredor", exige un Corredor;
    si es "administrador", no debe llevar uno (un administrador no opera
    calificaciones de ningún corredor en particular)."""

    def clean(self):
        datos = super().clean()
        rol = datos.get("rol")
        corredor = datos.get("corredor")
        if rol and rol.name == "corredor" and not corredor:
            self.add_error(
                "corredor", "Selecciona el corredor al que pertenece este operador."
            )
        if rol and rol.name == "administrador" and corredor:
            self.add_error(
                "corredor", "Un administrador no debe tener un corredor asignado."
            )
        return datos


class UsuarioCreationForm(_ValidaCorredorSegunRol, UserCreationForm):
    rol = forms.ModelChoiceField(
        queryset=Group.objects.filter(name__in=("corredor", "administrador")),
        label="Rol",
        empty_label="Selecciona un rol",
    )
    corredor = forms.ModelChoiceField(
        queryset=Corredor.objects.filter(activo=True),
        label="Corredor",
        required=False,
        empty_label="Selecciona un corredor",
    )

    class Meta(UserCreationForm.Meta):
        model = Usuario
        fields = ("username", "email", "first_name", "last_name")


class UsuarioRoleForm(_ValidaCorredorSegunRol, forms.Form):
    rol = forms.ModelChoiceField(
        queryset=Group.objects.filter(name__in=("corredor", "administrador")),
        label="Rol",
        empty_label=None,
    )
    corredor = forms.ModelChoiceField(
        queryset=Corredor.objects.filter(activo=True),
        label="Corredor",
        required=False,
        empty_label="Selecciona un corredor",
    )


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": "Usuario o contraseña incorrectos.",
        "inactive": "Usuario o contraseña incorrectos.",
    }
