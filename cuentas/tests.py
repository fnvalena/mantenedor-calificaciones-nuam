from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from .models import Corredor


class CuentasVistasTests(TestCase):
    def setUp(self):
        Usuario = get_user_model()

        self.grupo_administrador, _ = Group.objects.get_or_create(name="administrador")
        self.grupo_corredor, _ = Group.objects.get_or_create(name="corredor")
        self.corredor_x = Corredor.objects.create(
            rut="76111222-3", razon_social="Corredora X"
        )

        self.administrador = Usuario.objects.create_user(
            username="admin_prueba",
            email="admin_prueba@example.com",
            password="ClaveSegura-2026!",
        )
        self.administrador.groups.add(self.grupo_administrador)

        self.corredor = Usuario.objects.create_user(
            username="corredor_prueba",
            email="corredor_prueba@example.com",
            password="ClaveSegura-2026!",
            corredor=self.corredor_x,
        )
        self.corredor.groups.add(self.grupo_corredor)

        self.usuario_objetivo = Usuario.objects.create_user(
            username="usuario_objetivo",
            email="objetivo@example.com",
            password="ClaveSegura-2026!",
            corredor=self.corredor_x,
        )
        self.usuario_objetivo.groups.add(self.grupo_corredor)

        self.client.force_login(self.administrador)

    def test_administrador_puede_ver_listado(self):
        respuesta = self.client.get(reverse("cuentas:lista_usuarios"))

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(
            respuesta,
            "cuentas/lista_usuarios.html",
        )
        self.assertContains(respuesta, "usuario_objetivo")

    def test_administrador_puede_crear_cuenta(self):
        respuesta = self.client.post(
            reverse("cuentas:crear_usuario"),
            {
                "username": "cuenta_nueva",
                "email": "nueva@example.com",
                "first_name": "Cuenta",
                "last_name": "Nueva",
                "password1": "ClaveSegura-2026!",
                "password2": "ClaveSegura-2026!",
                "rol": self.grupo_corredor.pk,
                "corredor": self.corredor_x.pk,
            },
        )

        self.assertEqual(respuesta.status_code, 302)

        Usuario = get_user_model()
        nueva_cuenta = Usuario.objects.get(username="cuenta_nueva")

        self.assertTrue(nueva_cuenta.debe_cambiar_clave)
        self.assertTrue(nueva_cuenta.groups.filter(pk=self.grupo_corredor.pk).exists())
        self.assertEqual(nueva_cuenta.corredor_id, self.corredor_x.pk)

    def test_crear_cuenta_corredor_sin_corredor_falla(self):
        respuesta = self.client.post(
            reverse("cuentas:crear_usuario"),
            {
                "username": "cuenta_sin_corredor",
                "email": "sincorredor@example.com",
                "first_name": "Cuenta",
                "last_name": "Suelta",
                "password1": "ClaveSegura-2026!",
                "password2": "ClaveSegura-2026!",
                "rol": self.grupo_corredor.pk,
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context["form"].errors.get("corredor"))
        Usuario = get_user_model()
        self.assertFalse(
            Usuario.objects.filter(username="cuenta_sin_corredor").exists()
        )

    def test_administrador_puede_cambiar_rol(self):
        respuesta = self.client.post(
            reverse(
                "cuentas:cambiar_rol_usuario",
                args=[self.usuario_objetivo.pk],
            ),
            {"rol": self.grupo_administrador.pk},
        )

        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(
            self.usuario_objetivo.groups.filter(pk=self.grupo_administrador.pk).exists()
        )
        self.assertFalse(
            self.usuario_objetivo.groups.filter(pk=self.grupo_corredor.pk).exists()
        )

    def test_administrador_puede_desactivar_y_activar_cuenta(self):
        url_estado = reverse(
            "cuentas:cambiar_estado_usuario",
            args=[self.usuario_objetivo.pk],
        )

        respuesta_desactivar = self.client.post(url_estado)
        self.usuario_objetivo.refresh_from_db()

        self.assertEqual(respuesta_desactivar.status_code, 302)
        self.assertFalse(self.usuario_objetivo.is_active)

        respuesta_activar = self.client.post(url_estado)
        self.usuario_objetivo.refresh_from_db()

        self.assertEqual(respuesta_activar.status_code, 302)
        self.assertTrue(self.usuario_objetivo.is_active)

    def test_corredor_no_puede_gestionar_cuentas(self):
        self.client.force_login(self.corredor)

        respuesta_listado = self.client.get(reverse("cuentas:lista_usuarios"))
        respuesta_creacion = self.client.post(
            reverse("cuentas:crear_usuario"),
            {},
        )
        respuesta_estado = self.client.post(
            reverse(
                "cuentas:cambiar_estado_usuario",
                args=[self.usuario_objetivo.pk],
            )
        )
        respuesta_rol = self.client.post(
            reverse(
                "cuentas:cambiar_rol_usuario",
                args=[self.usuario_objetivo.pk],
            ),
            {"rol": self.grupo_administrador.pk},
        )

        self.assertEqual(respuesta_listado.status_code, 403)
        self.assertEqual(respuesta_creacion.status_code, 403)
        self.assertEqual(respuesta_estado.status_code, 403)
        self.assertEqual(respuesta_rol.status_code, 403)

    def test_administrador_no_puede_cambiar_su_propia_cuenta(self):
        respuesta_estado = self.client.post(
            reverse(
                "cuentas:cambiar_estado_usuario",
                args=[self.administrador.pk],
            )
        )
        respuesta_rol = self.client.post(
            reverse(
                "cuentas:cambiar_rol_usuario",
                args=[self.administrador.pk],
            ),
            {"rol": self.grupo_corredor.pk},
        )

        self.administrador.refresh_from_db()

        self.assertEqual(respuesta_estado.status_code, 302)
        self.assertEqual(respuesta_rol.status_code, 302)
        self.assertTrue(self.administrador.is_active)
        self.assertTrue(
            self.administrador.groups.filter(pk=self.grupo_administrador.pk).exists()
        )
