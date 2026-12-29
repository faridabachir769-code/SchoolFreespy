"""Menu en ligne de commande.

Chaque entrée est une fonction qui reçoit le registre. Pour ajouter une
fonction (import, export, statistiques...), écrire une fonction du même
modèle et l'ajouter au dictionnaire ENTREES.
"""

import os  # pour effacer l'écran
import re  # pour vérifier qu'un libellé ne contient que des lettres
from collections.abc import Callable  # type « fonction » pour les annotations
from datetime import date
from getpass import getpass  # saisie du mot de passe sans l'afficher

from scolarite.authentification import creer_compte, verifier
from scolarite.erreurs import DonneeInvalideError, ScolariteError
from scolarite.menu_donnees import ENTREES_DONNEES
from scolarite.modeles import Etudiant, Filiere
from scolarite.registre import RegistreInscriptions
from scolarite.stockage import Stockage
from scolarite.stockage_postgres import creer_stockage  # choisit SQLite ou PostgreSQL

# Une « Action » = une fonction qui reçoit le registre et ne renvoie rien.
Action = Callable[[RegistreInscriptions], None]


# Un libellé (département, nom de filière) : des lettres séparées par des espaces, tirets ou
# apostrophes. Pas de chiffre, pas d'autre symbole, pas de séparateur au début ni à la fin.
_FORMAT_LIBELLE = re.compile(r"^[^\W\d_]+(?:[ '’-]+[^\W\d_]+)*$")


_PETITS_MOTS = {"à", "de", "des", "du", "en", "et", "la", "le", "les"}


def _effacer_ecran() -> None:
    """Efface le terminal pour afficher un écran propre."""
    os.system("cls" if os.name == "nt" else "clear")  # noqa: S605  # commande fixe, sans saisie


def _pause() -> None:
    """Laisse le temps de lire le résultat avant de rafraîchir l'écran."""
    input("\nAppuyez sur Entrée pour revenir au menu...")


def _valider_libelle(texte: str, champ: str) -> str:
    """Valide un libellé (lettres seulement) et le met en majuscules initiales."""
    propre = " ".join(texte.split())  # retire les espaces en trop (début, fin, doublons)
    if not propre:  # rien, ou seulement des espaces
        raise DonneeInvalideError(f"Le champ « {champ} » ne peut pas être vide.")
    if not _FORMAT_LIBELLE.match(propre):
        raise DonneeInvalideError(
            f"Le champ « {champ} » doit contenir uniquement des lettres "
            "(pas de chiffre ni de caractère spécial)."
        )
    # Majuscule à chaque mot, sauf les petits mots : « génie des mines » -> « Génie des Mines ».
    mots = propre.title().split()
    return " ".join([mots[0]] + [m.lower() if m.lower() in _PETITS_MOTS else m for m in mots[1:]])


def _lire_libelle(invite: str, champ: str) -> str:
    """Lit un libellé et le valide tout de suite."""
    return _valider_libelle(_lire(invite), champ)


def _lire_nom_prenom(invite: str) -> tuple[str, str]:
    """Lit « nom prénom » sur une seule ligne : le dernier mot est le prénom."""
    mots = _lire(invite).split()  # split() sépare sur les espaces et ignore les espaces en trop
    if len(mots) < 2:
        raise DonneeInvalideError(
            "Saisissez le nom puis le prénom, séparés par une espace (ex. Moussa Ali). "
            "Prénom composé : utilisez un tiret (Jean-Pierre)."
        )
    return " ".join(mots[:-1]), mots[-1]  # « Dan Dano Rahila » -> (« Dan Dano », « Rahila »)


# Diplômes proposés et nombre de niveaux de chacun (Licence 1 à 3, Master 1 à 2, Doctorat 1 à 3).
DIPLOMES: dict[str, int] = {"Licence": 3, "Master": 2, "Doctorat": 3}


