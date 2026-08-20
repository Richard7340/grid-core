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

# Por debajo de esta fracción de filas emparejadas, el contraste no dice nada y hay que
# decirlo así. El número sale de un caso real: i-DE emparejaba 2 filas de casi 3.000 y
# devolvía un 100% impecable, que se dio por bueno y llegó a papá como «cuadra con la
# CNMC». Un quinto de las filas es poco para presumir, pero es suficiente para que un
# desacuerdo sistemático se note; por debajo de ahí lo honesto es no opinar.
COBERTURA_MINIMA = 0.20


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
    def nuestro_total(self) -> int:
        """Todas las filas que teníamos, emparejaran o no."""
        return self.comparados + self.solo_nuestro

    @property
    def cnmc_total(self) -> int:
        return self.comparados + self.solo_cnmc

    @property
    def cobertura(self) -> float:
        """Qué fracción de las filas llegó siquiera a compararse.

        Se divide por el lado MÁS GRANDE a propósito. Medirla contra el pequeño la
        maquillaría: con 3.000 filas nuestras y 2 de la CNMC que emparejan, dividir por 2
        daría cobertura total y volveríamos justo al engaño que esto viene a cerrar.
        """
        mayor = max(self.nuestro_total, self.cnmc_total)
        return self.comparados / mayor if mayor else 0.0

    @property
    def concluyente(self) -> bool:
        """Si se ha comparado lo bastante como para que el porcentaje signifique algo."""
        return self.comparados > 0 and self.cobertura >= COBERTURA_MINIMA

    @property
    def acuerdo(self) -> float | None:
        """Porcentaje de valores idénticos, o None si el contraste no concluye.

        Devolver None y no un número es deliberado. Mientras esto daba 100.0 con dos filas
        emparejadas de tres mil, cualquiera que lo leyera veía un dato verificado. Un hueco
        obliga a mirar; un cien por cien tranquiliza. Quien llame tiene que enterarse.
        """
        if not self.concluyente:
            return None
        return 100.0 * self.coinciden / self.comparados

    @property
    def veredicto(self) -> str:
        """La frase que se puede leer sin interpretar nada."""
        if self.comparados == 0:
            return (
                f"NO CONCLUYENTE: no ha emparejado ni una fila "
                f"({self.nuestro_total} nuestras, {self.cnmc_total} de la CNMC). "
                f"No se ha comprobado nada."
            )
        if not self.concluyente:
            return (
                f"NO CONCLUYENTE: solo {self.comparados} filas emparejadas de "
                f"{self.nuestro_total} nuestras y {self.cnmc_total} de la CNMC "
                f"({self.cobertura:.1%}). De las emparejadas coinciden "
                f"{self.coinciden}, pero la muestra no autoriza a dar el dato por "
                f"verificado."
            )
        return (
            f"{self.acuerdo:.2f}% de acuerdo sobre {self.comparados} filas "
            f"({self.cobertura:.1%} de cobertura)"
        )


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

    Solo se miran los periodos CONCLUYENTES. Datar es elegir el de más acuerdo, y uno que
    empareja una fila de diez gana esa comparación con un 100% que no ha comprobado nada:
    el mes elegido así se arrastraría a la carga y quedaría escrito como si fuera un hecho.
    Sin cobertura no se data, y quien llama ya sabe qué hacer con un None.
    """
    mejor_periodo: str | None = None
    mejor_acuerdo = 0.0

    for periodo in _periodos_del_gestor(conn, gestor, servicio):
        resultado = contrastar(conn, filas_cnmc, gestor, periodo, servicio)
        if not resultado.concluyente:
            continue
        if mejor_periodo is None or resultado.acuerdo > mejor_acuerdo:
            mejor_periodo = periodo
            mejor_acuerdo = resultado.acuerdo

    return mejor_periodo, mejor_acuerdo
