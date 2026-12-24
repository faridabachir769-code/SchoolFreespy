"""Tests des statistiques pandas et des graphiques Matplotlib."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from scolarite.bilan import LigneBilan, LigneVersement
from scolarite.erreurs import DonneeInvalideError
from scolarite.modeles import Etudiant, Filiere, StatutInscription
from scolarite.registre import RegistreInscriptions
from scolarite.statistiques import (
    calculer_statistiques,
    graphique_recouvrement,
    graphique_versements_cumules,
    produire_graphiques,
    tableau_par_filiere,
    taux_global,
    versements_cumules_par_mois,
)
from scolarite.stockage_sqlite import StockageSqlite


def ligne(filiere: str, frais: int, verse: int, annee: str = "2026-2027") -> LigneBilan:
    """Fabrique une ligne de bilan pour les tests."""
    return LigneBilan(
        1, "E1", "NOM", "Prenom", filiere, annee, StatutInscription.VALIDEE, frais, verse
    )


def versement(montant: int, jour: date) -> LigneVersement:
    """Fabrique un versement pour les tests."""
    return LigneVersement(1, "E1", "Informatique", "2026-2027", montant, jour)


@pytest.fixture
def registre() -> Iterator[RegistreInscriptions]:
    """Un registre avec deux filières, deux étudiants et trois versements."""
    stockage = StockageSqlite(":memory:")
    registre = RegistreInscriptions(stockage)
    informatique = stockage.enregistrer_filiere(Filiere("Informatique", 100_000))
    gestion = stockage.enregistrer_filiere(Filiere("Gestion", 200_000))
    stockage.enregistrer_etudiant(Etudiant("E1", "Garba", "Aicha"))
    stockage.enregistrer_etudiant(Etudiant("E2", "Kane", "Nasser"))
    assert informatique.id is not None
    assert gestion.id is not None
    premiere = registre.inscrire("E1", informatique.id, "2026-2027")
    seconde = registre.inscrire("E2", gestion.id, "2026-2027")
    assert premiere.id is not None
    assert seconde.id is not None
    registre.enregistrer_versement(premiere.id, 100_000, date(2026, 9, 10))
    registre.enregistrer_versement(seconde.id, 50_000, date(2026, 9, 20))
    registre.enregistrer_versement(seconde.id, 30_000, date(2026, 11, 5))
    yield registre
    stockage.fermer()


def test_tableau_par_filiere_calcule_du_percu_restant_et_taux() -> None:
    tableau = tableau_par_filiere(
        [ligne("Informatique", 100_000, 100_000), ligne("Informatique", 100_000, 0)]
        + [ligne("Gestion", 200_000, 50_000)]
    )
    informatique = tableau[tableau["filiere"] == "Informatique"].iloc[0]
    assert informatique["inscriptions"] == 2
    assert (informatique["du"], informatique["percu"], informatique["restant"]) == (
        200_000,
        100_000,
        100_000,
    )
    assert informatique["taux_recouvrement"] == 50.0
    gestion = tableau[tableau["filiere"] == "Gestion"].iloc[0]
    assert gestion["taux_recouvrement"] == 25.0


def test_tableau_vide_sans_inscription() -> None:
    tableau = tableau_par_filiere([])
    assert tableau.empty
    assert "taux_recouvrement" in tableau.columns
    assert taux_global(tableau) == 0.0


def test_taux_global() -> None:
    tableau = tableau_par_filiere([ligne("A", 100_000, 100_000), ligne("B", 300_000, 0)])
    assert taux_global(tableau) == 25.0


def test_statistiques_depuis_le_registre(registre: RegistreInscriptions) -> None:
    tableau = calculer_statistiques(registre)
    assert list(tableau["filiere"]) == ["Gestion", "Informatique"]
    assert list(tableau["percu"]) == [80_000, 100_000]
    assert list(tableau["restant"]) == [120_000, 0]


def test_statistiques_filtrees_par_annee(registre: RegistreInscriptions) -> None:
    assert calculer_statistiques(registre, "2026-2027")["inscriptions"].sum() == 2
    assert calculer_statistiques(registre, "2025-2026").empty


def test_cumul_par_mois_remplit_les_mois_sans_versement() -> None:
    cumuls = versements_cumules_par_mois(
        [
            versement(10_000, date(2026, 9, 3)),
            versement(5_000, date(2026, 9, 28)),
            versement(20_000, date(2026, 11, 2)),
        ]
    )
    assert list(cumuls["mois"]) == ["2026-09", "2026-10", "2026-11"]
    assert list(cumuls["total_mois"]) == [15_000, 0, 20_000]
    assert list(cumuls["cumul"]) == [15_000, 15_000, 35_000]


def test_cumul_sans_versement_est_vide() -> None:
    assert versements_cumules_par_mois([]).empty


def test_graphiques_sont_enregistres(registre: RegistreInscriptions, tmp_path: Path) -> None:
    fichiers = produire_graphiques(registre, tmp_path / "sorties")
    assert [fichier.name for fichier in fichiers] == [
        "versements_cumules.png",
        "taux_recouvrement.png",
    ]
    for fichier in fichiers:
        assert fichier.read_bytes().startswith(b"\x89PNG")


def test_graphiques_sans_donnees_refuses(tmp_path: Path) -> None:
    vide = tableau_par_filiere([])
    with pytest.raises(DonneeInvalideError):
        graphique_recouvrement(vide, tmp_path / "taux.png")
    with pytest.raises(DonneeInvalideError):
        graphique_versements_cumules(versements_cumules_par_mois([]), tmp_path / "cumul.png")
