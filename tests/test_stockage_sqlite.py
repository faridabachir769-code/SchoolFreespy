"""Tests du stockage SQLite et de la règle R2. Bases temporaires uniquement."""

import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from scolarite.erreurs import (
    ElementIntrouvableError,
    InscriptionDoubleError,
    StockageError,
    VersementTropEleveError,
)
from scolarite.modeles import Etudiant, Filiere, Inscription, StatutInscription, Versement
from scolarite.stockage_postgres import creer_stockage
from scolarite.stockage_sqlite import StockageSqlite


@pytest.fixture
def stockage(tmp_path: Path) -> Iterator[StockageSqlite]:
    base = StockageSqlite(str(tmp_path / "test.db"))
    yield base
    base.fermer()


def creer_inscription(stockage: StockageSqlite, frais: int = 100_000) -> int:
    """Crée un étudiant, une filière et une inscription ; renvoie l'id de l'inscription."""
    filiere = stockage.enregistrer_filiere(Filiere(nom="Informatique", frais=frais))
    etudiant = stockage.enregistrer_etudiant(Etudiant("M001", "Moussa", "Ali"))
    assert filiere.id is not None
    inscription = stockage.enregistrer_inscription(Inscription(etudiant, filiere.id, "2026-2027"))
    assert inscription.id is not None
    return inscription.id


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
        Versement(
            id=premier.id, inscription_id=inscription, montant=60_000, date_versement=date.today()
        )
    )
    with pytest.raises(VersementTropEleveError):
        stockage.modifier_versement(
            Versement(
                id=premier.id,
                inscription_id=inscription,
                montant=70_000,
                date_versement=date.today(),
            )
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


def test_enregistrer_et_retrouver_etudiant(stockage: StockageSqlite) -> None:
    stockage.enregistrer_etudiant(Etudiant("M001", "Moussa", "Ali"))
    assert stockage.retrouver_etudiant("M001").nom == "Moussa"
    with pytest.raises(ElementIntrouvableError):
        stockage.retrouver_etudiant("M999")


def test_matricule_en_double_refuse(stockage: StockageSqlite) -> None:
    stockage.enregistrer_etudiant(Etudiant("M001", "A", "B"))
    with pytest.raises(StockageError):
        stockage.enregistrer_etudiant(Etudiant("M001", "C", "D"))


def test_modifier_et_lister_etudiants(stockage: StockageSqlite) -> None:
    stockage.enregistrer_etudiant(Etudiant("M002", "Zongo", "Paul"))
    stockage.enregistrer_etudiant(Etudiant("M001", "Abdou", "Ali"))
    stockage.modifier_etudiant(Etudiant("M002", "Zongo", "Pierre"))
    assert [(e.matricule, e.prenom) for e in stockage.lister_etudiants()] == [
        ("M001", "Ali"),
        ("M002", "Pierre"),
    ]
    with pytest.raises(ElementIntrouvableError):
        stockage.modifier_etudiant(Etudiant("M999", "X", "Y"))


def test_r1_inscription_double_refusee(stockage: StockageSqlite) -> None:
    creer_inscription(stockage)
    filiere = stockage.lister_filieres()[0]
    assert filiere.id is not None
    with pytest.raises(InscriptionDoubleError):
        stockage.enregistrer_inscription(
            Inscription(stockage.retrouver_etudiant("M001"), filiere.id, "2026-2027")
        )


def test_inscription_pour_etudiant_inexistant(stockage: StockageSqlite) -> None:
    filiere = stockage.enregistrer_filiere(Filiere("Droit", 1000))
    assert filiere.id is not None
    with pytest.raises(ElementIntrouvableError):
        stockage.enregistrer_inscription(
            Inscription(Etudiant("M9", "A", "B"), filiere.id, "2026-2027")
        )


def test_modifier_statut_et_lister_par_annee(stockage: StockageSqlite) -> None:
    inscription_id = creer_inscription(stockage)
    stockage.modifier_statut(inscription_id, StatutInscription.SOLDEE)
    assert stockage.retrouver_inscription(inscription_id).statut is StatutInscription.SOLDEE
    assert len(stockage.lister_inscriptions("2026-2027")) == 1
    assert stockage.lister_inscriptions("2030-2031") == []
    with pytest.raises(ElementIntrouvableError):
        stockage.modifier_statut(999, StatutInscription.SOLDEE)


def test_contrainte_unique_de_la_base(stockage: StockageSqlite) -> None:
    """La base refuse elle-même un doublon (matricule, année)."""
    creer_inscription(stockage)
    with pytest.raises(sqlite3.IntegrityError):
        stockage._connexion.execute(  # noqa: SLF001
            "INSERT INTO inscription (matricule, annee, filiere_id) VALUES (?, ?, ?)",
            ("M001", "2026-2027", 1),
        )
