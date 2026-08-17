"""Parcelas catastrales: lo que el sistema sabe de un trozo de suelo concreto.

El catastro da referencia, superficie y geometría de toda España, gratis y sin permisos.
Lo que NO da es si está en venta ni a qué precio: eso solo lo sabe quien la vende.

Por eso el precio vive aparte, como dato opcional con su origen. Una parcela sin precio se
puede evaluar igual —cabe o no cabe, está afectada o no, está a tal distancia del nudo— y
eso ya es la mayor parte del trabajo.
"""

import pytest

from grid_core.catastro.parcela import (
    Parcela,
    PrecioParcela,
    cabe_en,
    leer_parcelas_gml,
)

GML = """<FeatureCollection>
<cp:CadastralParcel gml:id="ES.SDGC.CP.001209800YJ08B">
  <cp:areaValue uom="m2">14077</cp:areaValue>
  <cp:geometry><gml:MultiSurface><gml:posList srsDimension="2">
    39.555224 -0.594177 39.555937 -0.593465 39.555224 -0.594177
  </gml:posList></gml:MultiSurface></cp:geometry>
  <cp:nationalCadastralReference>001209800YJ08B</cp:nationalCadastralReference>
</cp:CadastralParcel>
<cp:CadastralParcel gml:id="ES.SDGC.CP.46102A018000770000AB">
  <cp:areaValue uom="m2">250000</cp:areaValue>
  <cp:geometry><gml:MultiSurface><gml:posList srsDimension="2">
    39.5 -0.6 39.6 -0.5 39.5 -0.6
  </gml:posList></gml:MultiSurface></cp:geometry>
  <cp:nationalCadastralReference>46102A018000770000AB</cp:nationalCadastralReference>
</cp:CadastralParcel>
</FeatureCollection>"""


def test_lee_las_parcelas_con_su_referencia_y_superficie():
    parcelas = leer_parcelas_gml(GML)

    assert len(parcelas) == 2
    assert parcelas[0].superficie_m2 == 14077
    assert parcelas[0].referencia == "001209800YJ08B"


def test_la_superficie_tambien_en_hectareas():
    """Es como se habla de suelo para un proyecto."""
    parcelas = leer_parcelas_gml(GML)

    assert parcelas[1].superficie_ha == pytest.approx(25.0)


def test_una_parcela_nace_sin_precio():
    """El catastro no dice si está en venta: eso lo sabe quien la vende."""
    parcelas = leer_parcelas_gml(GML)

    assert parcelas[0].precio is None


def test_el_precio_llega_aparte_y_con_su_origen():
    """Sin saber de dónde sale un precio, no se puede ni actualizar ni defender."""
    precio = PrecioParcela(importe_eur=180_000, origen="portal inmobiliario", fecha="2026-08-17")

    assert precio.eur_por_ha(superficie_ha=25.0) == pytest.approx(7_200.0)
    assert precio.origen


def test_una_parcela_grande_cabe_para_un_proyecto_pequeno():
    parcela = Parcela(referencia="X", superficie_m2=250_000, geometria_wkt="")

    assert cabe_en(parcela, necesarias_ha=10.0) is True


def test_una_parcela_pequena_no_cabe():
    parcela = Parcela(referencia="X", superficie_m2=5_000, geometria_wkt="")

    assert cabe_en(parcela, necesarias_ha=10.0) is False


def test_se_pueden_juntar_varias_parcelas_contiguas():
    """Casi ningún proyecto cabe en una sola: se agrupan."""
    from grid_core.catastro.parcela import superficie_conjunta

    parcelas = [
        Parcela("A", 120_000, ""), Parcela("B", 90_000, ""), Parcela("C", 40_000, ""),
    ]

    assert superficie_conjunta(parcelas) == pytest.approx(25.0)
