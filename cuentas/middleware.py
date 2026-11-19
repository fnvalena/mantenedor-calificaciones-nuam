from django.shortcuts import redirect
from django.utils.deprecation import MiddlewareMixin


class ForzarCambioClaveMiddleware(MiddlewareMixin):
    def process_view(self, request, view_func, view_args, view_kwargs):
        if (
            request.user.is_authenticated
            and request.user.debe_cambiar_clave
            and request.resolver_match.url_name
            not in {"cambiar_clave", "logout"}
        ):
            return redirect("cuentas:cambiar_clave")

        return None