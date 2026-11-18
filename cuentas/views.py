from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.contrib.auth.views import PasswordChangeView
from django.urls import reverse_lazy
from .forms import UsuarioCreationForm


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