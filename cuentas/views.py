from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST

from auditoria.consultas import puede_consultar_log
from servicios.auditoria import registrar_seguridad

from .forms import LoginForm, UsuarioCreationForm, UsuarioRoleForm
from .permisos import administrador_required, permission_required


@administrador_required
@permission_required("cuentas.add_usuario", raise_exception=True)
@transaction.atomic
def crear_usuario(request):
    if request.method == "POST":
        form = UsuarioCreationForm(request.POST)

        if form.is_valid():
            usuario = form.save(commit=False)
            usuario.debe_cambiar_clave = True
            usuario.corredor = form.cleaned_data["corredor"]
            usuario.save()
            usuario.groups.set([form.cleaned_data["rol"]])
            registrar_seguridad(request, "ALTA", afectado=usuario)

            messages.success(request, "La cuenta se creó correctamente.")
            return redirect("cuentas:crear_usuario")
    else:
        form = UsuarioCreationForm()

    return render(
        request,
        "cuentas/crear_usuario.html",
        {"form": form},
    )


@administrador_required
@permission_required("cuentas.view_usuario", raise_exception=True)
def listar_usuarios(request):
    from .models import Corredor

    Usuario = get_user_model()
    usuarios = Usuario.objects.select_related("corredor").prefetch_related(
        "groups"
    ).order_by("username")
    grupos = Group.objects.filter(name__in=("corredor", "administrador")).order_by(
        "name"
    )
    corredores = Corredor.objects.filter(activo=True)

    return render(
        request,
        "cuentas/lista_usuarios.html",
        {
            "usuarios": usuarios,
            "grupos": grupos,
            "corredores": corredores,
        },
    )


@administrador_required
@permission_required("cuentas.change_usuario", raise_exception=True)
@require_POST
@transaction.atomic
def cambiar_estado_usuario(request, usuario_id):
    Usuario = get_user_model()
    usuario = get_object_or_404(Usuario.objects.select_for_update(), pk=usuario_id)

    if usuario.pk == request.user.pk or usuario.is_superuser:
        messages.error(
            request,
            "No puedes cambiar el estado de esta cuenta.",
        )
        return redirect("cuentas:lista_usuarios")

    usuario.is_active = not usuario.is_active
    usuario.save(update_fields=["is_active"])
    registrar_seguridad(
        request,
        "ALTA" if usuario.is_active else "BAJA",
        afectado=usuario,
        detalle={"activo": usuario.is_active},
    )

    if usuario.is_active:
        messages.success(request, "La cuenta se activó correctamente.")
    else:
        messages.success(request, "La cuenta se desactivó correctamente.")

    return redirect("cuentas:lista_usuarios")


@administrador_required
@permission_required("cuentas.change_usuario", raise_exception=True)
@require_POST
@transaction.atomic
def cambiar_rol_usuario(request, usuario_id):
    Usuario = get_user_model()
    usuario = get_object_or_404(Usuario.objects.select_for_update(), pk=usuario_id)

    if usuario.pk == request.user.pk or usuario.is_superuser:
        messages.error(
            request,
            "No puedes cambiar el rol de esta cuenta.",
        )
        return redirect("cuentas:lista_usuarios")

    form = UsuarioRoleForm(request.POST)

    if form.is_valid():
        usuario.groups.set([form.cleaned_data["rol"]])
        usuario.corredor = form.cleaned_data["corredor"]
        usuario.save(update_fields=["corredor"])
        registrar_seguridad(
            request,
            "CAMBIO_ROL",
            afectado=usuario,
            detalle={"rol": form.cleaned_data["rol"].name},
        )
        messages.success(request, "El rol se actualizó correctamente.")
    else:
        messages.error(request, "El rol seleccionado no es válido.")

    return redirect("cuentas:lista_usuarios")


@login_required
def inicio(request):
    return render(
        request,
        "cuentas/inicio.html",
        {
            "es_administrador": request.user.is_superuser
            or request.user.groups.filter(name="administrador").exists(),
            "es_corredor": request.user.groups.filter(name="corredor").exists(),
            "puede_consultar_log": puede_consultar_log(request.user),
        },
    )


class CambiarClaveObligatorioView(PasswordChangeView):
    template_name = "registration/password_change_form.html"
    success_url = reverse_lazy("cuentas:inicio")

    @transaction.atomic
    def form_valid(self, form):
        response = super().form_valid(form)

        usuario = self.request.user
        usuario.debe_cambiar_clave = False
        usuario.save(update_fields=["debe_cambiar_clave"])
        registrar_seguridad(self.request, "CAMBIO_CLAVE")

        return response


class IniciarSesionView(LoginView):
    authentication_form = LoginForm
