"""Tests des modèles Filière et Versement (règle R4)."""

from datetime import date, timedelta

import pytest

from scolarite.erreurs import DonneeInvalideError
from scolarite.modeles import Filiere, Versement


def test_filiere_valide() -> None:
    filiere = Filiere(nom="Informatique", frais=250_000)
    assert filiere.nom == "Informatique"
    assert filiere.frais == 250_000
    assert filiere.id is None


@pytest.mark.parametrize("nom", ["", "   "])
def test_filiere_nom_vide_refuse(nom: str) -> None:
    with pytest.raises(DonneeInvalideError):
        Filiere(nom=nom, frais=100)


@pytest.mark.parametrize("frais", [0, -5000])
def test_filiere_frais_non_positifs_refuses(frais: int) -> None:
    with pytest.raises(DonneeInvalideError):
        Filiere(nom="Droit", frais=frais)


def test_filiere_frais_non_entiers_refuses() -> None:
    with pytest.raises(DonneeInvalideError):
        Filiere(nom="Droit", frais=1000.5)  # type: ignore[arg-type]


def test_versement_valide() -> None:
    versement = Versement(inscription_id=1, montant=50_000, date_versement=date.today())
    assert versement.montant == 50_000


@pytest.mark.parametrize("montant", [0, -1])
def test_versement_montant_non_positif_refuse(montant: int) -> None:
    with pytest.raises(DonneeInvalideError):
        Versement(inscription_id=1, montant=montant, date_versement=date.today())


def test_versement_date_future_refusee() -> None:
    demain = date.today() + timedelta(days=1)
    with pytest.raises(DonneeInvalideError):
        Versement(inscription_id=1, montant=1000, date_versement=demain)


def test_filiere_nom_avec_un_chiffre_accepte() -> None:
    filiere = Filiere(nom="Informatique Licence 3", frais=250_000)
    assert filiere.nom == "Informatique Licence 3"


def test_filiere_nom_avec_plusieurs_chiffres_refuse() -> None:
    with pytest.raises(DonneeInvalideError):
        Filiere(nom="Informatique Licence 3444", frais=250_000)
