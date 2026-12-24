"""Menu en ligne de commande.

Chaque entrée est une fonction qui reçoit le registre. Pour ajouter une
fonction (import, export, statistiques...), écrire une fonction du même
modèle et l'ajouter au dictionnaire ENTREES.
"""

from collections.abc import Callable
from datetime import date

from scolarite.erreurs import DonneeInvalideError, ScolariteError
from scolarite.menu_donnees import ENTREES_DONNEES
from scolarite.modeles import Etudiant, Filiere
from scolarite.registre import RegistreInscriptions
from scolarite.stockage_postgres import creer_stockage

Action = Callable[[RegistreInscriptions], None]


def _lire(invite: str) -> str:
    """Lit une ligne saisie, sans espaces superflus."""
    return input(invite).strip()


def _lire_entier(invite: str) -> int:
    """Lit un nombre entier ou lève DonneeInvalideError."""
    return _vers_entier(_lire(invite))


def _vers_entier(texte: str) -> int:
    """Convertit un texte en entier ou lève DonneeInvalideError."""
    try:
        return int(texte)
    except ValueError:
        raise DonneeInvalideError(f"« {texte} » n'est pas un nombre entier.") from None


def _lire_date(invite: str) -> date:
    """Lit une date AAAA-MM-JJ ; une saisie vide donne la date du jour."""
    texte = _lire(invite)
    if not texte:
        return date.today()
    try:
        return date.fromisoformat(texte)
    except ValueError:
        raise DonneeInvalideError(f"« {texte} » n'est pas une date (AAAA-MM-JJ).") from None


def _fcfa(montant: int) -> str:
    """Formate un montant : 100000 -> « 100 000 FCFA »."""
    return f"{montant:,}".replace(",", " ") + " FCFA"


def ajouter_etudiant(registre: RegistreInscriptions) -> None:
    """Ajoute un étudiant."""
    etudiant = Etudiant(_lire("Matricule : "), _lire("Nom : "), _lire("Prénom : "))
    registre.stockage.enregistrer_etudiant(etudiant)
    print(f"Étudiant ajouté : {etudiant.matricule} {etudiant.nom} {etudiant.prenom}")


def lister_etudiants(registre: RegistreInscriptions) -> None:
    """Affiche tous les étudiants."""
    etudiants = registre.stockage.lister_etudiants()
    for e in etudiants:
        print(f"{e.matricule:<10} {e.nom} {e.prenom}")
    if not etudiants:
        print("Aucun étudiant.")


def modifier_etudiant(registre: RegistreInscriptions) -> None:
    """Modifie le nom et/ou le prénom d'un étudiant (vide = inchangé)."""
    etudiant = registre.stockage.retrouver_etudiant(_lire("Matricule : "))
    nom = _lire(f"Nouveau nom [{etudiant.nom}] : ")
    prenom = _lire(f"Nouveau prénom [{etudiant.prenom}] : ")
    if nom:
        etudiant.nom = nom
    if prenom:
        etudiant.prenom = prenom
    registre.stockage.modifier_etudiant(etudiant)
    print("Étudiant modifié.")


def ajouter_filiere(registre: RegistreInscriptions) -> None:
    """Ajoute une filière."""
    filiere = Filiere(_lire("Nom de la filière : "), _lire_entier("Frais (FCFA) : "))
    enregistree = registre.stockage.enregistrer_filiere(filiere)
    print(f"Filière ajoutée avec l'id {enregistree.id}.")


def lister_filieres(registre: RegistreInscriptions) -> None:
    """Affiche toutes les filières."""
    filieres = registre.stockage.lister_filieres()
    for f in filieres:
        print(f"{f.id:>3}  {f.nom:<25} {_fcfa(f.frais)}")
    if not filieres:
        print("Aucune filière.")


def modifier_filiere(registre: RegistreInscriptions) -> None:
    """Modifie le nom et/ou les frais d'une filière (vide = inchangé)."""
    ancienne = registre.stockage.retrouver_filiere(_lire_entier("Id de la filière : "))
    nom = _lire(f"Nouveau nom [{ancienne.nom}] : ") or ancienne.nom
    frais_saisis = _lire(f"Nouveaux frais [{ancienne.frais}] : ")
    frais = _vers_entier(frais_saisis) if frais_saisis else ancienne.frais
    registre.stockage.modifier_filiere(Filiere(nom=nom, frais=frais, id=ancienne.id))
    print("Filière modifiée.")


