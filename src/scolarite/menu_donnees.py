"""Entrées de menu pour l'importation, l'exportation et les statistiques.

Ces entrées sont ajoutées au menu principal (voir menu.py). Chaque entrée est une
fonction qui reçoit le registre. Les erreurs de l'application (ScolariteError) ne sont
pas capturées ici : la boucle du menu les affiche proprement.
"""

from collections.abc import Callable
from pathlib import Path

from scolarite.fichiers import RapportImport, exporter_bilan, importer_dossier
from scolarite.registre import RegistreInscriptions
from scolarite.statistiques import (
    calculer_statistiques,
    pour_affichage,
    produire_graphiques,
    taux_global,
)

Action = Callable[[RegistreInscriptions], None]


def _lire(invite: str) -> str:
    """Lit une ligne saisie, sans espaces superflus."""
    return input(invite).strip()


def _lire_chemin(invite: str, defaut: str) -> Path:
    """Lit un chemin ; une saisie vide donne la valeur par défaut."""
    saisie = _lire(f"{invite} [{defaut}] : ")
    return Path(saisie or defaut)


def _afficher_rapport(rapport: RapportImport) -> None:
    """Affiche le compte rendu d'importation d'un fichier."""
    print(
        f"{rapport.fichier} : {rapport.importees} ligne(s) importée(s), "
        f"{len(rapport.rejetees)} écartée(s)."
    )
    for rejet in rapport.rejetees:
        print(f"  ligne {rejet.numero} : {rejet.raison}")


def importer_donnees(registre: RegistreInscriptions) -> None:
    """Importe les quatre fichiers CSV d'un dossier dans une base vide."""
    dossier = _lire_chemin("Dossier des fichiers CSV", "donnees")
    for rapport in importer_dossier(registre, dossier):
        _afficher_rapport(rapport)


def exporter_etat(registre: RegistreInscriptions) -> None:
    """Exporte le bilan des paiements en JSON ou en CSV."""
    chemin = _lire_chemin("Fichier de sortie (.json ou .csv)", "sorties/bilan.json")
    annee = _lire("Année (vide = toutes) : ") or None
    nombre = exporter_bilan(registre, chemin, annee)
    print(f"{nombre} ligne(s) exportée(s) dans {chemin}.")


def afficher_statistiques(registre: RegistreInscriptions) -> None:
    """Affiche le dû, le perçu, le restant et le taux de recouvrement par filière."""
    annee = _lire("Année (vide = toutes) : ") or None
    tableau = calculer_statistiques(registre, annee)
    if tableau.empty:
        print("Aucune inscription.")
        return
    print(pour_affichage(tableau).to_string(index=False))
    print(f"Taux de recouvrement global : {taux_global(tableau)} %")


def generer_graphiques(registre: RegistreInscriptions) -> None:
    """Enregistre les deux graphiques dans des fichiers PNG."""
    dossier = _lire_chemin("Dossier de sortie", "sorties")
    annee = _lire("Année (vide = toutes) : ") or None
    for fichier in produire_graphiques(registre, dossier, annee):
        print(f"Graphique enregistré : {fichier}")


# Numéro de l'entrée -> (libellé, action). Ajouté au menu principal dans menu.py.
ENTREES_DONNEES: dict[str, tuple[str, Action]] = {
    "12": ("Importer les données initiales (CSV)", importer_donnees),
    "13": ("Exporter le bilan (JSON ou CSV)", exporter_etat),
    "14": ("Afficher les statistiques par filière", afficher_statistiques),
    "15": ("Générer les graphiques", generer_graphiques),
}
