import os

import pytest

from grid_core.db import conectar


@pytest.fixture
def conn():
    dsn = os.environ.get(
        "GRID_DSN",
        "postgresql://gridcore:gridcore@localhost:5434/gridcore",
    )
    with conectar(dsn) as c:
        yield c
