"""Tests du menu : saisies simulées, base temporaire."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from scolarite import menu
from scolarite.registre import RegistreInscriptions


def saisir(monkeypatch: pytest.MonkeyPatch, reponses: list[str]) -> None:
    """Simule les saisies successives de l'utilisateur."""
    flux: Iterator[str] = iter(reponses)
    monkeypatch.setattr("builtins.input", lambda _invite="": next(flux))


def test_parcours_complet(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    saisir(
        monkeypatch,
        [
            "1", "E001", "Moussa", "Ali",  # étudiant
            "4", "Informatique", "100000",  # filière
            "7", "E001", "1", "2026-2027",  # inscription
            "10", "1", "30000", "",  # versement (date du jour)
            "11", "1",  # versements
            "0",
        ],
    )
    menu.boucle(registre)
    sortie = capsys.readouterr().out
    assert "Étudiant ajouté" in sortie
    assert "Inscription n°1 créée" in sortie
    assert "Inscription validée" in sortie
    assert "reste 70 000 FCFA" in sortie


def test_saisie_incorrecte_ne_plante_pas(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    saisir(monkeypatch, ["abc", "4", "Droit", "beaucoup", "7", "E404", "1", "2026-2027", "0"])
    menu.boucle(registre)
    sortie = capsys.readouterr().out
    assert "Choix inconnu" in sortie
    assert "n'est pas un nombre entier" in sortie
    assert "Aucun étudiant" in sortie
    assert "Traceback" not in sortie


def test_fin_de_saisie_quitte_proprement(
    registre: RegistreInscriptions, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fin(_invite: str = "") -> str:
        raise EOFError

    monkeypatch.setattr("builtins.input", fin)
    menu.boucle(registre)


def test_main_avec_base_sqlite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("STOCKAGE", "sqlite")
    monkeypatch.setenv("SQLITE_CHEMIN", str(tmp_path / "m.db"))
    saisir(monkeypatch, ["0"])
    assert menu.main() == 0


def test_main_stockage_inconnu(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STOCKAGE", "mongodb")
    assert menu.main() == 1


def test_les_entrees_du_menu_sont_des_fonctions() -> None:
    actions: list[Callable[[RegistreInscriptions], None]] = [a for _, a in menu.ENTREES.values()]
    assert all(callable(a) for a in actions)
