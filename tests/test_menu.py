"""Tests du menu : saisies simulées, base temporaire."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from scolarite import menu
from scolarite.registre import RegistreInscriptions


def saisir(monkeypatch: pytest.MonkeyPatch, reponses: list[str]) -> None:
    """Simule les saisies successives de l'utilisateur."""
    flux: Iterator[str] = iter(reponses)  # un itérateur donne les réponses une par une
    # monkeypatch remplace TEMPORAIREMENT input() : chaque appel renvoie la réponse suivante.
    monkeypatch.setattr("builtins.input", lambda _invite="": next(flux))
    # Pas de pause « Appuyez sur Entrée » ni d'effacement d'écran pendant les tests.
    monkeypatch.setattr(menu, "_pause", lambda: None)
    monkeypatch.setattr(menu, "_effacer_ecran", lambda: None)


def test_parcours_complet(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    saisir(
        monkeypatch,
        [
            "1",
            "E001",
            "moussa ali",  # étudiant : nom et prénom sur une seule ligne
            "4",
            "Informatique",
            "génie logiciel",
            "1",
            "3",
            "100000",  # niveau 3, prix
            "7",
            "E001",
            "1",
            "2026-2027",  # inscription
            "10",
            "1",
            "30000",
            "",  # versement (date du jour)
            "11",
            "1",  # versements
            "0",
        ],
    )
    menu.boucle(registre)
    sortie = capsys.readouterr().out  # tout ce qui a été affiché par print()
    assert "Étudiant ajouté : E001 Moussa Ali" in sortie  # majuscules initiales
    assert "Informatique - Génie Logiciel - Licence 3" in sortie  # tout est réuni
    assert "Inscription n°1 créée (en attente)" in sortie
    assert "Inscription validée" in sortie
    assert "reste 70 000 FCFA" in sortie


def test_saisie_incorrecte_ne_plante_pas(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # « abc » = choix inconnu ; « beaucoup » = prix non numérique ; E404 = étudiant inconnu.
    saisir(
        monkeypatch,
        ["abc", "4", "Droit", "Droit Privé", "2", "1", "beaucoup", "7", "E404", "0"],
    )
    menu.boucle(registre)
    sortie = capsys.readouterr().out
    assert "Choix inconnu" in sortie
    assert "n'est pas un nombre entier" in sortie
    assert "Aucun étudiant" in sortie
    assert "Traceback" not in sortie  # aucune trace d'appels affichée à l'utilisateur


@pytest.mark.parametrize(
    "saisie_nom",
    ["Mou55a Ali", "Moussa", "   ", "Mou$sa Ali"],
)
def test_nom_et_prenom_invalides_refuses(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    saisie_nom: str,
) -> None:
    saisir(monkeypatch, ["1", "E001", saisie_nom, "2", "0"])  # puis on liste les étudiants
    menu.boucle(registre)
    sortie = capsys.readouterr().out
    assert "Erreur :" in sortie
    assert "Aucun étudiant." in sortie  # rien n'a été enregistré


@pytest.mark.parametrize("departement", ["Info2", "Info@", "123", "   "])
def test_departement_invalide_refuse_tout_de_suite(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    departement: str,
) -> None:
    saisir(monkeypatch, ["4", departement, "5", "0"])  # « 5 » = lister les filières
    menu.boucle(registre)
    sortie = capsys.readouterr().out
    assert "Erreur :" in sortie
    assert "Aucune filière." in sortie  # rien n'a été enregistré


@pytest.mark.parametrize(
    "reponses",
    [
        ["9"],  # diplôme hors liste : refusé, la question du niveau n'est même pas posée
        ["abc"],  # diplôme qui n'est pas un nombre
        ["2", "3"],  # Master (2) : le niveau 3 n'existe pas, il n'y a que 1 et 2
        ["1", "0"],  # niveau 0 hors liste
    ],
)
def test_diplome_ou_niveau_hors_liste_refuse(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    reponses: list[str],
) -> None:
    saisir(monkeypatch, ["4", "Droit", "Droit Privé", *reponses, "5", "0"])
    menu.boucle(registre)
    sortie = capsys.readouterr().out
    assert "Erreur :" in sortie
    assert "Aucune filière." in sortie  # rien n'a été enregistré


def test_niveaux_proposes_selon_le_diplome(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Doctorat (3) -> niveaux 1 à 3 ; Master (2) -> niveaux 1 à 2 seulement.
    saisir(monkeypatch, ["4", "Droit", "Droit Privé", "3", "3", "1000", "0"])
    menu.boucle(registre)
    assert "Doctorat 3" in capsys.readouterr().out


def test_modifier_le_nom_d_une_filiere(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    saisir(
        monkeypatch,
        [
            "4",
            "Droit",
            "Droit Public",
            "1",
            "1",
            "50000",
            "6",
            "1",
            "o",
            "Droit",
            "Droit Privé",
            "2",
            "1",
            "",  # nouveau nom, frais inchangés
            "5",
            "0",
        ],
    )
    menu.boucle(registre)
    sortie = capsys.readouterr().out
    assert "Filière modifiée." in sortie
    assert "Droit - Droit Privé - Master 1" in sortie


def test_filiere_inexistante_signalee_avant_l_annee(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # L'id 99 n'existe pas : l'erreur doit venir AVANT la question sur l'année.
    saisir(monkeypatch, ["1", "E001", "Moussa Ali", "7", "E001", "99", "0"])
    menu.boucle(registre)
    sortie = capsys.readouterr().out
    assert "Aucune filière avec l'id 99" in sortie
    assert "Année universitaire" not in sortie  # la question de l'année n'a pas été posée


def test_inscription_inconnue_signalee_avant_le_montant(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    saisir(monkeypatch, ["10", "42", "0"])
    menu.boucle(registre)
    sortie = capsys.readouterr().out
    assert "Aucune inscription avec l'id 42" in sortie
    assert "Montant" not in sortie  # on n'a pas demandé le montant


def test_double_inscription_refusee_par_le_menu(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    saisir(
        monkeypatch,
        [
            "1",
            "E001",
            "Moussa Ali",
            "4",
            "Droit",
            "Droit Public",
            "1",
            "1",
            "50000",
            "7",
            "E001",
            "1",
            "2026-2027",
            "7",
            "E001",
            "1",
            "2026-2027",  # même étudiant, même année : refusé (R1)
            "0",
        ],
    )
    menu.boucle(registre)
    sortie = capsys.readouterr().out
    assert "déjà inscrit" in sortie


def test_pause_et_ecran_rafraichis_apres_chaque_operation(
    registre: RegistreInscriptions, monkeypatch: pytest.MonkeyPatch
) -> None:
    saisir(monkeypatch, ["2", "5", "0"])  # deux opérations puis quitter
    appels: list[str] = []
    monkeypatch.setattr(menu, "_pause", lambda: appels.append("pause"))
    monkeypatch.setattr(menu, "_effacer_ecran", lambda: appels.append("effacer"))
    menu.boucle(registre)
    # écran effacé 3 fois (3 affichages du menu), pause après chacune des 2 opérations
    assert appels == ["effacer", "pause", "effacer", "pause", "effacer"]


def test_fin_de_saisie_quitte_proprement(
    registre: RegistreInscriptions, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fin(_invite: str = "") -> str:
        raise EOFError  # simule la fin de la saisie (Ctrl+D)

    monkeypatch.setattr("builtins.input", fin)
    monkeypatch.setattr(menu, "_effacer_ecran", lambda: None)
    menu.boucle(registre)


def test_main_avec_base_sqlite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STOCKAGE", "sqlite")  # variables d'environnement temporaires
    monkeypatch.setenv("SQLITE_CHEMIN", str(tmp_path / "m.db"))
    saisir(monkeypatch, ["admin", "0"])
    monkeypatch.setattr(menu, "getpass", lambda _invite="": "secret123")
    assert menu.main() == 0  # code de retour 0 = succès


def test_main_stockage_inconnu(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STOCKAGE", "mongodb")
    assert menu.main() == 1  # code de retour 1 = stockage inconnu


def test_les_entrees_du_menu_sont_des_fonctions() -> None:
    actions: list[Callable[[RegistreInscriptions], None]] = [a for _, a in menu.ENTREES.values()]
    assert all(callable(a) for a in actions)


def test_refuser_la_modification_ne_change_rien(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    saisir(monkeypatch, ["1", "E001", "Dan Dano Rahila", "3", "E001", "", "0"])
    menu.boucle(registre)
    sortie = capsys.readouterr().out
    assert "Aucune modification." in sortie
    assert "Étudiant modifié." not in sortie
    assert registre.stockage.retrouver_etudiant("E001").nom == "Dan Dano"


def test_supprimer_avec_confirmation_puis_restaurer(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    saisir(
        monkeypatch,
        [
            "1", "E001", "Moussa Ali",
            "4", "Droit", "Droit Public", "1", "1", "50000",
            "7", "E001", "1", "2026-2027",
            "16", "E001", "",  # refus : rien ne change
            "16", "E001", "o",
        ]
        + ["0"],
    )
    menu.boucle(registre)
    sortie = capsys.readouterr().out
    assert "Suppression annulée." in sortie
    stockage = registre.stockage
    assert stockage.lister_etudiants() == []
    assert stockage.lister_inscriptions() == []
    assert [e.matricule for e, _ in stockage.lister_corbeille()] == ["E001"]

    saisir(monkeypatch, ["1", "E001", "Autre Nom", "17", "E001", "0"])
    menu.boucle(registre)
    sortie = capsys.readouterr().out
    assert "dans la corbeille" in sortie
    assert "Étudiant restauré." in sortie
    assert [e.matricule for e in stockage.lister_etudiants()] == ["E001"]
    assert len(stockage.lister_inscriptions()) == 1


def test_connexion_refusee_apres_trois_essais(
    registre: RegistreInscriptions, monkeypatch: pytest.MonkeyPatch
) -> None:
    saisir(monkeypatch, ["admin", "admin", "admin", "admin", "admin"])
    mots = iter(["secret123", "secret123", "faux", "faux", "faux", "secret123"])
    monkeypatch.setattr(menu, "getpass", lambda _invite="": next(mots))
    assert menu.authentifier(registre.stockage)  # création du compte
    assert not menu.authentifier(registre.stockage)  # trois mauvais essais
    assert menu.authentifier(registre.stockage)  # bon mot de passe


def test_rechercher_un_etudiant(
    registre: RegistreInscriptions,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    saisir(monkeypatch, ["1", "E001", "Moussa Ali", "18", "ali mou", "18", "zzz", "0"])
    menu.boucle(registre)
    sortie = capsys.readouterr().out
    assert "E001       Moussa Ali" in sortie
    assert "Aucun étudiant trouvé." in sortie
