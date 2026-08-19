from pathlib import Path

import pytest

from grid_core.cli import construir_parser, main

FIXTURE = Path(__file__).parent / "fixtures" / "master_v22_muestra.json"


def test_el_parser_acepta_migrar():
    args = construir_parser().parse_args(["migrar", "--master", "x.json"])

    assert args.comando == "migrar"
    assert args.master == "x.json"


def test_el_parser_acepta_salud():
    assert construir_parser().parse_args(["salud"]).comando == "salud"


@pytest.mark.db
def test_migrar_desde_la_cli(capsys):
    codigo = main(["migrar", "--master", str(FIXTURE), "--rehacer"])
    salida = capsys.readouterr().out

    assert codigo == 0
    assert "3 subestaciones" in salida


@pytest.mark.db
def test_salud_desde_la_cli(capsys):
    main(["migrar", "--master", str(FIXTURE), "--rehacer"])
    codigo = main(["salud"])
    salida = capsys.readouterr().out

    assert codigo == 0
    assert "sin coordenadas" in salida
