"""Tests des entrées de menu d'importation, d'export et de statistiques."""

import shutil
from pathlib import Path

import pytest

from scolarite import menu
from scolarite.menu import ENTREES, boucle
from scolarite.registre import RegistreInscriptions
from scolarite.stockage_sqlite import StockageSqlite

DONNEES = Path(__file__).resolve().parent.parent / "donnees"


def lancer(monkeypatch: pytest.MonkeyPatch, saisies: list[str]) -> None:
    """Fait tourner le menu avec des saisies simulées, puis ferme la base."""
    reponses = iter(saisies)
    monkeypatch.setattr(menu, "_pause", lambda: None)
    monkeypatch.setattr(menu, "_effacer_ecran", lambda: None)
    monkeypatch.setattr("builtins.input", lambda _invite="": next(reponses))
    stockage = StockageSqlite(":memory:")
    try:
        boucle(RegistreInscriptions(stockage))
    finally:
        stockage.fermer()


def test_les_nouvelles_entrees_sont_dans_le_menu() -> None:
    assert {"12", "13", "14", "15"} <= set(ENTREES)


def test_import_statistiques_export_et_graphiques(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    shutil.copytree(DONNEES, tmp_path / "donnees")
    sorties = tmp_path / "sorties"
    lancer(
        monkeypatch,
        [
            "12", str(tmp_path / "donnees"),
            "14", "",
            "13", str(sorties / "bilan.csv"), "",
            "15", str(sorties), "",
            "0",
        ],
    )  # fmt: skip
    affichage = capsys.readouterr().out
    assert "versements.csv : " in affichage
    assert "Taux de recouvrement global" in affichage
    assert (sorties / "bilan.csv").is_file()
    assert (sorties / "versements_cumules.png").is_file()


def test_import_dossier_introuvable_affiche_un_message(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lancer(monkeypatch, ["12", str(tmp_path / "absent"), "0"])
    affichage = capsys.readouterr().out
    assert "Erreur : Fichier(s) manquant(s)" in affichage
    assert "Traceback" not in affichage


def test_statistiques_sans_donnees(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    lancer(monkeypatch, ["14", "", "0"])
    assert "Aucune inscription." in capsys.readouterr().out


def test_graphiques_sans_donnees_affichent_une_erreur(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lancer(monkeypatch, ["15", str(tmp_path), "", "0"])
    assert "Erreur : Aucun versement à représenter." in capsys.readouterr().out
