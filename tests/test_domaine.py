"""Tests des modèles Étudiant et Inscription."""

import pytest

from scolarite.erreurs import (
    DonneeInvalideError,
    InscriptionDoubleError,
    ScolariteError,
    VersementTropEleveError,
)
from scolarite.modeles import Etudiant, Inscription, StatutInscription

ANNEE = "2026-2027"  # constante réutilisée dans plusieurs tests


@pytest.fixture
def etudiant() -> Etudiant:
    """Un étudiant fictif."""
    return Etudiant("E001", "Moussa", "ali")  # prénom volontairement en minuscules


def test_etudiant_normalise_nom_et_prenom(etudiant: Etudiant) -> None:
    # `assert` : le test échoue si la condition est fausse.
    assert etudiant.nom == "Moussa"  # majuscule initiale
    assert etudiant.prenom == "Ali"  # prénom avec majuscule initiale


@pytest.mark.parametrize(  # lance le même test 3 fois, avec 3 jeux de valeurs
    "matricule, nom, prenom",
    [("", "A", "B"), ("E1", "  ", "B"), ("E1", "A", "")],  # un champ vide à chaque fois
)
def test_etudiant_refuse_champs_vides(matricule: str, nom: str, prenom: str) -> None:
    with pytest.raises(DonneeInvalideError):  # le test réussit SEULEMENT si cette erreur est levée
        Etudiant(matricule, nom, prenom)


def test_propriete_refuse_modification_invalide(etudiant: Etudiant) -> None:
    with pytest.raises(DonneeInvalideError):
        etudiant.nom = ""  # appelle le setter, qui refuse
    assert etudiant.nom == "Moussa"  # l'ancienne valeur est conservée


@pytest.mark.parametrize(
    "nom, prenom",
    [
        ("Mou55a", "Ali"),  # chiffres dans le nom
        ("Moussa", "Al1"),  # chiffre dans le prénom
        ("Mou$sa", "Ali"),  # caractère spécial
        ("Moussa", "Ali!"),  # point d'exclamation
        ("   ", "Ali"),  # espaces seulement
    ],
)
def test_etudiant_refuse_chiffres_espaces_et_caracteres_speciaux(nom: str, prenom: str) -> None:
    with pytest.raises(DonneeInvalideError):
        Etudiant("E1", nom, prenom)


def test_etudiant_accepte_tiret_apostrophe_et_accents() -> None:
    e = Etudiant("E1", "n'diaye", "jean-pierre")
    assert (e.nom, e.prenom) == ("N'Diaye", "Jean-Pierre")
    assert Etudiant("E2", "éric", "zoé").prenom == "Zoé"


def test_etudiant_retire_les_espaces_autour() -> None:
    e = Etudiant("E1", "  moussa ", " ali  ")
    assert (e.nom, e.prenom) == ("Moussa", "Ali")


def test_etudiants_egaux_par_matricule() -> None:
    # Même matricule = même étudiant, même si le nom diffère.
    assert Etudiant("E1", "A", "B") == Etudiant("E1", "C", "D")


@pytest.mark.parametrize("annee", ["2026", "2026-2028", "abcd-efgh", ""])  # 4 années invalides
def test_inscription_refuse_annee_invalide(etudiant: Etudiant, annee: str) -> None:
    with pytest.raises(DonneeInvalideError):
        Inscription(etudiant, 1, annee)


def test_inscription_refuse_filiere_non_entiere(etudiant: Etudiant) -> None:
    with pytest.raises(DonneeInvalideError):
        Inscription(etudiant, "INFO", ANNEE)  # type: ignore[arg-type]  # on teste exprès un mauvais type


def test_inscription_commence_en_attente(etudiant: Etudiant) -> None:
    inscription = Inscription(etudiant, 1, ANNEE)
    assert inscription.statut is StatutInscription.EN_ATTENTE  # statut par défaut
    assert inscription.matricule == "E001"  # propriété raccourci


def test_libelles_des_statuts() -> None:
    assert StatutInscription.VALIDEE.libelle == "validée"  # texte d'affichage
    assert StatutInscription("soldee") is StatutInscription.SOLDEE  # texte de la base -> statut


def test_toutes_les_exceptions_derivent_de_la_base() -> None:
    # issubclass : vérifie la hiérarchie d'exceptions (toutes héritent de ScolariteError).
    assert issubclass(InscriptionDoubleError, ScolariteError)
    assert issubclass(DonneeInvalideError, ScolariteError)
    assert issubclass(VersementTropEleveError, ScolariteError)
