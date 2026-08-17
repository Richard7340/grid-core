"""Qué tiene que poner un proyecto por acceder a la red, y de qué forma.

"¿Cuánto aval me piden?" ya no tiene una respuesta única. Desde el 22 de marzo de 2026 hay
dos instrumentos distintos, y la diferencia entre ellos no es contable sino de caja:

- Una **garantía** (art. 23.1 del RD 1183/2020, 40 €/kW) se puede constituir en efectivo,
  con aval bancario o con seguro de caución. El promotor elige. Con póliza no inmoviliza
  capital: paga una prima anual. Por eso el motor no puede tratarla como capital muerto.
- Una **prestación mensual** (art. 11 del RDL 7/2026) no admite forma alguna. Es un pago
  recurrente desde que se obtienen los permisos hasta que arranca la actividad.

Y lo que decide cuál te toca NO es la tecnología sino la **naturaleza jurídica**: una
fotovoltaica y un electrolizador pueden tener la misma potencia y regímenes opuestos,
porque uno produce y el otro consume. La ley del sector eléctrico clasifica sujetos, no
tecnologías, y ahí está la frontera que importa.

⚠️ Una laguna que conviene tener presente: el almacenamiento es SUJETO de la Ley 24/2013
(art. 6.1.h) pero no aparece entre las actividades del art. 1.2, ni entre las
autorizaciones del art. 53.1, ni en el reparto competencial del art. 3.13. Todo su régimen
descansa en una asimilación reglamentaria (art. 115.4 del RD 1955/2000), no en la ley.
"""

from dataclasses import dataclass

# Qué es cada etiqueta nuestra a ojos de la ley. Es lo que decide el régimen.
NATURALEZA = {
    "FV": "produccion",
    "EOL": "produccion",
    "BESS_HIB": "hibridacion",
    "BESS": "almacenamiento",
    "H2": "demanda",
    "DC": "demanda",
}

GARANTIA_GENERACION_EUR_KW = 40
GARANTIA_HIBRIDACION_EUR_KW = 20

# Por debajo de 1 kV no hay ni régimen de autorización de instalaciones eléctricas
# (art. 111.6 del RD 1955/2000) ni prestación por reserva de capacidad.
TENSION_MINIMA_KV = 1.0

# Exención de garantía en autoconsumo, salvo que la agrupación supere 1 MW.
AUTOCONSUMO_EXENTO_MW = 0.1
AGRUPACION_QUE_ROMPE_LA_EXENCION_MW = 1.0

CALCULO_PRESTACION = (
    "Término de potencia del peaje P1 del segmento tarifario multiplicado por un factor k. "
    "Factores transitorios (DT 1ª del RDL 7/2026): 6.1TD = 0,4 · 6.2TD = 0,6 · 6.3TD = 1,0 "
    "· 6.4TD = 1,5, incrementados cada seis meses desde la obtención del permiso. Exención "
    "los tres primeros meses. Se minora contra peajes al 100% el primer año y al 80% desde "
    "el segundo, así que no se pierde entero: se adelanta."
)

AVISO_ALMACENAMIENTO = (
    "Un almacenamiento que inyecta a la red tiene DOS permisos, uno por su condición de "
    "generación y otro por la de demanda (art. 26.6 del RD 1183/2020). Aquí se refleja la "
    "obligación de la vertiente de DEMANDA, que es la que cambió en marzo de 2026. Si "
    "además debe depositar la garantía de generación no está resuelto en el texto leído: "
    "confírmese antes de cerrar un modelo financiero."
)

AVISO_HIBRIDACION = (
    "La hibridación solo actualiza el permiso existente: no se solicita uno nuevo, no se "
    "aplica prelación temporal y puede pedirse incluso en nudos con capacidad otorgable "
    "NULA (art. 8.1.d). A cambio, la tecnología que ya tenía los permisos no puede bajar "
    "del 40% de la capacidad de acceso otorgada (art. 27.3.e)."
)


