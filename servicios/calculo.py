"""Reglas de HU-02; sin dependencias de Django ni aritmética binaria."""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext

OCHO_DECIMALES = Decimal("0.00000001")
TOLERANCIA_REDONDEO = Decimal("0.00000006")
COLUMNAS_MONTOS = range(8, 20)
COLUMNAS_FACTORES = range(8, 38)


class ErrorCalculo(ValueError):
    pass


def decimal_exacto(valor):
    if isinstance(valor, (float, bool)):
        raise ErrorCalculo("Usa números decimales, nunca float.")
    try:
        numero = Decimal(valor)
    except (InvalidOperation, TypeError, ValueError):
        raise ErrorCalculo("El valor debe ser numérico.") from None
    if not numero.is_finite() or numero < 0:
        raise ErrorCalculo("El valor debe ser finito y no negativo.")
    return numero


class CalculadoraFactores:
    @staticmethod
    def calcular_factor(monto, base):
        monto, base = decimal_exacto(monto), decimal_exacto(base)
        if base == 0:
            raise ErrorCalculo("El divisor no puede ser cero.")
        if monto > base:
            raise ErrorCalculo("El factor no puede superar 1.")
        try:
            with localcontext() as contexto:
                contexto.prec = 40
                return (monto / base).quantize(OCHO_DECIMALES, rounding=ROUND_HALF_UP)
        except InvalidOperation:
            raise ErrorCalculo("El valor está fuera del rango admitido.") from None

    @staticmethod
    def validar_suma(factores, *, calculados=False):
        valores = [decimal_exacto(f) for f in factores]
        if any(f > 1 for f in valores):
            raise ErrorCalculo("Ningún factor puede superar 1.")
        suma = sum(valores, Decimal(0))
        tolerancia = TOLERANCIA_REDONDEO if calculados else Decimal(0)
        if suma > 1 + tolerancia:
            raise ErrorCalculo("La suma de los factores 8 a 19 no puede superar 1.")
        return suma

    @classmethod
    def calcular_montos(cls, montos):
        if any(c not in COLUMNAS_MONTOS for c in montos):
            raise ErrorCalculo("Solo se admiten montos en las columnas 8 a 19.")
        valores = {c: decimal_exacto(montos.get(c, 0)) for c in COLUMNAS_MONTOS}
        for monto in valores.values():
            if monto >= Decimal(100000000000000) or monto.as_tuple().exponent < -4:
                raise ErrorCalculo("Los montos admiten 14 enteros y 4 decimales.")
        base = sum(valores.values(), Decimal(0))
        factores = {c: cls.calcular_factor(m, base) for c, m in valores.items()}
        cls.validar_suma(factores.values(), calculados=True)
        return factores

    @classmethod
    def validar_factores(cls, factores, *, calculados=False, completar=True):
        if not factores or any(c not in COLUMNAS_FACTORES for c in factores):
            raise ErrorCalculo("Se admiten factores de las columnas 8 a 37.")
        valores = {c: decimal_exacto(v) for c, v in factores.items()}
        for factor in valores.values():
            if factor > 1 or factor.as_tuple().exponent < -8:
                raise ErrorCalculo(
                    "Cada factor debe estar entre 0 y 1, con hasta 8 decimales."
                )
        cls.validar_suma(
            (v for c, v in valores.items() if c in COLUMNAS_MONTOS),
            calculados=calculados,
        )
        if completar:
            valores = {c: valores.get(c, Decimal(0)) for c in COLUMNAS_FACTORES}
        return {c: f.quantize(OCHO_DECIMALES) for c, f in valores.items()}
