"""Boletín de salud del dato.

Un nudo sin coordenadas no existe para el mapa ni para la prefactibilidad.
Los huecos se miden y se enseñan, no se disimulan.
"""

from dataclasses import dataclass


@dataclass
class Boletin:
    total: int
    sin_coordenadas: int
    sin_ccaa: int
    por_distribuidora: dict[str, int]

    @property
    def cobertura_coordenadas(self) -> float:
        if self.total == 0:
            return 0.0
        return (self.total - self.sin_coordenadas) * 100 / self.total

    def como_texto(self) -> str:
        lineas = [
            f"{self.total} subestaciones en la base",
            f"  sin coordenadas: {self.sin_coordenadas} "
            f"(cobertura {self.cobertura_coordenadas:.1f}%)",
            f"  sin CCAA: {self.sin_ccaa}",
            "  por distribuidora:",
        ]
        for codigo, cuantas in sorted(self.por_distribuidora.items()):
            lineas.append(f"    {codigo}: {cuantas}")
        return "\n".join(lineas)


def emitir_boletin(conn) -> Boletin:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT count(*), "
            "       count(*) FILTER (WHERE geom IS NULL), "
            "       count(*) FILTER (WHERE ccaa IS NULL OR ccaa = '') "
            "FROM red.subestacion"
        )
        total, sin_geom, sin_ccaa = cur.fetchone()

        cur.execute(
            "SELECT distribuidora, count(*) FROM red.subestacion GROUP BY distribuidora"
        )
        por_distribuidora = {fila[0]: fila[1] for fila in cur.fetchall()}

    return Boletin(
        total=total,
        sin_coordenadas=sin_geom,
        sin_ccaa=sin_ccaa,
        por_distribuidora=por_distribuidora,
    )
