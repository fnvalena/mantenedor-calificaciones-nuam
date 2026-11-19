from decimal import Decimal

from django import forms

from servicios.calculo import CalculadoraFactores, ErrorCalculo

from .models import Calificacion, Mercado


class InstrumentoSelect(forms.Select):
    def create_option(
        self, name, value, label, selected, index, subindex=None, attrs=None
    ):
        opcion = super().create_option(
            name, value, label, selected, index, subindex, attrs
        )
        if hasattr(value, "instance"):
            opcion["attrs"]["data-mercado"] = value.instance.mercado.nombre
        return opcion


class BusquedaForm(forms.Form):
    mercado = forms.ModelChoiceField(
        queryset=Mercado.objects.all(), required=False, empty_label="Todos los mercados"
    )
    origen = forms.ChoiceField(
        choices=[
            ("", "Todos los orígenes"),
            ("CORREDOR", "Corredor"),
            *Calificacion.Origen.choices,
        ],
        required=False,
    )
    ejercicio = forms.IntegerField(
        min_value=1000, max_value=9999, required=False, label="Período Comercial"
    )

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)
        columnas = [
            (
                "ejercicio",
                "Ejercicio",
                forms.IntegerField(min_value=1000, max_value=9999, required=False),
            ),
            (
                "instrumento",
                "Instrumento",
                forms.CharField(required=False, max_length=120),
            ),
            (
                "fecha_pago",
                "Fecha Pago",
                forms.DateField(required=False, input_formats=["%d-%m-%Y", "%Y-%m-%d"]),
            ),
            (
                "descripcion",
                "Descripción",
                forms.CharField(required=False, max_length=200),
            ),
            (
                "secuencia_evento",
                "Secuencia Evento",
                forms.IntegerField(required=False, min_value=0),
            ),
            (
                "factor_actualizacion",
                "Factor de Actualización",
                forms.DecimalField(required=False, max_digits=10, decimal_places=8),
            ),
        ]
        columnas += [
            (
                f"factor_{c}",
                f"Factor-{c:02}",
                forms.DecimalField(
                    required=False, min_value=0, max_value=1, decimal_places=8
                ),
            )
            for c in range(8, 11)
        ]
        columnas += [
            (
                "isfut",
                "Acogido ISFUT",
                forms.ChoiceField(
                    required=False, choices=[("", "Todos"), ("1", "Sí"), ("0", "No")]
                ),
            ),
            (
                "origen",
                "Origen",
                forms.ChoiceField(
                    required=False, choices=self.fields["origen"].choices
                ),
            ),
        ]
        columnas += [
            (
                f"factor_{c}",
                f"Factor-{c:02}",
                forms.DecimalField(
                    required=False, min_value=0, max_value=1, decimal_places=8
                ),
            )
            for c in range(11, 38)
        ]
        self.columnas_tabla = []
        for nombre, etiqueta, campo in columnas:
            campo.label = etiqueta
            campo.widget.attrs.update(
                {"form": "busqueda", "aria-label": f"Filtrar {etiqueta}"}
            )
            self.fields[f"col_{nombre}"] = campo
            self.columnas_tabla.append((nombre, etiqueta))

    @property
    def filtros_columnas(self):
        return [
            (nombre, etiqueta, self[f"col_{nombre}"])
            for nombre, etiqueta in self.columnas_tabla
        ]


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
            "fecha_pago": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "instrumento": InstrumentoSelect(),
        }
        labels = {
            "instrumento": "Instrumento",
            "fecha_pago": "Fecha Pago",
            "secuencia_evento": "Secuencia Evento",
            "numero_dividendo": "Dividendo",
            "valor_historico": "Valor Histórico",
            "factor_actualizacion": "Factor de Actualización",
            "ejercicio": "Año",
            "descripcion": "Descripción",
        }

    def __init__(self, *args, **kwargs):
        self.solo_evento = kwargs.pop("solo_evento", False)
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)
        self.fields["secuencia_evento"].min_value = 10001
        self.fields["instrumento"].queryset = self.fields[
            "instrumento"
        ].queryset.select_related("mercado")
        for c in range(8, 20):
            self.fields[f"monto_{c}"] = forms.DecimalField(
                label=f"Monto-{c:02}",
                max_digits=18,
                decimal_places=4,
                min_value=0,
                required=False,
                initial="0.0000",
            )
        for c in range(8, 38):
            self.fields[f"factor_{c}"] = forms.DecimalField(
                label=f"Factor-{c:02}",
                max_digits=9,
                decimal_places=8,
                min_value=0,
                max_value=1,
                required=False,
                initial="0.00000000",
            )
        if self.instance.pk and not self.is_bound:
            filas = list(self.instance.factores.all())
            self.initial["modo"] = (
                "montos" if any(f.monto is not None for f in filas) else "factores"
            )
            for fila in filas:
                self.initial[f"factor_{fila.num_columna}"] = format(fila.factor, ".8f")
                if fila.monto is not None:
                    self.initial[f"monto_{fila.num_columna}"] = fila.monto

    def clean(self):
        datos = super().clean()
        if datos.get("secuencia_evento", 10001) <= 10000:
            self.add_error(
                "secuencia_evento", "El evento del corredor debe ser mayor a 10.000."
            )
        if self.errors or self.solo_evento:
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

    @property
    def grupos_factores(self):
        return [
            [self[f"factor_{c}"] for c in grupo]
            for grupo in (range(8, 20), range(20, 29), range(29, 38))
        ]
