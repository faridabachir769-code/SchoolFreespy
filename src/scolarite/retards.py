"""Tâche automatique : liste des étudiants en retard de paiement.

Commande distincte du menu, à lancer à la main ou chaque semaine par un planificateur.

Définition du retard : une inscription est en retard si elle n'est pas soldée et si la
date limite donnée à la commande est dépassée. La date limite n'est pas stockée en base :
elle est passée en option (--date-limite).

Code de retour : 0 si la tâche s'est bien passée (même sans aucun retard), 1 en cas
d'erreur (stockage, fichier, année invalide...), 2 si les options sont incorrectes.

Exemple :
    uv run scolarite-retards --date-limite 2027-01-31 --annee 2026-2027
"""

import argparse
import logging
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from scolarite.bilan import lire_bilan
from scolarite.erreurs import FichierError, ScolariteError
from scolarite.fichiers import ecrire_csv
from scolarite.modeles import StatutInscription, valider_annee
from scolarite.registre import RegistreInscriptions
from scolarite.stockage_postgres import creer_stockage

JOURNAL = logging.getLogger("scolarite.retards")
COLONNES_RETARDS = (
    "matricule",
    "nom",
    "prenom",
    "filiere",
    "annee",
    "statut",
    "reste",
    "jours_de_retard",
)


@dataclass(frozen=True)
class Retard:
    """Une inscription en retard de paiement.

    Attributes:
        matricule: matricule de l'étudiant.
        nom: nom de l'étudiant.
        prenom: prénom de l'étudiant.
        filiere: nom de la filière.
        annee: année universitaire.
        statut: statut de l'inscription (en attente ou validée).
        reste: montant restant à payer, en FCFA.
        jours_de_retard: nombre de jours écoulés depuis la date limite.
    """

    matricule: str
    nom: str
    prenom: str
    filiere: str
    annee: str
    statut: StatutInscription
    reste: int
    jours_de_retard: int


def lister_retards(
    registre: RegistreInscriptions,
    date_limite: date,
    annee: str | None = None,
    aujourdhui: date | None = None,
) -> list[Retard]:
    """Liste les inscriptions non soldées une fois la date limite dépassée.

    Avant (ou le jour même de) la date limite, personne n'est en retard.
    Le résultat est trié par reste à payer décroissant, puis par nom.
    """
    jour = aujourdhui or date.today()
    if jour <= date_limite:
        return []
    jours = (jour - date_limite).days
    retards = [
        Retard(
            matricule=ligne.matricule,
            nom=ligne.nom,
            prenom=ligne.prenom,
            filiere=ligne.filiere,
            annee=ligne.annee,
            statut=ligne.statut,
            reste=ligne.reste,
            jours_de_retard=jours,
        )
        for ligne in lire_bilan(registre, annee)
        if ligne.statut is not StatutInscription.SOLDEE
    ]
    return sorted(retards, key=lambda retard: (-retard.reste, retard.nom))


def _date_iso(texte: str) -> date:
    """Convertit une option AAAA-MM-JJ en date (erreur argparse si le format est faux)."""
    try:
        return date.fromisoformat(texte)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"date invalide : « {texte} » (attendu : AAAA-MM-JJ)."
        ) from None


def construire_parseur() -> argparse.ArgumentParser:
    """Construit l'analyseur des options de la ligne de commande."""
    parseur = argparse.ArgumentParser(
        prog="scolarite-retards",
        description="Exporte en CSV la liste des étudiants en retard de paiement.",
    )
    parseur.add_argument(
        "--date-limite",
        type=_date_iso,
        required=True,
        help="date limite de paiement (AAAA-MM-JJ) : on est en retard une fois qu'elle est passée.",
    )
    parseur.add_argument(
        "--annee",
        default=None,
        help="année universitaire à contrôler (ex. 2026-2027) ; défaut : toutes.",
    )
    parseur.add_argument(
        "--sortie",
        type=Path,
        default=Path("sorties/retards.csv"),
        help="fichier CSV produit (défaut : sorties/retards.csv).",
    )
    parseur.add_argument(
        "--journal",
        type=Path,
        default=Path("sorties/retards.log"),
        help="fichier du journal (défaut : sorties/retards.log).",
    )
    return parseur


def _configurer_journal(chemin: Path) -> list[logging.Handler]:
    """Branche le journal sur un fichier et sur l'écran ; renvoie les gestionnaires créés."""
    try:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        fichier = logging.FileHandler(chemin, encoding="utf-8")
    except OSError as erreur:
        raise FichierError(f"Journal impossible à ouvrir ({chemin}) : {erreur}") from erreur
    ecran = logging.StreamHandler()
    format_journal = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    gestionnaires: list[logging.Handler] = [fichier, ecran]
    for gestionnaire in gestionnaires:
        gestionnaire.setFormatter(format_journal)
        JOURNAL.addHandler(gestionnaire)
    JOURNAL.setLevel(logging.INFO)
    return gestionnaires


def _executer(args: argparse.Namespace) -> int:
    """Exécute la tâche (le journal est déjà configuré) et renvoie le code de retour."""
    JOURNAL.info("Début : date limite %s, année %s.", args.date_limite, args.annee or "toutes")
    try:
        if args.annee is not None:
            valider_annee(args.annee)
        stockage = creer_stockage()
    except ScolariteError as erreur:
        JOURNAL.error("Impossible de démarrer : %s", erreur)
        return 1
    try:
        retards = lister_retards(RegistreInscriptions(stockage), args.date_limite, args.annee)
        ecrire_csv(
            args.sortie,
            COLONNES_RETARDS,
            [
                {
                    "matricule": r.matricule,
                    "nom": r.nom,
                    "prenom": r.prenom,
                    "filiere": r.filiere,
                    "annee": r.annee,
                    "statut": r.statut.value,
                    "reste": r.reste,
                    "jours_de_retard": r.jours_de_retard,
                }
                for r in retards
            ],
        )
    except ScolariteError as erreur:
        JOURNAL.error("Échec : %s", erreur)
        return 1
    finally:
        stockage.fermer()
    JOURNAL.info(
        "Fin : %d inscription(s) en retard, exportée(s) dans %s.", len(retards), args.sortie
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Point d'entrée de la commande scolarite-retards ; renvoie le code de retour."""
    args = construire_parseur().parse_args(argv)
    try:
        gestionnaires = _configurer_journal(args.journal)
    except FichierError as erreur:
        print(f"Erreur : {erreur}", file=sys.stderr)
        return 1
    try:
        return _executer(args)
    finally:
        for gestionnaire in gestionnaires:
            JOURNAL.removeHandler(gestionnaire)
            gestionnaire.close()
