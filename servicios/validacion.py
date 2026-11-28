import csv
import io
import re
from datetime import date
from decimal import Decimal
from typing import ClassVar

from calificaciones.models import Instrumento
from servicios.calculo import CalculadoraFactores


class ValidadorCarga:
    limite = 10_000_000
    max_filas = 20_000
    mercados: ClassVar = {"AC": "Acciones", "CF": "CFI", "FM": "Fondos mutuos"}
    claves = (
        "mercado",
        "instrumento",
        "ejercicio",
        "fecha_pago",
        "secuencia_evento",
        "numero_dividendo",
        "descripcion",
    )

    @classmethod
    def cabecera(cls, tipo):
        return (
            *cls.claves,
            *(
                f"monto_{i}" if tipo == "montos" and i <= 19 else f"factor_{i}"
                for i in range(8, 38)
            ),
            "isfut",
        )

    @classmethod
    def leer(cls, contenido, tipo):
        if len(contenido) > cls.limite:
            raise ValueError("El tamaño máximo es 10 MB.")
        if tipo not in ("factores", "montos"):
            raise ValueError("Selecciona montos o factores.")
        try:
            lector = csv.reader(
                io.StringIO(contenido.decode("utf-8-sig"), newline=""),
                delimiter=";",
                strict=True,
            )
            cabecera = cls.cabecera(tipo)
            if tuple(next(lector, [])) != cabecera:
                raise ValueError(
                    "Se requieren los 38 encabezados de la plantilla en el orden indicado."
                )
            instrumentos = {
                (m, c): pk
                for m, c, pk in Instrumento.objects.values_list(
                    "mercado__nombre", "codigo", "pk"
                )
            }
            filas = []
            vistos = set()
            for n, celdas in enumerate(lector, 1):
                try:
                    if n > cls.max_filas:
                        raise ValueError("El archivo supera las 20.000 filas de datos.")
                    if len(celdas) != 38:
                        raise ValueError("Se esperaban 38 columnas.")
                    (
                        mercado,
                        codigo,
                        ejercicio,
                        fecha,
                        secuencia,
                        dividendo,
                        descripcion,
                    ) = celdas[:7]
                    if not re.fullmatch(r"[A-Z]{2}", mercado):
                        raise ValueError("mercado debe tener dos letras.")
                    if not re.fullmatch(r"[\w][\w. -]{0,39}", codigo):
                        raise ValueError("instrumento inválido.")
                    instrumento = instrumentos.get(
                        (cls.mercados.get(mercado, mercado), codigo)
                    )
                    if instrumento is None:
                        raise ValueError("Instrumento desconocido en ese mercado.")
                    if not re.fullmatch(r"[1-9][0-9]{3}", ejercicio):
                        raise ValueError("ejercicio debe tener cuatro dígitos.")
                    if not re.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", fecha):
                        raise ValueError("fecha_pago debe usar DD-MM-AAAA.")
                    dia, mes, anio = map(int, fecha.split("-"))
                    if (
                        not re.fullmatch(r"[0-9]{1,10}", secuencia)
                        or not 10000 < int(secuencia) <= 2147483647
                    ):
                        raise ValueError("secuencia_evento fuera de rango.")
                    clave = (
                        instrumento,
                        int(ejercicio),
                        date(anio, mes, dia),
                        int(secuencia),
                    )
                    if clave in vistos:
                        raise ValueError("Evento repetido en el archivo.")
                    vistos.add(clave)
                    metadata = {}
                    if dividendo:
                        if (
                            not re.fullmatch(r"[0-9]{1,10}", dividendo)
                            or int(dividendo) > 2147483647
                        ):
                            raise ValueError("numero_dividendo inválido.")
                        metadata["numero_dividendo"] = int(dividendo)
                    if descripcion:
                        if (
                            len(descripcion) > 200
                            or descripcion.lstrip().startswith(("=", "+", "-", "@"))
                            or not descripcion.isprintable()
                        ):
                            raise ValueError("descripcion inválida.")
                        metadata["descripcion"] = descripcion
                    if celdas[-1]:
                        if celdas[-1] not in ("0", "1"):
                            raise ValueError("isfut debe ser 0 o 1.")
                        metadata["isfut"] = celdas[-1] == "1"
                    valores = {}
                    for c, dato in enumerate(celdas[7:37], 8):
                        if not dato:
                            continue
                        if not re.fullmatch(r"[0-9]{1,14}(?:[.,][0-9]{1,8})?", dato):
                            raise ValueError(f"Decimal inválido en {cabecera[c - 1]}.")
                        valores[c] = Decimal(dato.replace(",", "."))
                    if tipo == "montos":
                        montos = {c: v for c, v in valores.items() if c <= 19}
                        calculados = CalculadoraFactores.calcular_montos(montos)
                        factores = {
                            c: calculados[c] if c <= 19 else v
                            for c, v in valores.items()
                        }
                        factores = CalculadoraFactores.validar_factores(
                            factores, calculados=True, completar=False
                        )
                    else:
                        factores = CalculadoraFactores.validar_factores(
                            valores, completar=False
                        )
                    filas.append((clave, codigo, factores, valores, metadata))
                except ValueError as exc:
                    raise ValueError(f"Fila {n} de datos: {exc}") from exc
        except (UnicodeDecodeError, csv.Error) as exc:
            raise ValueError("CSV ilegible. Usa UTF-8 y punto y coma.") from exc
        if not filas:
            raise ValueError("El archivo no contiene filas de datos.")
        return filas
