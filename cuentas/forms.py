from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import Group

from .models import Usuario


class UsuarioCreationForm(UserCreationForm):
    rol = forms.ModelChoiceField(
        queryset=Group.objects.filter(name__in=("corredor", "administrador")),
        label="Rol",
        empty_label="Selecciona un rol",
    )

    class Meta(UserCreationForm.Meta):
        model = Usuario
        fields = ("username", "email", "first_name", "last_name")


class UsuarioRoleForm(forms.Form):
    rol = forms.ModelChoiceField(
        queryset=Group.objects.filter(name__in=("corredor", "administrador")),
        label="Rol",
        empty_label=None,
    )


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": "Usuario o contraseña incorrectos.",
        "inactive": "Usuario o contraseña incorrectos.",
    }