def inscrire(registre: RegistreInscriptions) -> None:
    """Inscrit un étudiant à une filière pour une année."""
    inscription = registre.inscrire(
        _lire("Matricule : "),
        _lire_entier("Id de la filière : "),
        _lire("Année universitaire (ex. 2026-2027) : "),
    )
    print(f"Inscription n°{inscription.id} créée ({inscription.statut.libelle}).")


def rechercher_inscription(registre: RegistreInscriptions) -> None:
    """Recherche l'inscription d'un étudiant pour une année."""
    inscription = registre.rechercher(_lire("Matricule : "), _lire("Année : "))
    if inscription is None or inscription.id is None:
        print("Aucune inscription trouvée.")
        return
    stockage = registre.stockage
    print(
        f"Inscription n°{inscription.id} : {inscription.etudiant.nom} "
        f"({inscription.statut.libelle}) - versé {_fcfa(stockage.total_verse(inscription.id))}, "
        f"reste {_fcfa(stockage.reste_a_payer(inscription.id))}"
    )


def lister_inscriptions(registre: RegistreInscriptions) -> None:
    """Affiche les inscriptions (toutes ou d'une année)."""
    annee = _lire("Année (vide = toutes) : ") or None
    inscriptions = registre.lister(annee)
    for i in inscriptions:
        print(
            f"n°{i.id:<4} {i.matricule:<10} {i.etudiant.nom:<15} filière {i.filiere_id:<3} "
            f"{i.annee_universitaire}  {i.statut.libelle}"
        )
    if not inscriptions:
        print("Aucune inscription.")


def ajouter_versement(registre: RegistreInscriptions) -> None:
    """Enregistre un versement pour une inscription."""
    versement = registre.enregistrer_versement(
        _lire_entier("N° d'inscription : "),
        _lire_entier("Montant (FCFA) : "),
        _lire_date("Date AAAA-MM-JJ (vide = aujourd'hui) : "),
    )
    statut = registre.stockage.retrouver_inscription(versement.inscription_id).statut
    print(f"Versement n°{versement.id} enregistré. Inscription {statut.libelle}.")


def lister_versements(registre: RegistreInscriptions) -> None:
    """Affiche les versements d'une inscription."""
    inscription_id = _lire_entier("N° d'inscription : ")
    stockage = registre.stockage
    inscription = stockage.retrouver_inscription(inscription_id)
    for v in stockage.lister_versements(inscription_id):
        print(f"{v.date_versement}  {_fcfa(v.montant)}")
    print(
        f"Statut : {inscription.statut.libelle} - "
        f"versé {_fcfa(stockage.total_verse(inscription_id))}, "
        f"reste {_fcfa(stockage.reste_a_payer(inscription_id))}"
    )


# Numéro de l'entrée -> (libellé, action). Farida ajoute ses entrées ici (12, 13...).
ENTREES: dict[str, tuple[str, Action]] = {
    "1": ("Ajouter un étudiant", ajouter_etudiant),
    "2": ("Lister les étudiants", lister_etudiants),
    "3": ("Modifier un étudiant", modifier_etudiant),
    "4": ("Ajouter une filière", ajouter_filiere),
    "5": ("Lister les filières", lister_filieres),
    "6": ("Modifier une filière", modifier_filiere),
    "7": ("Inscrire un étudiant", inscrire),
    "8": ("Rechercher une inscription", rechercher_inscription),
    "9": ("Lister les inscriptions", lister_inscriptions),
    "10": ("Enregistrer un versement", ajouter_versement),
    "11": ("Voir les versements d'une inscription", lister_versements),
}


ENTREES.update(ENTREES_DONNEES)


def boucle(registre: RegistreInscriptions) -> None:
    """Affiche le menu après chaque opération jusqu'à « 0 » ou la fin de la saisie."""
    while True:
        print("\n=== Inscriptions et frais de scolarité ===")
        for numero, (libelle, _) in ENTREES.items():
            print(f"{numero:>2}. {libelle}")
        print(" 0. Quitter")
        try:
            choix = _lire("Votre choix : ")
            if choix == "0":
                return
            if choix not in ENTREES:
                print("Choix inconnu.")
                continue
            ENTREES[choix][1](registre)
        except ScolariteError as erreur:
            print(f"Erreur : {erreur}")
        except (EOFError, KeyboardInterrupt):
            print()
            return


def main() -> int:
    """Point d'entrée de l'application : renvoie le code de retour."""
    try:
        stockage = creer_stockage()
    except ScolariteError as erreur:
        print(f"Erreur : {erreur}")
        return 1
    try:
        boucle(RegistreInscriptions(stockage))
    finally:
        stockage.fermer()
    return 0
