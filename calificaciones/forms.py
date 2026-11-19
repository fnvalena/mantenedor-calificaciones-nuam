from decimal import Decimal

from django import forms

from servicios.calculo import CalculadoraFactores, ErrorCalculo

from .models import Calificacion, Mercado


class BusquedaForm(forms.Form):
    mercado = forms.ModelChoiceField(
        queryset=Mercado.objects.all(), required=False, empty_label="Todos los mercados"
    )
    origen = forms.ChoiceField(
        choices=[("", "Todos los orígenes"), *Calificacion.Origen.choices],
        required=False,
    )
    ejercicio = forms.IntegerField(
        min_value=1000, max_value=9999, required=False, label="Año tributario"
    )


class CalificacionForm(forms.ModelForm):
    modo = forms.ChoiceField(
        choices=[("montos", "Calcular desde montos"), ("factores", "Ingresar factores")]
    )

    class Meta:
        model = Calificacion
        fields = [
            "instrumento",
            "ejercicio",
            "fecha_pago",
            "secuencia_evento",
            "numero_dividendo",
            "descripcion",
            "isfut",
            "factor_actualizacion",
            "valor_historico",
        ]
        widgets = {
            "fecha_pago": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["secuencia_evento"].min_value = 10001
        for c in range(8, 20):
            self.fields[f"monto_{c}"] = forms.DecimalField(
                label=f"Monto {c}",
                max_digits=18,
                decimal_places=4,
                min_value=0,
                required=False,
                initial=Decimal(0),
            )
        for c in range(8, 38):
            self.fields[f"factor_{c}"] = forms.DecimalField(
                label=f"Factor {c}",
                max_digits=9,
                decimal_places=8,
                min_value=0,
                max_value=1,
                required=False,
                initial=Decimal(0),
            )
        if self.instance.pk and not self.is_bound:
            filas = list(self.instance.factores.all())
            self.initial["modo"] = (
                "montos" if any(f.monto is not None for f in filas) else "factores"
            )
            for fila in filas:
                self.initial[f"factor_{fila.num_columna}"] = fila.factor
                if fila.monto is not None:
                    self.initial[f"monto_{fila.num_columna}"] = fila.monto

    def clean(self):
        datos = super().clean()
        if datos.get("secuencia_evento", 10001) <= 10000:
            self.add_error(
                "secuencia_evento", "El evento del corredor debe ser mayor a 10.000."
            )
        if self.errors:
            return datos
        self.montos = {c: datos.get(f"monto_{c}") or Decimal(0) for c in range(8, 20)}
        self.factores = {
            c: datos.get(f"factor_{c}") or Decimal(0) for c in range(8, 38)
        }
        try:
            if datos.get("modo") == "montos":
                self.factores.update(CalculadoraFactores.calcular_montos(self.montos))
            self.factores = CalculadoraFactores.validar_factores(
                self.factores, calculados=datos.get("modo") == "montos"
            )
        except ErrorCalculo as exc:
            raise forms.ValidationError(str(exc)) from exc
        return datos

    @property
    def cabecera(self):
        return [self[n] for n in self.Meta.fields]

    @property
    def campos_montos(self):
        return [self[f"monto_{c}"] for c in range(8, 20)]

    @property
    def campos_factores(self):
        return [self[f"factor_{c}"] for c in range(8, 38)]
