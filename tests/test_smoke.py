def test_paquete_importable():
    import grid_core

    assert grid_core.__version__ == "0.1.0"
