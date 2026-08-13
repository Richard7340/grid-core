from grid_core.cli import construir_parser


def test_el_parser_acepta_ingerir():
    args = construir_parser().parse_args(["ingerir", "--fuente", "R1-299"])

    assert args.comando == "ingerir"
    assert args.fuente == "R1-299"
    assert args.periodo is None


def test_ingerir_acepta_un_periodo_concreto():
    args = construir_parser().parse_args(
        ["ingerir", "--fuente", "R1-002", "--periodo", "2026-08"]
    )

    assert args.periodo == "2026-08"


def test_ingerir_acepta_todas_las_fuentes():
    args = construir_parser().parse_args(["ingerir", "--todas"])

    assert args.todas is True


def test_el_parser_acepta_recuperar_historico():
    args = construir_parser().parse_args(["recuperar-historico", "--fuente", "R1-299"])

    assert args.comando == "recuperar-historico"
