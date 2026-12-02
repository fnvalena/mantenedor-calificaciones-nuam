from decimal import Decimal

import pytest

from servicios.calculo import CalculadoraFactores as C
from servicios.calculo import ErrorCalculo


def test_PU_01():
    assert C.calcular_factor("400000", "1000000") == Decimal("0.40000000")


def test_PU_02():
    assert C.calcular_factor("1000000", "1000000") == Decimal("1.00000000")


def test_PU_03():
    with pytest.raises(ErrorCalculo):
        C.calcular_factor("1", "0")


def test_PU_04():
    with pytest.raises(ErrorCalculo):
        C.calcular_factor("1200000", "1000000")


def test_PU_05():
    with pytest.raises(ErrorCalculo):
        C.validar_suma(["0.60", "0.50"])


def test_PU_06():
    assert C.validar_suma(["0.40", "0.25"]) == Decimal("0.65")


def test_PU_07():
    with pytest.raises(ErrorCalculo):
        C.calcular_factor("abc", "1000000")


def test_PU_08():
    assert C.calcular_factor("1", "3") == Decimal("0.33333333")


def test_reparto_por_mayores_restos():
    factores = C.calcular_montos({c: "1" for c in range(8, 14)})
    assert sum(factores.values()) == Decimal("1.00000000")
    assert factores[8] == factores[11] == Decimal("0.16666667")
    assert factores[12] == factores[13] == Decimal("0.16666666")
    with pytest.raises(ErrorCalculo):
        C.validar_suma(["0.6", "0.40000007"], calculados=True)


@pytest.mark.parametrize("valor", [0.2, "NaN", "Infinity", "-1", True])
def test_rechaza_valores_no_exactos_o_invalidos(valor):
    with pytest.raises(ErrorCalculo):
        C.calcular_factor(valor, "10")


def test_columnas_20_a_37_no_se_suman_como_renta():
    valores = C.validar_factores({8: "0.5", 20: "1", 37: "1"})
    assert valores[20] == 1


def test_rechaza_columna_y_precision_invalidas():
    for factores in ({7: "0.1"}, {38: "0.1"}, {8: "0.123456789"}):
        with pytest.raises(ErrorCalculo):
            C.validar_factores(factores)