def _choisir(invite: str, options: list[str]) -> str:
    """Affiche une liste numérotée et renvoie l'option choisie (erreur si hors liste)."""
    for numero, option in enumerate(options, start=1):  # numérotation à partir de 1
        print(f"  {numero}. {option}")
    choix = _lire_entier(invite)  # refuse tout ce qui n'est pas un nombre
    if not 1 <= choix <= len(options):  # le numéro doit exister dans la liste
        raise DonneeInvalideError(f"Choix invalide : tapez un nombre entre 1 et {len(options)}.")
    return options[choix - 1]


def _lire_nom_filiere() -> str:
    """Demande département, filière, diplôme et niveau, puis les réunit en un nom."""
    # Chaque réponse est vérifiée tout de suite : l'erreur est signalée sans attendre la fin.
    departement = _lire_libelle("Département : ", "département")
    filiere = _lire_libelle("Filière : ", "filière")
    print("Diplôme :")
    diplome = _choisir("Numéro du diplôme : ", list(DIPLOMES))
    print(f"Niveau en {diplome} :")  # la liste des niveaux dépend du diplôme choisi
    niveau = _choisir("Numéro du niveau : ", [str(n) for n in range(1, DIPLOMES[diplome] + 1)])
    # La base n'a qu'une colonne « nom » : on y range les quatre informations, séparées par « - ».
    return f"{departement} - {filiere} - {diplome} {niveau}"


def _lire(invite: str) -> str:
    """Lit une ligne saisie, sans espaces superflus."""
    return input(invite).strip()  # input affiche `invite`, attend la saisie, .strip() nettoie


def _lire_entier(invite: str) -> int:
    """Lit un nombre entier ou lève DonneeInvalideError."""
    return _vers_entier(_lire(invite))  # lit le texte puis le convertit


def _vers_entier(texte: str) -> int:
    """Convertit un texte en entier ou lève DonneeInvalideError."""
    try:
        return int(texte)  # « 100000 » -> 100000
    except ValueError:  # int() échoue sur « abc » : on attrape cette erreur précise
        # On la remplace par NOTRE exception pour que le menu la gère comme les autres.
        # `from None` cache l'erreur technique d'origine (inutile pour l'utilisateur).
        raise DonneeInvalideError(f"« {texte} » n'est pas un nombre entier.") from None


def _lire_date(invite: str) -> date:
    """Lit une date AAAA-MM-JJ ; une saisie vide donne la date du jour."""
    texte = _lire(invite)
    if not texte:  # l'utilisateur a juste appuyé sur Entrée
        return date.today()
    try:
        return date.fromisoformat(texte)  # « 2026-12-15 » -> objet date
    except ValueError:  # format incorrect, ou date impossible (30 février...)
        raise DonneeInvalideError(f"« {texte} » n'est pas une date (AAAA-MM-JJ).") from None


def _fcfa(montant: int) -> str:
    """Formate un montant : 100000 -> « 100 000 FCFA »."""
    # f"{montant:,}" donne « 100,000 » ; on remplace la virgule par une espace.
    return f"{montant:,}".replace(",", " ") + " FCFA"


def ajouter_etudiant(registre: RegistreInscriptions) -> None:
    """Ajoute un étudiant."""
    matricule = _lire("Matricule : ")
    nom, prenom = _lire_nom_prenom("Nom et prénom (ex. Moussa Ali) : ")  # sur une seule ligne
    etudiant = Etudiant(matricule, nom, prenom)  # valide : lettres seulement, majuscule initiale
    if any(e.matricule == etudiant.matricule for e, _ in registre.stockage.lister_corbeille()):
        raise DonneeInvalideError(
            "Ce matricule est dans la corbeille : restaurez l'étudiant (entrée 17)."
        )
    registre.stockage.enregistrer_etudiant(etudiant)  # écrit dans la base
    print(f"Étudiant ajouté : {etudiant.matricule} {etudiant.nom} {etudiant.prenom}")


