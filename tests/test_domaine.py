"""Tests des modèles Étudiant et Inscription."""

import pytest

from scolarite.erreurs import DonneeInvalideError, ScolariteError
from scolarite.erreurs import InscriptionDoubleError, VersementTropEleveError
from scolarite.modeles import Etudiant, Inscription, StatutInscription

ANNEE = "2026-2027"


@pytest.fixture
def etudiant() -> Etudiant:
    """Un étudiant fictif."""
    return Etudiant("E001", "Moussa", "ali")


def test_etudiant_normalise_nom_et_prenom(etudiant: Etudiant) -> None:
    assert etudiant.nom == "MOUSSA"
    assert etudiant.prenom == "Ali"


@pytest.mark.parametrize(
    "matricule, nom, prenom",
    [("", "A", "B"), ("E1", "  ", "B"), ("E1", "A", "")],
)
def test_etudiant_refuse_champs_vides(matricule: str, nom: str, prenom: str) -> None:
    with pytest.raises(DonneeInvalideError):
        Etudiant(matricule, nom, prenom)


def test_propriete_refuse_modification_invalide(etudiant: Etudiant) -> None:
    with pytest.raises(DonneeInvalideError):
        etudiant.nom = ""
    assert etudiant.nom == "MOUSSA"


def test_etudiants_egaux_par_matricule() -> None:
    assert Etudiant("E1", "A", "B") == Etudiant("E1", "C", "D")


@pytest.mark.parametrize("annee", ["2026", "2026-2028", "abcd-efgh", ""])
def test_inscription_refuse_annee_invalide(etudiant: Etudiant, annee: str) -> None:
    with pytest.raises(DonneeInvalideError):
        Inscription(etudiant, 1, annee)


def test_inscription_refuse_filiere_non_entiere(etudiant: Etudiant) -> None:
    with pytest.raises(DonneeInvalideError):
        Inscription(etudiant, "INFO", ANNEE)  # type: ignore[arg-type]


def test_inscription_commence_en_attente(etudiant: Etudiant) -> None:
    inscription = Inscription(etudiant, 1, ANNEE)
    assert inscription.statut is StatutInscription.EN_ATTENTE
    assert inscription.matricule == "E001"


def test_libelles_des_statuts() -> None:
    assert StatutInscription.VALIDEE.libelle == "validée"
    assert StatutInscription("soldee") is StatutInscription.SOLDEE


def test_toutes_les_exceptions_derivent_de_la_base() -> None:
    assert issubclass(InscriptionDoubleError, ScolariteError)
    assert issubclass(DonneeInvalideError, ScolariteError)
    assert issubclass(VersementTropEleveError, ScolariteError)
