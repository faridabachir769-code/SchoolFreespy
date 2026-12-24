"""Tests de l'importation CSV et de l'exportation du bilan."""

import json
import shutil
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from scolarite.erreurs import DonneeInvalideError, FichierError
from scolarite.fichiers import (
    exporter_bilan,
    importer_dossier,
    importer_etudiants,
    importer_filieres,
    importer_inscriptions,
    importer_versements,
)
from scolarite.modeles import StatutInscription
from scolarite.registre import RegistreInscriptions
from scolarite.stockage_sqlite import StockageSqlite

ANNEE = "2026-2027"
DONNEES = Path(__file__).resolve().parent.parent / "donnees"


@pytest.fixture
def registre() -> Iterator[RegistreInscriptions]:
    """Un registre au-dessus d'une base SQLite en mémoire."""
    stockage = StockageSqlite(":memory:")
    yield RegistreInscriptions(stockage)
    stockage.fermer()


def ecrire(chemin: Path, texte: str) -> Path:
    """Écrit un petit fichier de test."""
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def preparer_base(registre: RegistreInscriptions, tmp_path: Path) -> None:
    """Importe une filière, deux étudiants et leurs inscriptions."""
    importer_filieres(registre, ecrire(tmp_path / "f.csv", "nom,frais\nInformatique,100000\n"))
    importer_etudiants(
        registre,
        ecrire(tmp_path / "e.csv", "matricule,nom,prenom\nE1,Garba,Aicha\nE2,Kane,Nasser\n"),
    )
    importer_inscriptions(
        registre,
        ecrire(
            tmp_path / "i.csv",
            f"matricule,filiere,annee\nE1,Informatique,{ANNEE}\nE2,informatique,{ANNEE}\n",
        ),
    )


def test_importer_filieres_valides(registre: RegistreInscriptions, tmp_path: Path) -> None:
    rapport = importer_filieres(
        registre, ecrire(tmp_path / "f.csv", "nom,frais\nInformatique,350000\nGestion,300000\n")
    )
    assert rapport.importees == 2
    assert rapport.rejetees == []
    assert [f.nom for f in registre.stockage.lister_filieres()] == ["Gestion", "Informatique"]


def test_lignes_fautives_ecartees_avec_leur_numero(
    registre: RegistreInscriptions, tmp_path: Path
) -> None:
    contenu = (
        "nom,frais\nInformatique,350000\nGestion,-5\n,200000\nReseaux,abc\nInformatique,1\nDroit\n"
    )
    rapport = importer_filieres(registre, ecrire(tmp_path / "f.csv", contenu))
    assert rapport.importees == 1
    assert [rejet.numero for rejet in rapport.rejetees] == [3, 4, 5, 6, 7]
    assert "strictement positifs" in rapport.rejetees[0].raison
    assert "nombre de champs" in rapport.rejetees[4].raison


def test_fichier_introuvable(registre: RegistreInscriptions, tmp_path: Path) -> None:
    with pytest.raises(FichierError, match="introuvable"):
        importer_filieres(registre, tmp_path / "absent.csv")


def test_colonne_manquante(registre: RegistreInscriptions, tmp_path: Path) -> None:
    with pytest.raises(FichierError, match="frais"):
        importer_filieres(registre, ecrire(tmp_path / "f.csv", "nom,prix\nInformatique,1\n"))


def test_fichier_vide(registre: RegistreInscriptions, tmp_path: Path) -> None:
    with pytest.raises(FichierError):
        importer_filieres(registre, ecrire(tmp_path / "f.csv", ""))


def test_fichier_mal_encode(registre: RegistreInscriptions, tmp_path: Path) -> None:
    chemin = tmp_path / "f.csv"
    chemin.write_bytes("nom,frais\nÉcole,100\n".encode("latin-1"))
    with pytest.raises(FichierError, match="Lecture impossible"):
        importer_filieres(registre, chemin)


def test_chemin_qui_est_un_dossier(registre: RegistreInscriptions, tmp_path: Path) -> None:
    with pytest.raises(FichierError):
        importer_filieres(registre, tmp_path)


def test_etudiants_doublon_ecarte(registre: RegistreInscriptions, tmp_path: Path) -> None:
    contenu = "matricule,nom,prenom\nE1,Garba,Aicha\nE1,Kane,Nasser\nE2,,Sadio\n"
    rapport = importer_etudiants(registre, ecrire(tmp_path / "e.csv", contenu))
    assert rapport.importees == 1
    assert [rejet.numero for rejet in rapport.rejetees] == [3, 4]


def test_inscriptions_cas_refuses(registre: RegistreInscriptions, tmp_path: Path) -> None:
    preparer_base(registre, tmp_path)
    contenu = (
        "matricule,filiere,annee\n"
        f"E1,Informatique,{ANNEE}\n"  # R1 : déjà inscrit
        f"E9,Informatique,{ANNEE}\n"  # étudiant inconnu
        f"E1,Biologie,{ANNEE}\n"  # filière inconnue
        "E1,Informatique,2026-27\n"  # année mal formée
    )
    rapport = importer_inscriptions(registre, ecrire(tmp_path / "i2.csv", contenu))
    assert rapport.importees == 0
    assert [rejet.numero for rejet in rapport.rejetees] == [2, 3, 4, 5]
    assert "déjà inscrit" in rapport.rejetees[0].raison