def lister_etudiants(registre: RegistreInscriptions) -> None:
    """Affiche tous les étudiants."""
    etudiants = registre.stockage.lister_etudiants()
    for e in etudiants:
        print(f"{e.matricule:<10} {e.nom} {e.prenom}")  # :<10 = aligné à gauche sur 10 caractères
    if not etudiants:  # liste vide
        print("Aucun étudiant.")


def modifier_etudiant(registre: RegistreInscriptions) -> None:
    """Modifie le nom et/ou le prénom d'un étudiant (Entrée = inchangé)."""
    etudiant = registre.stockage.retrouver_etudiant(_lire("Matricule : "))  # erreur si inconnu
    # Une seule ligne ; l'ancienne valeur est montrée entre crochets ; Entrée = inchangé.
    question = f"Modifier ? [{etudiant.nom} {etudiant.prenom}] (o = oui, Entrée = non) : "
    if _lire(question).lower() != "o":
        print("Aucune modification.")
        return
    nom, prenom = _lire_nom_prenom("Nouveau nom et prénom : ")
    etudiant.nom = nom  # passe par le setter : validation + majuscule initiale
    etudiant.prenom = prenom
    registre.stockage.modifier_etudiant(etudiant)  # sauvegarde en base
    print("Étudiant modifié.")


def supprimer_etudiant(registre: RegistreInscriptions) -> None:
    """Met un étudiant à la corbeille, après confirmation."""
    etudiant = registre.stockage.retrouver_etudiant(_lire("Matricule : "))  # erreur si inconnu
    question = (
        f"Voulez-vous vraiment supprimer {etudiant.nom} {etudiant.prenom} ? "
        "(o = oui, Entrée = non) : "
    )
    if _lire(question).lower() != "o":
        print("Suppression annulée.")
        return
    registre.stockage.supprimer_etudiant(etudiant.matricule)
    print("Étudiant placé dans la corbeille.")


def voir_corbeille(registre: RegistreInscriptions) -> None:
    """Affiche les étudiants supprimés et propose d'en restaurer un."""
    supprimes = registre.stockage.lister_corbeille()
    if not supprimes:
        print("La corbeille est vide.")
        return
    for etudiant, jour in supprimes:
        print(f"{etudiant.matricule:<10} {etudiant.nom} {etudiant.prenom} (supprimé le {jour})")
    matricule = _lire("Matricule à restaurer (Entrée = aucun) : ")
    if matricule:
        registre.stockage.restaurer_etudiant(matricule)
        print("Étudiant restauré.")


def rechercher_etudiant(registre: RegistreInscriptions) -> None:
    """Recherche des étudiants par une partie du matricule, du nom ou du prénom."""
    terme = " ".join(_lire("Matricule, nom ou prénom : ").split()).casefold()
    if not terme:
        raise DonneeInvalideError("Saisissez au moins un caractère à rechercher.")
    trouves = [
        e
        for e in registre.stockage.lister_etudiants()
        if any(
            terme in texte.casefold()
            for texte in (e.matricule, f"{e.nom} {e.prenom}", f"{e.prenom} {e.nom}")
        )
    ]
    for e in trouves:
        print(f"{e.matricule:<10} {e.nom} {e.prenom}")
    if not trouves:
        print("Aucun étudiant trouvé.")


def ajouter_filiere(registre: RegistreInscriptions) -> None:
    """Ajoute une filière : département, filière, diplôme, niveau, puis prix."""
    nom = _lire_nom_filiere()
    frais = _lire_entier("Prix des frais (FCFA) : ")
    enregistree = registre.stockage.enregistrer_filiere(Filiere(nom, frais))  # avec son id
    print(f"Filière ajoutée avec l'id {enregistree.id} : {enregistree.nom}")


def lister_filieres(registre: RegistreInscriptions) -> None:
    """Affiche toutes les filières."""
    filieres = registre.stockage.lister_filieres()
    for f in filieres:
        print(f"{f.id:>3}  {f.nom:<55} {_fcfa(f.frais)}")  # :>3 = aligné à droite sur 3 caractères
    if not filieres:
        print("Aucune filière.")


