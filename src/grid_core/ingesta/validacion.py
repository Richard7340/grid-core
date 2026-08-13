"""Puerta de entrada del dato. Lo que no la pasa, no entra.

Un fichero defectuoso que se carga sin más contamina el histórico, y el histórico es
justo lo que da valor al sistema. Ante la duda, rechazar y avisar.
"""

CAIDA_MAXIMA = 0.20  # más de un 20% menos de filas que el mes anterior es sospechoso


class LoteInvalido(RuntimeError):
    """El lote no supera las comprobaciones y no debe entrar en la base."""


def validar(filas: int, filas_mes_anterior: int | None, columnas_ausentes: list[str]) -> None:
    if columnas_ausentes:
        raise LoteInvalido(
            "Faltan columnas obligatorias: " + ", ".join(sorted(columnas_ausentes))
        )

    if filas == 0:
        raise LoteInvalido("El fichero no trae ninguna fila de datos")

    if filas_mes_anterior:
        minimo = filas_mes_anterior * (1 - CAIDA_MAXIMA)
        if filas < minimo:
            raise LoteInvalido(
                f"Solo {filas} filas frente a {filas_mes_anterior} el mes anterior "
                f"(mínimo tolerado {minimo:.0f}). Probablemente la descarga esté rota; "
                "no se carga para no contaminar el histórico."
            )
