"""Contraste de lo que ya tenemos cargado con el servicio público de la CNMC.

Sirve para dos cosas: validar de forma cruzada lo que ya cargamos de las distribuidoras
que sí publican web, y datar lo que trae la CNMC de las que no publican (i-DE, Viesgo,
E-Redes), porque su servicio no dice de qué periodo son sus datos: no hay campo de
fecha, solo la capa de capacidad. Se data comparando sus valores con los de un periodo
que sí conocemos y viendo con cuál coincide.
"""

from dataclasses import dataclass

from grid_core.ingesta.reconciliacion import _clave_nombre

CAMPO_COMPARADO = "CAP_DISPONIBLE"


@dataclass
class Contraste:
    gestor: str
    periodo: str
    comparados: int
    coinciden: int
    discrepan: int
    solo_nuestro: int
    solo_cnmc: int

    @property
    def acuerdo(self) -> float:
        """Porcentaje de valores idénticos."""
        if self.comparados == 0:
            return 0.0
        return 100.0 * self.coinciden / self.comparados


def _nuestro(conn, gestor: str, periodo: str, servicio: str) -> dict:
    """Lo que ya tenemos de ese gestor y periodo, indexado por (nombre, tensión)."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT s.nombre, s.tension_kv, c.disponible_mw "
            "FROM red.subestacion s "
            "JOIN red.capacidad c ON c.entidad_id = s.id AND c.entidad_tipo = 'rdd' "
            "WHERE s.distribuidora = %s AND c.periodo = %s AND c.servicio = %s",
            (gestor, periodo, servicio),
        )
        return {
            _clave_nombre(nombre, float(tension) if tension is not None else None): disponible
            for nombre, tension, disponible in cur.fetchall()
        }


def _de_la_cnmc(filas_cnmc: list[dict]) -> dict:
    """Las filas de la CNMC, indexadas igual que `_nuestro`."""
    salida = {}
    for fila in filas_cnmc:
        tension = fila.get("NIVEL_TENSION")
        clave = _clave_nombre(
            fila.get("SUBESTACION"), float(tension) if tension is not None else None
        )
        salida[clave] = fila.get(CAMPO_COMPARADO)
    return salida


def contrastar(
    conn, filas_cnmc: list[dict], gestor: str, periodo: str,
    servicio: str = "gen", tolerancia: float = 0.01,
) -> Contraste:
    """Compara lo que la CNMC trae con lo que ya tenemos, emparejando por nombre y tensión."""
    nuestro = _nuestro(conn, gestor, periodo, servicio)
    cnmc = _de_la_cnmc(filas_cnmc)

    coinciden = discrepan = solo_nuestro = solo_cnmc = 0
    for clave in set(nuestro) | set(cnmc):
        en_nuestro = clave in nuestro
        en_cnmc = clave in cnmc
        if en_nuestro and en_cnmc:
            v1, v2 = nuestro[clave], cnmc[clave]
            if v1 is None and v2 is None:
                coinciden += 1
            elif v1 is None or v2 is None:
                discrepan += 1
            elif abs(float(v1) - float(v2)) <= tolerancia:
                coinciden += 1
            else:
                discrepan += 1
        elif en_nuestro:
            solo_nuestro += 1
        else:
            solo_cnmc += 1

    return Contraste(
        gestor=gestor, periodo=periodo, comparados=coinciden + discrepan,
        coinciden=coinciden, discrepan=discrepan,
        solo_nuestro=solo_nuestro, solo_cnmc=solo_cnmc,
    )


def _periodos_del_gestor(conn, gestor: str, servicio: str) -> list[str]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT DISTINCT c.periodo FROM red.capacidad c "
            "JOIN red.subestacion s ON s.id = c.entidad_id AND c.entidad_tipo = 'rdd' "
            "WHERE s.distribuidora = %s AND c.servicio = %s",
            (gestor, servicio),
        )
        return [fila[0] for fila in cur.fetchall()]


def datar_cnmc(
    conn, filas_cnmc: list[dict], gestor: str, servicio: str = "gen",
) -> tuple[str | None, float]:
    """De qué periodo son los datos de la CNMC, por comparación con lo que ya tenemos.

    Devuelve el periodo con mayor acuerdo y ese porcentaje. Si ningún periodo tiene
    con qué comparar, devuelve (None, 0.0).
    """
    mejor_periodo: str | None = None
    mejor_acuerdo = 0.0

    for periodo in _periodos_del_gestor(conn, gestor, servicio):
        resultado = contrastar(conn, filas_cnmc, gestor, periodo, servicio)
        if resultado.comparados == 0:
            continue
        if mejor_periodo is None or resultado.acuerdo > mejor_acuerdo:
            mejor_periodo = periodo
            mejor_acuerdo = resultado.acuerdo

    return mejor_periodo, mejor_acuerdo