def modifier_filiere(registre: RegistreInscriptions) -> None:
    """Modifie le nom et/ou les frais d'une filière (Entrée = inchangé)."""
    ancienne = registre.stockage.retrouver_filiere(_lire_entier("Id de la filière : "))
    nom = ancienne.nom
    if _lire(f"Changer le nom [{ancienne.nom}] ? (o = oui, Entrée = non) : ").lower() == "o":
        nom = _lire_nom_filiere()  # on repose les questions
    frais_saisis = _lire(f"Nouveaux frais [{ancienne.frais}] (Entrée = inchangé) : ")
    frais = _vers_entier(frais_saisis) if frais_saisis else ancienne.frais
    # Filiere est « frozen » (non modifiable) : on en crée une nouvelle avec le même id.
    registre.stockage.modifier_filiere(Filiere(nom=nom, frais=frais, id=ancienne.id))
    print("Filière modifiée.")


def inscrire(registre: RegistreInscriptions) -> None:
    """Inscrit un étudiant déjà ajouté à une filière existante pour une année."""
    stockage = registre.stockage
    matricule = _lire("Matricule de l'étudiant (déjà ajouté) : ")
    stockage.retrouver_etudiant(matricule)  # signale tout de suite un matricule inconnu (R5)
    lister_filieres(registre)  # montre les filières pour choisir l'id
    filiere_id = _lire_entier("Id de la filière : ")
    stockage.retrouver_filiere(filiere_id)  # signale tout de suite une filière inconnue (R5)
    annee = _lire("Année universitaire (ex. 2026-2027) : ")
    inscription = registre.inscrire(matricule, filiere_id, annee)  # R1 vérifiée ici
    print(f"Inscription n°{inscription.id} créée ({inscription.statut.libelle}).")
    print("(Le statut passe à « validée » au premier versement.)")


def rechercher_inscription(registre: RegistreInscriptions) -> None:
    """Recherche l'inscription d'un étudiant pour une année."""
    inscription = registre.rechercher(_lire("Matricule : "), _lire("Année : "))
    if inscription is None or inscription.id is None:  # rien trouvé
        print("Aucune inscription trouvée.")
        return  # on sort de la fonction ici
    stockage = registre.stockage
    print(
        f"Inscription n°{inscription.id} : {inscription.etudiant.nom} "
        f"{inscription.etudiant.prenom} "
        f"({inscription.statut.libelle}) - versé {_fcfa(stockage.total_verse(inscription.id))}, "
        f"reste {_fcfa(stockage.reste_a_payer(inscription.id))}"
    )


def lister_inscriptions(registre: RegistreInscriptions) -> None:
    """Affiche les inscriptions (toutes ou d'une année)."""
    # Saisie vide -> None = pas de filtre.
    annee = _lire("Année à afficher (Entrée sans rien taper = toutes les années) : ") or None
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
    inscription_id = _lire_entier("N° d'inscription : ")
    registre.stockage.retrouver_inscription(inscription_id)  # signale tout de suite un n° inconnu
    versement = registre.enregistrer_versement(  # R2, R4 puis mise à jour du statut (R3)
        inscription_id,
        _lire_entier("Montant (FCFA) : "),
        _lire_date("Date AAAA-MM-JJ (vide = aujourd'hui) : "),
    )
    # On relit l'inscription pour afficher son nouveau statut.
    statut = registre.stockage.retrouver_inscription(versement.inscription_id).statut
    print(f"Versement n°{versement.id} enregistré. Inscription {statut.libelle}.")


