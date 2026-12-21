"""Fixtures communes : base SQLite temporaire."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from scolarite.registre import RegistreInscriptions
from scolarite.stockage_sqlite import StockageSqlite


@pytest.fixture
def base(tmp_path: Path) -> Iterator[StockageSqlite]:
    """Une base SQLite neuve dans un dossier temporaire."""
    stockage = StockageSqlite(str(tmp_path / "test.db"))
    yield stockage
    stockage.fermer()


@pytest.fixture
def registre(base: StockageSqlite) -> RegistreInscriptions:
    """Un registre branché sur la base temporaire."""
    return RegistreInscriptions(base)
