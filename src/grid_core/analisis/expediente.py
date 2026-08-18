"""El expediente de oportunidad: todo lo que el sistema sabe, y qué falta para decidir.

Es la pieza que junta el resto. Reúne la red, la normativa, los códigos técnicos, la
superficie implantable y la potencia que cabe, y responde la pregunta con la que empieza
cualquier operación: **¿qué hay aquí y qué me falta para saber si interesa?**

La segunda mitad de esa pregunta pesa tanto como la primera, y por eso ocupa la mitad del
módulo. El sistema NO trae CAPEX ni OPEX por defecto, y las horas equivalentes dependen de
la zona: sin esos tres datos no hay rentabilidad que calcular. Un expediente que devolviera
una TIR inventándolos sería peor que uno que no la devuelve, porque el número saldría con
el mismo aspecto que los que sí están respaldados y nadie sabría distinguirlos.

Así que aquí no hay ni un euro inventado. Lo que hay es una lista muy concreta de lo que
falta y de quién tiene que ponerlo.
"""

from dataclasses import dataclass, field

from grid_core.analisis.contexto import contexto_de
from grid_core.analisis.implantable import superficie_implantable
from grid_core.analisis.instalable import OCUPACION_POR_DEFECTO, potencia_instalable_mw
from grid_core.db import conectar

# Lo que hace falta para llegar a una TIR y el sistema no puede saber por su cuenta.
# «usuario» no es una excusa: es que ese dato depende de decisiones o de condiciones
# locales que nadie puede rellenar desde fuera sin inventárselas.
HUECOS_PARA_TIR = (
    {
        "dato": "horas equivalentes anuales",
        "quien": "usuario",
        "por_que": (
            "Dependen de la zona y de la tecnología, y varían mucho dentro de España. "
            "Poner un valor medio falsearía toda la energía y con ella la rentabilidad."
        ),
        "de_donde": "PVGIS o un estudio de recurso del emplazamiento",
    },
    {
        "dato": "capex por MW",
        "quien": "usuario",
        "por_que": (
            "El sistema no trae coste de inversión por defecto a propósito: depende del "
            "proveedor, del año y de la escala, y un valor de catálogo envejece en meses."
        ),
        "de_donde": "Ofertas de EPC del promotor",
    },
    {
        "dato": "opex anual por MW",
        "quien": "usuario",
        "por_que": "Mismo motivo que el capex: depende del contrato de O&M de cada uno.",
        "de_donde": "Contrato de operación y mantenimiento",
    },
    {
        "dato": "curva de precios futura",
        "quien": "usuario",
        "por_que": (
            "El sistema tiene el histórico de OMIE, que sirve para contrastar, pero una "
            "TIR se calcula contra precios FUTUROS y esos son una hipótesis, no un dato."
        ),
        "de_donde": "Curva forward o el precio de un PPA firmado",
    },
)


@dataclass
class Expediente:
    """Lo que hay en un punto y lo que falta para decidir sobre él."""

    lat: float
    lon: float
    tecnologia: str
    ocupacion: float
    contexto: object
    superficie_implantable_ha: float = 0.0
    potencia_instalable_mw: float = 0.0
    municipios_mirados: int = 0
    # Deliberadamente None mientras falten datos: ver HUECOS_PARA_TIR.
    tir: float | None = None
    faltan_para_tir: list = field(default_factory=list)
    avisos: str = ""

    @property
    def merece_la_pena_mirar(self) -> bool:
        """Si hay algo real detrás: red cerca y sitio donde ponerlo.

        No es un veredicto de viabilidad, que dependería de los datos que faltan. Es la
        criba mínima para no abrir un expediente donde no hay ni nudo ni superficie.
        """
        return bool(self.contexto.nudos) and self.potencia_instalable_mw > 0


def _municipios_del_entorno(conn, lat: float, lon: float, radio_km: float) -> list:
    """Los municipios con edificios cargados dentro del radio.

    Se filtra por los que TENEMOS, no por los que existen: si Catastro aún no se ha
    descargado ahí, ese municipio no aparece, y eso se dice en los avisos en vez de
    presentar la ausencia como si fuera terreno sin edificios.
    """
    # Se filtra PRIMERO por un cuadrado en grados, que usa el índice normal y descarta
    # el 99% de la tabla, y solo después se afina con la distancia real en geografía.
    # Sin ese filtro previo, el cast a geography deja el índice fuera de juego y la
    # consulta escanea los 700.000 edificios: media hora por llamada.
    grados = radio_km / 111.0  # un grado de latitud son ~111 km; sobra por longitud
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT municipio
            FROM catastro.edificio
            WHERE geom && ST_Expand(ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s)
              AND ST_DWithin(
                  geom::geography,
                  ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography,
                  %s
              )
            """,
            (lon, lat, grados, lon, lat, radio_km * 1000.0),
        )
        return [m for (m,) in cur.fetchall()]


def expediente_de(
    lat: float,
    lon: float,
    tecnologia: str = "FV",
    radio_km: float = 30.0,
    ocupacion: float = OCUPACION_POR_DEFECTO,
    uso: str = "3_industrial",
) -> Expediente:
    """Todo lo que el sistema sabe de este punto, y la lista de lo que falta.

    La potencia sale de la superficie implantable de los municipios del entorno que estén
    cargados. Si no hay ninguno, la potencia es cero y los avisos lo explican: cero puede
    significar «no hay sitio» o «no lo hemos mirado», y confundirlos sería el error de
    siempre.
    """
    # El contexto se pide primero SIN potencia porque todavía no se sabe cuánta cabe: eso
    # depende de la superficie, que se calcula abajo. El dictamen jurídico se añade después,
    # cuando ya hay una potencia real que dictaminar, porque la categoría de red y buena
    # parte de los avisos dependen precisamente del tamaño del proyecto.
    contexto = contexto_de(lat, lon, radio_km=radio_km)

    with conectar() as conn:
        municipios = _municipios_del_entorno(conn, lat, lon, radio_km)

        superficie = 0.0
        avisos_capas = ""
        for municipio in municipios:
            parcial = superficie_implantable(municipio=municipio, uso=uso, conn=conn)
            superficie += parcial.neta_m2 / 10_000.0
            avisos_capas = parcial.aviso

    potencia = potencia_instalable_mw(
        superficie_ha=superficie, tecnologia=tecnologia, ocupacion=ocupacion,
    )

    # Ahora sí hay potencia que dictaminar. Sin ella el dictamen saldría vacío, y un
    # expediente sin capa jurídica parecería completo sin serlo.
    if potencia > 0:
        contexto = contexto_de(
            lat, lon, radio_km=radio_km,
            tecnologia=tecnologia, potencia_mw=potencia,
        )

    avisos = [contexto.aviso, avisos_capas]
    if not municipios:
        avisos.append(
            "No hay ningún municipio con Catastro cargado en este radio: la superficie "
            "es cero porque NO SE HA MIRADO, no porque no haya sitio."
        )

    return Expediente(
        lat=lat, lon=lon, tecnologia=tecnologia, ocupacion=ocupacion,
        contexto=contexto,
        superficie_implantable_ha=superficie,
        potencia_instalable_mw=potencia,
        municipios_mirados=len(municipios),
        tir=None,
        faltan_para_tir=list(HUECOS_PARA_TIR),
        avisos=" ".join(a for a in avisos if a),
    )
