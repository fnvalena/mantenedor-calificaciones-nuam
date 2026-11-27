import csv
import io
import re
from datetime import date

from calificaciones.models import Instrumento
from servicios.calculo import CalculadoraFactores, decimal_exacto


class ValidadorCarga:
    claves = ("mercado", "instrumento", "ejercicio", "fecha_pago", "secuencia_evento")
    limite = 8 * 1024 * 1024

    @classmethod
    def leer(cls, contenido, tipo):
        if len(contenido) > cls.limite:
            raise ValueError("El tamaño máximo es 8 MiB.")
        if tipo not in ("factores", "montos"):
            raise ValueError("Selecciona montos o factores.")
        try:
            texto = contenido.decode("utf-8-sig")
            lector = csv.reader(
                io.StringIO(texto, newline=""), delimiter=";", strict=True
            )
            cabecera = next(lector, [])
            prefijo, limite = ("monto_", 19) if tipo == "montos" else ("factor_", 37)
            columnas = {prefijo + str(n): n for n in range(8, limite + 1)}
            extras = set(cabecera) - set(cls.claves)
            if (
                len(set(cabecera)) != len(cabecera)
                or not set(cls.claves) <= set(cabecera)
                or not extras
                or not extras <= columnas.keys()
            ):
                raise ValueError(
                    "Revisa los encabezados obligatorios y las columnas de valores."
                )
            instrumentos = dict(
                ((m, c), pk)
                for m, c, pk in Instrumento.objects.values_list(
                    "mercado__nombre", "codigo", "pk"
                )
            )
            filas = []
            vistos = set()
            for n, celdas in enumerate(lector, 1):
                try:
                    if len(celdas) != len(cabecera):
                        raise ValueError("Cantidad de columnas incorrecta.")
                    fila = dict(zip(cabecera, celdas))
                    instrumento = instrumentos.get(
                        (fila["mercado"], fila["instrumento"])
                    )
                    if instrumento is None:
                        raise ValueError("El instrumento no existe en ese mercado.")
                    ejercicio = int(fila["ejercicio"])
                    secuencia = int(fila["secuencia_evento"])
                    fecha = date.fromisoformat(fila["fecha_pago"])
                    if (
                        not 1000 <= ejercicio <= 9999
                        or not 10000 < secuencia <= 2147483647
                    ):
                        raise ValueError("Ejercicio o secuencia fuera de rango.")
                    clave = (instrumento, ejercicio, fecha, secuencia)
                    if clave in vistos:
                        raise ValueError("Evento repetido en el archivo.")
                    vistos.add(clave)
                    valores = {}
                    for campo in extras:
                        dato = fila[campo].replace(",", ".")
                        if not re.fullmatch(r"[0-9]{1,14}(?:\.[0-9]{1,8})?", dato):
                            raise ValueError(f"Valor decimal inválido en {campo}.")
                        valores[columnas[campo]] = decimal_exacto(dato)
                    if tipo == "montos":
                        calculados = CalculadoraFactores.calcular_montos(valores)
                        factores = {c: calculados[c] for c in valores}
                    else:
                        calculados = CalculadoraFactores.validar_factores(valores)
                        factores = {c: calculados[c] for c in valores}
                    filas.append((clave, fila["instrumento"], factores, valores))
                except ValueError as exc:
                    raise ValueError(f"Fila {n} de datos: {exc}") from exc
        except (UnicodeDecodeError, csv.Error) as exc:
            raise ValueError(
                "CSV ilegible. Usa UTF-8 y separa los campos con punto y coma."
            ) from exc
        if not filas:
            raise ValueError("El archivo no contiene filas de datos.")
        return filas