@dataclass
class ObligacionEconomica:
    """Lo que hay que poner, de qué forma, y con qué efecto en la caja."""

    tecnologia: str
    naturaleza: str
    tipo: str  # garantia | prestacion_mensual | exento
    norma: str
    articulo: str
    importe_eur_kw: float | None = None
    potencia_mw: float | None = None
    admite_poliza: bool = False
    efecto_financiero: str = ""
    como_se_calcula: str = ""
    aviso: str = ""

    @property
    def importe_total_eur(self) -> float | None:
        """Solo tiene sentido cuando hay un €/kW cerrado; la prestación no lo tiene."""
        if self.importe_eur_kw is None or self.potencia_mw is None:
            return None
        return self.importe_eur_kw * self.potencia_mw * 1000


def obligacion_economica(
    tecnologia: str,
    potencia_mw: float,
    tension_kv: float | None = None,
    es_autoconsumo: bool = False,
    agrupacion_mw: float | None = None,
) -> ObligacionEconomica:
    """Qué obligación económica de acceso le corresponde a un proyecto."""
    naturaleza = NATURALEZA.get(tecnologia, "produccion")

    # Por debajo de 1 kV no hay régimen: ni autorización ni prestación.
    if tension_kv is not None and tension_kv < TENSION_MINIMA_KV:
        return ObligacionEconomica(
            tecnologia=tecnologia,
            naturaleza=naturaleza,
            tipo="exento",
            norma="RD 1955/2000",
            articulo="art. 111.6: quedan excluidas del régimen de autorización las "
            "instalaciones de tensión inferior a 1 kV",
            potencia_mw=potencia_mw,
            efecto_financiero="ninguno",
        )

    if naturaleza in ("demanda", "almacenamiento"):
        return ObligacionEconomica(
            tecnologia=tecnologia,
            naturaleza=naturaleza,
            tipo="prestacion_mensual",
            norma="RDL 7/2026, de 20 de marzo (deroga el art. 23 bis del RD 1183/2020)",
            articulo="art. 11",
            potencia_mw=potencia_mw,
            admite_poliza=False,
            efecto_financiero="gasto_recurrente",
            como_se_calcula=CALCULO_PRESTACION,
            aviso=AVISO_ALMACENAMIENTO if naturaleza == "almacenamiento" else "",
        )

    # Autoconsumo pequeño: exento, salvo que la agrupación supere 1 MW. Sin ese límite
    # bastaría trocear una planta en módulos de 100 kW para no depositar nada.
    if es_autoconsumo and potencia_mw <= AUTOCONSUMO_EXENTO_MW:
        supera = (agrupacion_mw or 0) > AGRUPACION_QUE_ROMPE_LA_EXENCION_MW
        if not supera:
            return ObligacionEconomica(
                tecnologia=tecnologia,
                naturaleza=naturaleza,
                tipo="exento",
                norma="RD 1183/2020",
                articulo="art. 23.2.b): exentas las asociadas a autoconsumo con excedentes "
                "de potencia instalada no superior a 100 kW, salvo agrupación superior a 1 MW",
                potencia_mw=potencia_mw,
                efecto_financiero="ninguno",
            )

    es_hibridacion = naturaleza == "hibridacion"
    return ObligacionEconomica(
        tecnologia=tecnologia,
        naturaleza=naturaleza,
        tipo="garantia",
        norma="RD 1183/2020",
        articulo=(
            "arts. 27.6.c) y 28.2.a): reducción del 50%"
            if es_hibridacion
            else "art. 23.1: 40 €/kW instalado"
        ),
        importe_eur_kw=(
            GARANTIA_HIBRIDACION_EUR_KW if es_hibridacion else GARANTIA_GENERACION_EUR_KW
        ),
        potencia_mw=potencia_mw,
        # Una garantía admite efectivo, aval bancario o seguro de caución: el promotor
        # elige, y esa elección cambia si el dinero queda inmovilizado o se paga como prima.
        admite_poliza=True,
        efecto_financiero="a_eleccion_del_promotor",
        como_se_calcula="Importe fijo por kilovatio instalado.",
        aviso=AVISO_HIBRIDACION if es_hibridacion else "",
    )
