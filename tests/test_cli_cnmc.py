from grid_core.cli import construir_parser


def test_el_parser_acepta_cnmc():
    args = construir_parser().parse_args(["cnmc"])

    assert args.comando == "cnmc"
    assert args.gestor is None
    assert args.solo_validar is False


def test_cnmc_acepta_un_gestor_concreto():
    args = construir_parser().parse_args(["cnmc", "--gestor", "R1-001"])

    assert args.gestor == "R1-001"


def test_cnmc_acepta_solo_validar():
    args = construir_parser().parse_args(["cnmc", "--solo-validar"])

    assert args.solo_validar is True