def lister_versements(registre: RegistreInscriptions) -> None:
    """Affiche les versements d'une inscription."""
    inscription_id = _lire_entier("N° d'inscription : ")
    stockage = registre.stockage
    inscription = stockage.retrouver_inscription(inscription_id)  # erreur si elle n'existe pas
    for v in stockage.lister_versements(inscription_id):
        print(f"{v.date_versement}  {_fcfa(v.montant)}")
    print(
        f"Statut : {inscription.statut.libelle} - "
        f"versé {_fcfa(stockage.total_verse(inscription_id))}, "
        f"reste {_fcfa(stockage.reste_a_payer(inscription_id))}"
    )


# Numéro de l'entrée -> (libellé, action). Farida ajoute ses entrées ici (12, 13...).
# Les clés sont des textes car input() renvoie toujours du texte.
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
ENTREES["16"] = ("Supprimer un étudiant", supprimer_etudiant)
ENTREES["17"] = ("Corbeille (voir et restaurer)", voir_corbeille)
ENTREES["18"] = ("Rechercher un étudiant", rechercher_etudiant)


def boucle(registre: RegistreInscriptions) -> None:
    """Affiche le menu après chaque opération jusqu'à « 0 » ou la fin de la saisie."""
    while True:  # boucle infinie : on en sort avec return
        _effacer_ecran()  # écran rafraîchi à chaque tour : on repart d'un menu propre
        print("=== Inscriptions et frais de scolarité ===")
        for numero, (libelle, _) in ENTREES.items():  # le _ ignore la fonction ici
            print(f"{numero:>2}. {libelle}")
        print(" 0. Quitter")
        try:
            choix = _lire("Votre choix : ")
            if choix == "0":
                return  # quitte la boucle et donc la fonction
            if choix in ENTREES:
                ENTREES[choix][1](registre)  # [1] = la fonction ; on l'appelle avec le registre
            else:
                print("Choix inconnu.")
        except ScolariteError as erreur:
            # Toute erreur « métier » (règle violée, saisie invalide, introuvable...) :
            # message clair, et le menu continue. Pas de trace d'appels.
            print(f"Erreur : {erreur}")
        except (EOFError, KeyboardInterrupt):
            # Fin de saisie (Ctrl+D) ou Ctrl+C : on quitte proprement.
            print()
            return
        try:
            _pause()  # laisse lire le résultat (ou l'erreur) avant d'effacer l'écran
        except (EOFError, KeyboardInterrupt):
            print()
            return


def authentifier(stockage: Stockage) -> bool:
    """Écran de connexion : crée le premier compte, sinon laisse trois essais."""
    _effacer_ecran()
    print("=== Connexion ===")
    try:
        if stockage.compter_utilisateurs() == 0:
            print("Premier lancement : créez votre compte.")
            identifiant = _lire("Identifiant : ")
            mot_de_passe = getpass("Mot de passe (6 caractères minimum) : ")
            if getpass("Confirmez le mot de passe : ") != mot_de_passe:
                print("Les deux mots de passe sont différents.")
                return False
            creer_compte(stockage, identifiant, mot_de_passe)
            return True
        for essais_restants in (2, 1, 0):
            identifiant = _lire("Identifiant : ")
            if verifier(stockage, identifiant, getpass("Mot de passe : ")):
                return True
            print(f"Identifiant ou mot de passe incorrect. Essais restants : {essais_restants}")
    except ScolariteError as erreur:
        print(f"Erreur : {erreur}")
    except (EOFError, KeyboardInterrupt):
        print()
    return False


def main() -> int:
    """Point d'entrée de l'application : renvoie le code de retour."""
    try:
        stockage = creer_stockage()  # lit la variable d'environnement STOCKAGE
    except ScolariteError as erreur:  # par exemple : STOCKAGE=mongodb
        print(f"Erreur : {erreur}")
        return 1  # code de retour 1 = échec
    try:
        if not authentifier(stockage):
            return 1
        boucle(RegistreInscriptions(stockage))
    finally:
        stockage.fermer()  # exécuté quoi qu'il arrive : la base est toujours fermée
    return 0  # code de retour 0 = succès
