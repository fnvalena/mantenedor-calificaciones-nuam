"""Arma la comparación antes/después de un evento de auditoría para 'Ver detalle'.

Reglas:
- Un ingreso solo tiene 'despues': se muestran los valores nuevos.
- Una eliminación solo tiene 'antes': se muestran los últimos valores.
- Una modificación tiene ambos: se comparan campo a campo.
Un campo ausente en una instantánea (no estaba definido en ese momento) se
distingue de un campo presente con valor cero.
"""

CAMPOS = (
    ("ejercicio", "Ejercicio"),
    ("fecha_pago", "Fecha de pago"),
    ("secuencia_evento", "Secuencia"),
    ("numero_dividendo", "N.º de dividendo"),
    ("descripcion", "Descripción"),
    ("isfut", "ISFUT"),
    ("factor_actualizacion", "Factor de actualización"),
    ("valor_historico", "Valor histórico"),
)

_AUSENTE = object()


def _valor(foto, clave):
    if foto is None:
        return _AUSENTE
    return foto.get(clave, _AUSENTE)


def _construir_campos(antes, despues):
    filas = []
    for clave, etiqueta in CAMPOS:
        valor_antes = _valor(antes, clave)
        valor_despues = _valor(despues, clave)
        filas.append(
            {
                "etiqueta": etiqueta,
                "antes": None if valor_antes is _AUSENTE else valor_antes,
                "despues": None if valor_despues is _AUSENTE else valor_despues,
                "antes_ausente": valor_antes is _AUSENTE,
                "despues_ausente": valor_despues is _AUSENTE,
                "cambio": (
                    antes is not None
                    and despues is not None
                    and valor_antes != valor_despues
                ),
            }
        )
    return filas


def _factores_por_columna(foto):
    if foto is None:
        return {}
    return {f["columna"]: f for f in foto.get("factores", [])}


def _construir_factores(antes, despues):
    previos = _factores_por_columna(antes)
    nuevos = _factores_por_columna(despues)
    filas = []
    for columna in sorted(set(previos) | set(nuevos)):
        f_antes = previos.get(columna)
        f_despues = nuevos.get(columna)
        cambio = (
            antes is not None
            and despues is not None
            and (
                (f_antes or {}).get("factor") != (f_despues or {}).get("factor")
                or (f_antes or {}).get("monto") != (f_despues or {}).get("monto")
            )
        )
        filas.append(
            {
                "columna": columna,
                "factor_antes": f_antes.get("factor") if f_antes else None,
                "monto_antes": f_antes.get("monto") if f_antes else None,
                "factor_despues": f_despues.get("factor") if f_despues else None,
                "monto_despues": f_despues.get("monto") if f_despues else None,
                "antes_ausente": f_antes is None,
                "despues_ausente": f_despues is None,
                "cambio": cambio,
            }
        )
    return filas


def construir_detalle(registro):
    return {
        "campos": _construir_campos(registro.antes, registro.despues),
        "factores": _construir_factores(registro.antes, registro.despues),
    }
