from django.core.exceptions import ValidationError


class MaximumLengthValidator:
    def validate(self, password, user=None):
        if len(password) > 128:
            raise ValidationError(
                "La contraseña no puede superar 128 caracteres.",
                code="password_too_long",
            )

    def get_help_text(self):
        return "Tu contraseña debe tener como máximo 128 caracteres."
