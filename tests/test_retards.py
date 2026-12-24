"""Tests de la tâche automatique des retards de paiement."""

import csv
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from scolarite.modeles import Etudiant, Filiere
from scolarite.registre import RegistreInscriptions
from scolarite.retards import lister_retards, main
from scolarite.stockage_sqlite import StockageSqlite

ANNEE = "2026-2027"


def remplir(registre: RegistreInscriptions) -> None:
    """Crée quatre étudiants : en attente, partiel, soldé, et un autre en attente."""
    stockage = registre.stockage
    filiere = stockage.enregistrer_filiere(Filiere("Informatique", 100_000))
    assert filiere.id is not None
    for matricule, nom in [("E1", "Garba"), ("E2", "Kane"), ("E3", "Sani"), ("E4", "Zakari")]:
        stockage.enregistrer_etudiant(Etudiant(matricule, nom, "Test"))
        registre.inscrire(matricule, filiere.id, ANNEE)
    registre.enregistrer_versement(2, 40_000, date(2026, 10, 1))
    registre.enregistrer_versement(3, 100_000, date(2026, 10, 1))


@pytest.fixture
def registre() -> Iterator[RegistreInscriptions]:
    """Un registre rempli, au-dessus d'une base en mémoire."""
    stockage = StockageSqlite(":memory:")
    registre = RegistreInscriptions(stockage)
    remplir(registre)
    yield registre
    stockage.fermer()


@pytest.fixture
def base_sur_disque(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Une base SQLite temporaire, remplie, choisie par les variables d'environnement."""
    chemin = tmp_path / "test.db"
    stockage = StockageSqlite(str(chemin))
    remplir(RegistreInscriptions(stockage))
    stockage.fermer()
    monkeypatch.setenv("STOCKAGE", "sqlite")
    monkeypatch.setenv("SQLITE_CHEMIN", str(chemin))
    return chemin


def test_personne_nest_en_retard_avant_la_date_limite(registre: RegistreInscriptions) -> None:
    assert lister_retards(registre, date(2027, 1, 31), aujourdhui=date(2027, 1, 31)) == []
    assert lister_retards(registre, date(2027, 1, 31), aujourdhui=date(2027, 1, 1)) == []


def test_retards_apres_la_date_limite_excluent_les_soldes(registre: RegistreInscriptions) -> None:
    retards = lister_retards(registre, date(2027, 1, 31), aujourdhui=date(2027, 2, 10))
    assert [retard.matricule for retard in retards] == ["E1", "E4", "E2"]
    assert all(retard.jours_de_retard == 10 for retard in retards)
    assert retards[-1].reste == 60_000


def test_retards_filtres_par_annee(registre: RegistreInscriptions) -> None:
    assert lister_retards(registre, date(2027, 1, 31), "2025-2026", date(2027, 2, 10)) == []


def test_main_ecrit_le_csv_et_le_journal(base_sur_disque: Path, tmp_path: Path) -> None:
    sortie = tmp_path / "sorties" / "retards.csv"
    journal = tmp_path / "sorties" / "retards.log"
    code = main(["--date-limite", "2026-11-01", "--sortie", str(sortie), "--journal", str(journal)])
    assert code == 0
    with sortie.open(encoding="utf-8", newline="") as fichier:
        lignes = list(csv.DictReader(fichier))
    assert sorted(ligne["matricule"] for ligne in lignes) == ["E1", "E2", "E4"]
    texte = journal.read_text(encoding="utf-8")
    assert "Début" in texte
    assert "3 inscription(s) en retard" in texte


def test_main_sans_retard_cree_un_csv_avec_en_tete(base_sur_disque: Path, tmp_path: Path) -> None:
    sortie = tmp_path / "retards.csv"
    code = main(
        [
            "--date-limite",
            "2099-01-01",
            "--sortie",
            str(sortie),
            "--journal",
            str(tmp_path / "j.log"),
        ]
    )
    assert code == 0
    assert len(sortie.read_text(encoding="utf-8").splitlines()) == 1


def test_main_code_1_si_le_stockage_est_inconnu(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("STOCKAGE", "inconnu")
    code = main(["--date-limite", "2026-11-01", "--journal", str(tmp_path / "j.log")])
    assert code == 1
    assert "Stockage inconnu" in (tmp_path / "j.log").read_text(encoding="utf-8")


def test_main_code_1_si_l_annee_est_invalide(base_sur_disque: Path, tmp_path: Path) -> None:
    code = main(
        ["--date-limite", "2026-11-01", "--annee", "2026", "--journal", str(tmp_path / "j.log")]
    )
    assert code == 1


def test_main_code_1_si_le_journal_est_impossible(base_sur_disque: Path, tmp_path: Path) -> None:
    (tmp_path / "fichier").write_text("x", encoding="utf-8")
    code = main(["--date-limite", "2026-11-01", "--journal", str(tmp_path / "fichier" / "j.log")])
    assert code == 1


def test_main_code_1_si_la_sortie_est_impossible(base_sur_disque: Path, tmp_path: Path) -> None:
    (tmp_path / "fichier").write_text("x", encoding="utf-8")
    code = main(
        [
            "--date-limite",
            "2026-11-01",
            "--sortie",
            str(tmp_path / "fichier" / "r.csv"),
            "--journal",
            str(tmp_path / "j.log"),
        ]
    )
    assert code == 1


def test_main_option_obligatoire_manquante() -> None:
    with pytest.raises(SystemExit) as sortie:
        main([])
    assert sortie.value.code == 2


def test_main_date_invalide() -> None:
    with pytest.raises(SystemExit) as sortie:
        main(["--date-limite", "31-01-2027"])
    assert sortie.value.code == 2