def test_versements_appliquent_les_regles(registre: RegistreInscriptions, tmp_path: Path) -> None:
    preparer_base(registre, tmp_path)
    contenu = (
        "matricule,annee,montant,date\n"
        f"E1,{ANNEE},40000,2026-10-01\n"  # accepté
        f"E1,{ANNEE},-1,2026-10-02\n"  # R4 : montant négatif
        f"E1,{ANNEE},10,2099-01-01\n"  # R4 : date dans le futur
        f"E1,{ANNEE},70000,2026-10-03\n"  # R2 : dépasse les frais
        f"E1,{ANNEE},abc,2026-10-04\n"  # montant illisible
        f"E1,{ANNEE},10,01/10/2026\n"  # date illisible
        f"E9,{ANNEE},10,2026-10-05\n"  # inscription inconnue
    )
    rapport = importer_versements(registre, ecrire(tmp_path / "v.csv", contenu))
    assert rapport.importees == 1
    assert [rejet.numero for rejet in rapport.rejetees] == [3, 4, 5, 6, 7, 8]
    inscription = registre.rechercher("E1", ANNEE)
    assert inscription is not None
    assert inscription.statut is StatutInscription.VALIDEE


def test_versement_solde_met_le_statut_a_jour(
    registre: RegistreInscriptions, tmp_path: Path
) -> None:
    preparer_base(registre, tmp_path)
    contenu = f"matricule,annee,montant,date\nE2,{ANNEE},100000,2026-10-01\n"
    importer_versements(registre, ecrire(tmp_path / "v.csv", contenu))
    inscription = registre.rechercher("E2", ANNEE)
    assert inscription is not None
    assert inscription.statut is StatutInscription.SOLDEE


def test_importer_dossier_fichier_manquant(registre: RegistreInscriptions, tmp_path: Path) -> None:
    ecrire(tmp_path / "filieres.csv", "nom,frais\n")
    with pytest.raises(FichierError, match="manquant"):
        importer_dossier(registre, tmp_path)


def test_importer_dossier_refuse_une_base_non_vide(
    registre: RegistreInscriptions, tmp_path: Path
) -> None:
    shutil.copytree(DONNEES, tmp_path / "donnees")
    importer_dossier(registre, tmp_path / "donnees")
    with pytest.raises(DonneeInvalideError, match="base vide"):
        importer_dossier(registre, tmp_path / "donnees")


def test_jeu_de_donnees_complet_sans_rejet(registre: RegistreInscriptions, tmp_path: Path) -> None:
    shutil.copytree(DONNEES, tmp_path / "donnees")
    rapports = importer_dossier(registre, tmp_path / "donnees")
    assert all(rapport.rejetees == [] for rapport in rapports)
    assert sum(rapport.importees for rapport in rapports) >= 30
    assert len(registre.stockage.lister_etudiants()) >= 30


def test_jeu_de_donnees_avec_erreurs_les_signale(
    registre: RegistreInscriptions, tmp_path: Path
) -> None:
    shutil.copytree(DONNEES / "demo_erreurs", tmp_path / "demo")
    rapports = importer_dossier(registre, tmp_path / "demo")
    assert all(rapport.rejetees for rapport in rapports)


def test_exporter_bilan_json(registre: RegistreInscriptions, tmp_path: Path) -> None:
    preparer_base(registre, tmp_path)
    registre.enregistrer_versement(1, 30000, date(2026, 10, 1))
    sortie = tmp_path / "sorties" / "bilan.json"
    assert exporter_bilan(registre, sortie) == 2
    lignes = json.loads(sortie.read_text(encoding="utf-8"))
    premiere = lignes[0]
    assert premiere["matricule"] == "E1"
    assert premiere["statut"] == "validee"
    assert (premiere["frais_dus"], premiere["total_verse"], premiere["reste"]) == (
        100000,
        30000,
        70000,
    )


def test_exporter_bilan_csv(registre: RegistreInscriptions, tmp_path: Path) -> None:
    preparer_base(registre, tmp_path)
    sortie = tmp_path / "bilan.csv"
    assert exporter_bilan(registre, sortie, ANNEE) == 2
    lignes = sortie.read_text(encoding="utf-8").splitlines()
    assert lignes[0] == "matricule,nom,prenom,filiere,annee,statut,frais_dus,total_verse,reste"
    assert len(lignes) == 3


def test_exporter_format_inconnu(registre: RegistreInscriptions, tmp_path: Path) -> None:
    with pytest.raises(FichierError, match="Format"):
        exporter_bilan(registre, tmp_path / "bilan.txt")


def test_exporter_vers_un_dossier_impossible(
    registre: RegistreInscriptions, tmp_path: Path
) -> None:
    ecrire(tmp_path / "fichier", "x")
    with pytest.raises(FichierError):
        exporter_bilan(registre, tmp_path / "fichier" / "bilan.csv")
