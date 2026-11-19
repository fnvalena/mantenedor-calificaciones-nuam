from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.contrib.auth.views import PasswordChangeView
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST

from .forms import UsuarioCreationForm, UsuarioRoleForm


@login_required
def crear_usuario(request):
    es_administrador = request.user.groups.filter(
        name="administrador"
    ).exists()

    if not (request.user.is_superuser or es_administrador):
        return HttpResponseForbidden(
            "No tienes permiso para gestionar cuentas."
        )

    if request.method == "POST":
        form = UsuarioCreationForm(request.POST)

        if form.is_valid():
            usuario = form.save(commit=False)
            usuario.debe_cambiar_clave = True
            usuario.save()
            usuario.groups.set([form.cleaned_data["rol"]])

            messages.success(request, "La cuenta se creó correctamente.")
            return redirect("cuentas:crear_usuario")
    else:
        form = UsuarioCreationForm()

    return render(
        request,
        "cuentas/crear_usuario.html",
        {"form": form},
    )


@login_required
def listar_usuarios(request):
    es_administrador = request.user.groups.filter(
        name="administrador"
    ).exists()

    if not (request.user.is_superuser or es_administrador):
        return HttpResponseForbidden(
            "No tienes permiso para gestionar cuentas."
        )

    Usuario = get_user_model()
    usuarios = Usuario.objects.prefetch_related("groups").order_by("username")
    grupos = Group.objects.filter(
        name__in=("corredor", "administrador")
    ).order_by("name")

    return render(
        request,
        "cuentas/lista_usuarios.html",
        {
            "usuarios": usuarios,
            "grupos": grupos,
        },
    )


@login_required
@require_POST
def cambiar_estado_usuario(request, usuario_id):
    es_administrador = request.user.groups.filter(
        name="administrador"
    ).exists()

    if not (request.user.is_superuser or es_administrador):
        return HttpResponseForbidden(
            "No tienes permiso para gestionar cuentas."
        )

    Usuario = get_user_model()
    usuario = get_object_or_404(Usuario, pk=usuario_id)

    if usuario.pk == request.user.pk or usuario.is_superuser:
        messages.error(
            request,
            "No puedes cambiar el estado de esta cuenta.",
        )
        return redirect("cuentas:lista_usuarios")

    usuario.is_active = not usuario.is_active
    usuario.save(update_fields=["is_active"])

    if usuario.is_active:
        messages.success(request, "La cuenta se activó correctamente.")
    else:
        messages.success(request, "La cuenta se desactivó correctamente.")

    return redirect("cuentas:lista_usuarios")


@login_required
@require_POST
def cambiar_rol_usuario(request, usuario_id):
    es_administrador = request.user.groups.filter(
        name="administrador"
    ).exists()

    if not (request.user.is_superuser or es_administrador):
        return HttpResponseForbidden(
            "No tienes permiso para gestionar cuentas."
        )

    Usuario = get_user_model()
    usuario = get_object_or_404(Usuario, pk=usuario_id)

    if usuario.pk == request.user.pk or usuario.is_superuser:
        messages.error(
            request,
            "No puedes cambiar el rol de esta cuenta.",
        )
        return redirect("cuentas:lista_usuarios")

    form = UsuarioRoleForm(request.POST)

    if form.is_valid():
        usuario.groups.set([form.cleaned_data["rol"]])
        messages.success(request, "El rol se actualizó correctamente.")
    else:
        messages.error(request, "El rol seleccionado no es válido.")

    return redirect("cuentas:lista_usuarios")


@login_required
def inicio(request):
    return render(request, "cuentas/inicio.html")


class CambiarClaveObligatorioView(PasswordChangeView):
    template_name = "registration/password_change_form.html"
    success_url = reverse_lazy("cuentas:inicio")

    def form_valid(self, form):
        response = super().form_valid(form)

        usuario = self.request.user
        usuario.debe_cambiar_clave = False
        usuario.save(update_fields=["debe_cambiar_clave"])

        return response