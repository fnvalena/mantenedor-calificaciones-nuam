# Validación de cargas CSV — Valentina

Fecha: 30 de noviembre de 2026  
Rama: `test/04-cargas-integracion-valentina`  
Commit de la corrección del nombre de la base temporal: `90710b6`

## Resultados

- `python -m pytest tests/test_cargas.py -q`: **12 passed** en 42,00 s. La prueba se ejecutó con MongoDB Atlas (`nuam-test`) y SQLite como base relacional local.
- `python -m pytest -q -rs`: **78 passed, 3 skipped** en 137,12 s.
- Las 3 pruebas omitidas están en `tests/test_postgresql.py` (líneas 26, 38 y 95). Todas indican `Requiere PostgreSQL real`.
- `.\scripts\postgres_local.ps1 -Pruebas` no pudo iniciar el entorno: `No se encuentra la instalación local de PostgreSQL para nuam`. Por tanto, las pruebas específicas de PostgreSQL no se ejecutaron y no se reportan como aprobadas.

## Rendimiento PR-01

Se midió la carga de 5.000 filas con factores 0,4 y 0,6. La prueba comprueba que el tiempo total sea menor a 5 s. Las tres ejecuciones pasaron:

| Ejecución | Previa (s) | Confirmación (s) | Total (s) |
|---|---:|---:|---:|
| 1 | 2,087 | 1,977 | 4,065 |
| 2 | 1,785 | 2,446 | 4,230 |
| 3 | 1,852 | 1,880 | 3,732 |
| Promedio | 1,908 | 2,101 | 4,009 |

Estas mediciones corresponden a **SQLite + MongoDB Atlas**; no son mediciones sobre PostgreSQL.

## Corrección aplicada

Se acortó el nombre de la base MongoDB temporal de pruebas para respetar el límite reportado por Atlas. El cambio limita el sufijo hexadecimal del UUID a 20 caracteres (`uuid4().hex[:20]`). Después del cambio, las 12 pruebas de `tests/test_cargas.py` y la suite completa pasaron, salvo las tres pruebas de PostgreSQL indicadas arriba.
