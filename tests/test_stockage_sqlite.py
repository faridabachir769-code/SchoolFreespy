"""Tests du stockage SQLite et de la règle R2. Bases temporaires uniquement."""

import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from scolarite.erreurs import (
    ElementIntrouvableError,
    StockageError,
    VersementTropEleveError,
)
from scolarite.modeles import Filiere, Versement
from scolarite.stockage_postgres import creer_stockage
from scolarite.stockage_sqlite import StockageSqlite


@pytest.fixture
def stockage(tmp_path: Path) -> Iterator[StockageSqlite]:
    base = StockageSqlite(str(tmp_path / "test.db"))
    yield base
    base.fermer()


def creer_inscription(stockage: StockageSqlite, frais: int = 100_000) -> int:
    """Crée une filière et une inscription minimale ; renvoie l'id de l'inscription."""
    filiere = stockage.enregistrer_filiere(Filiere(nom="Informatique", frais=frais))
    connexion = stockage._connexion  # noqa: SLF001 - l'inscription est la partie de Hanifa
    with connexion:
        curseur = connexion.execute(
            "INSERT INTO inscription (matricule, annee, filiere_id) VALUES (?, ?, ?)",
            ("M001", "2026-2027", filiere.id),
        )
    assert curseur.lastrowid is not None
    return curseur.lastrowid


def test_enregistrer_et_retrouver_filiere(stockage: StockageSqlite) -> None:
    enregistree = stockage.enregistrer_filiere(Filiere(nom="Droit", frais=200_000))
    assert enregistree.id is not None
    assert stockage.retrouver_filiere(enregistree.id) == enregistree


def test_filiere_introuvable(stockage: StockageSqlite) -> None:
    with pytest.raises(ElementIntrouvableError):
        stockage.retrouver_filiere(999)


def test_lister_filieres_triees_par_nom(stockage: StockageSqlite) -> None:
    stockage.enregistrer_filiere(Filiere(nom="Droit", frais=1))
    stockage.enregistrer_filiere(Filiere(nom="Anglais", frais=2))
    assert [f.nom for f in stockage.lister_filieres()] == ["Anglais", "Droit"]


def test_nom_de_filiere_en_double_refuse(stockage: StockageSqlite) -> None:
    stockage.enregistrer_filiere(Filiere(nom="Droit", frais=1))
    with pytest.raises(StockageError):
        stockage.enregistrer_filiere(Filiere(nom="Droit", frais=2))


def test_modifier_filiere(stockage: StockageSqlite) -> None:
    enregistree = stockage.enregistrer_filiere(Filiere(nom="Droit", frais=1000))
    stockage.modifier_filiere(Filiere(id=enregistree.id, nom="Droit", frais=2000))
    assert enregistree.id is not None
    assert stockage.retrouver_filiere(enregistree.id).frais == 2000


def test_modifier_filiere_inexistante(stockage: StockageSqlite) -> None:
    with pytest.raises(ElementIntrouvableError):
        stockage.modifier_filiere(Filiere(id=42, nom="X", frais=1))


def test_enregistrer_versement(stockage: StockageSqlite) -> None:
    inscription = creer_inscription(stockage)
    versement = stockage.enregistrer_versement(
        Versement(inscription_id=inscription, montant=40_000, date_versement=date.today())
    )
    assert versement.id is not None
    assert stockage.retrouver_versement(versement.id) == versement
    assert stockage.reste_a_payer(inscription) == 60_000


def test_r2_versement_trop_eleve_refuse(stockage: StockageSqlite) -> None:
    inscription = creer_inscription(stockage, frais=100_000)
    stockage.enregistrer_versement(
        Versement(inscription_id=inscription, montant=80_000, date_versement=date.today())
    )
    with pytest.raises(VersementTropEleveError):
        stockage.enregistrer_versement(
            Versement(inscription_id=inscription, montant=30_000, date_versement=date.today())
        )
    assert stockage.total_verse(inscription) == 80_000


def test_r2_solde_exact_accepte(stockage: StockageSqlite) -> None:
    inscription = creer_inscription(stockage, frais=100_000)
    for montant in (60_000, 40_000):
        stockage.enregistrer_versement(
            Versement(inscription_id=inscription, montant=montant, date_versement=date.today())
        )
    assert stockage.reste_a_payer(inscription) == 0


def test_r2_modification_verifiee(stockage: StockageSqlite) -> None:
    inscription = creer_inscription(stockage, frais=100_000)
    premier = stockage.enregistrer_versement(
        Versement(inscription_id=inscription, montant=50_000, date_versement=date.today())
    )
    stockage.enregistrer_versement(
        Versement(inscription_id=inscription, montant=40_000, date_versement=date.today())
    )
    # 50 000 -> 60 000 : total 100 000, accepté ; -> 70 000 : total 110 000, refusé
    stockage.modifier_versement(
        Versement(id=premier.id, inscription_id=inscription, montant=60_000,
                  date_versement=date.today())
    )
    with pytest.raises(VersementTropEleveError):
        stockage.modifier_versement(
            Versement(id=premier.id, inscription_id=inscription, montant=70_000,
                      date_versement=date.today())
        )


def test_versement_pour_inscription_inexistante(stockage: StockageSqlite) -> None:
    with pytest.raises(ElementIntrouvableError):
        stockage.enregistrer_versement(
            Versement(inscription_id=999, montant=1000, date_versement=date.today())
        )


def test_lister_versements_ordre_chronologique(stockage: StockageSqlite) -> None:
    inscription = creer_inscription(stockage)
    stockage.enregistrer_versement(
        Versement(inscription_id=inscription, montant=10_000, date_versement=date(2026, 11, 2))
    )
    stockage.enregistrer_versement(
        Versement(inscription_id=inscription, montant=20_000, date_versement=date(2026, 10, 1))
    )
    dates = [v.date_versement for v in stockage.lister_versements(inscription)]
    assert dates == [date(2026, 10, 1), date(2026, 11, 2)]


def test_contrainte_check_de_la_base(stockage: StockageSqlite) -> None:
    """La base elle-même refuse un montant négatif, même sans passer par les classes."""
    inscription = creer_inscription(stockage)
    with pytest.raises(sqlite3.IntegrityError):
        stockage._connexion.execute(  # noqa: SLF001
            "INSERT INTO versement (inscription_id, montant, date_versement) VALUES (?, ?, ?)",
            (inscription, -5, "2026-01-01"),
        )


def test_cle_etrangere_de_la_base(stockage: StockageSqlite) -> None:
    """La base refuse un versement lié à une inscription qui n'existe pas."""
    with pytest.raises(sqlite3.IntegrityError):
        stockage._connexion.execute(  # noqa: SLF001
            "INSERT INTO versement (inscription_id, montant, date_versement) VALUES (?, ?, ?)",
            (999, 10, "2026-01-01"),
        )


def test_creer_stockage_sqlite_par_defaut(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("STOCKAGE", raising=False)
    monkeypatch.setenv("SQLITE_CHEMIN", str(tmp_path / "env.db"))
    base = creer_stockage()
    assert isinstance(base, StockageSqlite)
    base.fermer()


def test_creer_stockage_inconnu(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STOCKAGE", "mongodb")
    with pytest.raises(StockageError):
        creer_stockage()


def test_postgres_sans_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STOCKAGE", "postgresql")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(StockageError):
        creer_stockage()
