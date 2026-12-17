"""Tests du stockage PostgreSQL.

Ces tests sont sautés automatiquement si DATABASE_URL n'est pas défini.
ATTENTION : chaque test VIDE les tables filiere, inscription et versement
de la base visée. Utilise une base de test (scolarite_test), jamais une vraie.
"""

import os
from collections.abc import Iterator
from datetime import date

import pytest

from scolarite.erreurs import (
    ElementIntrouvableError,
    StockageError,
    VersementTropEleveError,
)
from scolarite.modeles import Filiere, Versement

URL = os.environ.get("DATABASE_URL")

pytestmark = pytest.mark.skipif(not URL, reason="DATABASE_URL n'est pas défini")


@pytest.fixture
def stockage() -> Iterator["StockagePostgres"]:  # type: ignore[name-defined]  # noqa: F821
    from scolarite.stockage_postgres import StockagePostgres

    assert URL is not None
    base = StockagePostgres(URL)
    base._executer("TRUNCATE versement, inscription, filiere RESTART IDENTITY CASCADE")  # noqa: SLF001
    yield base
    base.fermer()


def creer_inscription(stockage, frais: int = 100_000) -> int:  # type: ignore[no-untyped-def]
    """Crée une filière et une inscription minimale ; renvoie l'id de l'inscription."""
    filiere = stockage.enregistrer_filiere(Filiere(nom="Informatique", frais=frais))
    lignes = stockage._executer(  # noqa: SLF001
        "INSERT INTO inscription (matricule, annee, filiere_id) VALUES (%s, %s, %s) RETURNING id",
        ("M001", "2026-2027", filiere.id),
    )
    return int(lignes[0][0])


def test_enregistrer_et_retrouver_filiere(stockage) -> None:  # type: ignore[no-untyped-def]
    enregistree = stockage.enregistrer_filiere(Filiere(nom="Droit", frais=200_000))
    assert enregistree.id is not None
    assert stockage.retrouver_filiere(enregistree.id) == enregistree


def test_filiere_introuvable(stockage) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ElementIntrouvableError):
        stockage.retrouver_filiere(999)


def test_nom_de_filiere_en_double_refuse(stockage) -> None:  # type: ignore[no-untyped-def]
    stockage.enregistrer_filiere(Filiere(nom="Droit", frais=1))
    with pytest.raises(StockageError):
        stockage.enregistrer_filiere(Filiere(nom="Droit", frais=2))


def test_modifier_filiere(stockage) -> None:  # type: ignore[no-untyped-def]
    enregistree = stockage.enregistrer_filiere(Filiere(nom="Droit", frais=1000))
    stockage.modifier_filiere(Filiere(id=enregistree.id, nom="Droit", frais=2000))
    assert stockage.retrouver_filiere(enregistree.id).frais == 2000


def test_enregistrer_versement_et_reste_a_payer(stockage) -> None:  # type: ignore[no-untyped-def]
    inscription = creer_inscription(stockage)
    versement = stockage.enregistrer_versement(
        Versement(inscription_id=inscription, montant=40_000, date_versement=date.today())
    )
    assert stockage.retrouver_versement(versement.id) == versement
    assert stockage.reste_a_payer(inscription) == 60_000


def test_r2_versement_trop_eleve_refuse(stockage) -> None:  # type: ignore[no-untyped-def]
    inscription = creer_inscription(stockage, frais=100_000)
    stockage.enregistrer_versement(
        Versement(inscription_id=inscription, montant=80_000, date_versement=date.today())
    )
    with pytest.raises(VersementTropEleveError):
        stockage.enregistrer_versement(
            Versement(inscription_id=inscription, montant=30_000, date_versement=date.today())
        )
    assert stockage.total_verse(inscription) == 80_000


def test_r2_modification_verifiee(stockage) -> None:  # type: ignore[no-untyped-def]
    inscription = creer_inscription(stockage, frais=100_000)
    premier = stockage.enregistrer_versement(
        Versement(inscription_id=inscription, montant=50_000, date_versement=date.today())
    )
    stockage.enregistrer_versement(
        Versement(inscription_id=inscription, montant=40_000, date_versement=date.today())
    )
    stockage.modifier_versement(
        Versement(id=premier.id, inscription_id=inscription, montant=60_000,
                  date_versement=date.today())
    )
    with pytest.raises(VersementTropEleveError):
        stockage.modifier_versement(
            Versement(id=premier.id, inscription_id=inscription, montant=70_000,
                      date_versement=date.today())
        )


def test_versement_pour_inscription_inexistante(stockage) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ElementIntrouvableError):
        stockage.enregistrer_versement(
            Versement(inscription_id=999, montant=1000, date_versement=date.today())
        )


def test_lister_versements_ordre_chronologique(stockage) -> None:  # type: ignore[no-untyped-def]
    inscription = creer_inscription(stockage)
    stockage.enregistrer_versement(
        Versement(inscription_id=inscription, montant=10_000, date_versement=date(2026, 11, 2))
    )
    stockage.enregistrer_versement(
        Versement(inscription_id=inscription, montant=20_000, date_versement=date(2026, 10, 1))
    )
    dates = [v.date_versement for v in stockage.lister_versements(inscription)]
    assert dates == [date(2026, 10, 1), date(2026, 11, 2)]
