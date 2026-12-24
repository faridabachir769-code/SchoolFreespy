"""Importation de fichiers CSV et exportation d'états (JSON ou CSV).

L'importation lit quatre fichiers, dans cet ordre obligatoire (à cause des liens
entre les objets) : filieres.csv, etudiants.csv, inscriptions.csv, versements.csv.
Une ligne fautive est écartée et signalée avec son numéro, sans interrompre
l'importation. Un fichier introuvable ou mal formé lève FichierError.
"""

import csv
import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from scolarite.bilan import lire_bilan
from scolarite.erreurs import (
    DonneeInvalideError,
    ElementIntrouvableError,
    FichierError,
    ScolariteError,
)
from scolarite.modeles import Etudiant, Filiere
from scolarite.registre import RegistreInscriptions

FICHIERS_IMPORT = ("filieres.csv", "etudiants.csv", "inscriptions.csv", "versements.csv")
COLONNES_BILAN = (
    "matricule",
    "nom",
    "prenom",
    "filiere",
    "annee",
    "statut",
    "frais_dus",
    "total_verse",
    "reste",
)

Traitement = Callable[[dict[str, str]], None]


@dataclass(frozen=True)
class LigneRejetee:
    """Une ligne écartée pendant l'importation.

    Attributes:
        numero: numéro de la ligne dans le fichier (l'en-tête est la ligne 1).
        raison: message expliquant pourquoi la ligne a été écartée.
    """

    numero: int
    raison: str


@dataclass
class RapportImport:
    """Compte rendu de l'importation d'un fichier.

    Attributes:
        fichier: nom du fichier importé.
        importees: nombre de lignes enregistrées.
        rejetees: lignes écartées, avec leur numéro et la raison.
    """

    fichier: str
    importees: int = 0
    rejetees: list[LigneRejetee] = field(default_factory=list)


def _lire_csv(chemin: Path, colonnes: Sequence[str]) -> list[tuple[int, dict[str, str] | None]]:
    """Lit un CSV et renvoie (numéro de ligne, valeurs) pour chaque ligne de données.

    Les valeurs sont None quand la ligne n'a pas le bon nombre de champs.
    Lève FichierError si le fichier est introuvable, illisible ou sans les colonnes attendues.
    """
    lignes: list[tuple[int, dict[str, str] | None]] = []
    try:
        with chemin.open(newline="", encoding="utf-8-sig") as fichier:
            lecteur = csv.DictReader(fichier)
            presentes = lecteur.fieldnames or []
            manquantes = [colonne for colonne in colonnes if colonne not in presentes]
            if manquantes:
                raise FichierError(
                    f"{chemin.name} : colonne(s) manquante(s) : {', '.join(manquantes)} "
                    f"(attendu : {', '.join(colonnes)})."
                )
            for ligne in lecteur:
                numero = lecteur.line_num
                if None in ligne or any(valeur is None for valeur in ligne.values()):
                    lignes.append((numero, None))
                else:
                    lignes.append((numero, {cle: valeur.strip() for cle, valeur in ligne.items()}))
    except FileNotFoundError as erreur:
        raise FichierError(f"Fichier introuvable : {chemin}") from erreur
    except (OSError, UnicodeDecodeError, csv.Error) as erreur:
        raise FichierError(f"Lecture impossible de {chemin} : {erreur}") from erreur
    return lignes


def _entier(texte: str, champ: str) -> int:
    """Convertit un texte en entier ou lève DonneeInvalideError."""
    try:
        return int(texte)
    except ValueError:
        raise DonneeInvalideError(
            f"Le champ « {champ} » doit être un nombre entier (reçu : « {texte} »)."
        ) from None


def _date(texte: str) -> date:
    """Convertit un texte AAAA-MM-JJ en date ou lève DonneeInvalideError."""
    try:
        return date.fromisoformat(texte)
    except ValueError:
        raise DonneeInvalideError(
            f"« {texte} » n'est pas une date valide (attendu : AAAA-MM-JJ)."
        ) from None


def _importer(chemin: Path, colonnes: Sequence[str], traiter: Traitement) -> RapportImport:
    """Applique `traiter` à chaque ligne du fichier et fait le compte rendu.

    Seules les erreurs de l'application (ScolariteError) écartent une ligne : le reste
    est un vrai bogue et ne doit pas être caché.
    """
    rapport = RapportImport(fichier=chemin.name)
    for numero, valeurs in _lire_csv(chemin, colonnes):
        if valeurs is None:
            rapport.rejetees.append(LigneRejetee(numero, "nombre de champs incorrect."))
            continue
        try:
            traiter(valeurs)
        except ScolariteError as erreur:
            rapport.rejetees.append(LigneRejetee(numero, str(erreur)))
        else:
            rapport.importees += 1
    return rapport


def importer_filieres(registre: RegistreInscriptions, chemin: Path) -> RapportImport:
    """Importe les filières (colonnes : nom, frais)."""

    def traiter(valeurs: dict[str, str]) -> None:
        filiere = Filiere(valeurs["nom"], _entier(valeurs["frais"], "frais"))
        registre.stockage.enregistrer_filiere(filiere)

    return _importer(chemin, ("nom", "frais"), traiter)


def importer_etudiants(registre: RegistreInscriptions, chemin: Path) -> RapportImport:
    """Importe les étudiants (colonnes : matricule, nom, prenom)."""

    def traiter(valeurs: dict[str, str]) -> None:
        etudiant = Etudiant(valeurs["matricule"], valeurs["nom"], valeurs["prenom"])
        registre.stockage.enregistrer_etudiant(etudiant)

    return _importer(chemin, ("matricule", "nom", "prenom"), traiter)


def importer_inscriptions(registre: RegistreInscriptions, chemin: Path) -> RapportImport:
    """Importe les inscriptions (colonnes : matricule, filiere, annee).

    La filière est désignée par son nom : les identifiants sont créés par la base.
    """
    identifiants = {
        f.nom.casefold(): f.id for f in registre.stockage.lister_filieres() if f.id is not None
    }

    def traiter(valeurs: dict[str, str]) -> None:
        filiere_id = identifiants.get(valeurs["filiere"].casefold())
        if filiere_id is None:
            raise ElementIntrouvableError(f"Aucune filière nommée « {valeurs['filiere']} ».")
        registre.inscrire(valeurs["matricule"], filiere_id, valeurs["annee"])

    return _importer(chemin, ("matricule", "filiere", "annee"), traiter)


def importer_versements(registre: RegistreInscriptions, chemin: Path) -> RapportImport:
    """Importe les versements (colonnes : matricule, annee, montant, date).

    L'inscription est retrouvée par matricule et année. Passer par le registre
    applique les règles R2 et R4 et met le statut à jour (R3).
    """

    def traiter(valeurs: dict[str, str]) -> None:
        inscription = registre.rechercher(valeurs["matricule"], valeurs["annee"])
        if inscription is None or inscription.id is None:
            raise ElementIntrouvableError(
                f"Aucune inscription pour {valeurs['matricule']} en {valeurs['annee']}."
            )
        registre.enregistrer_versement(
            inscription.id, _entier(valeurs["montant"], "montant"), _date(valeurs["date"])
        )

    return _importer(chemin, ("matricule", "annee", "montant", "date"), traiter)


def importer_dossier(registre: RegistreInscriptions, dossier: Path) -> list[RapportImport]:
    """Importe les quatre fichiers d'un dossier, dans l'ordre, dans une base vide.

    Refuse d'importer si la base contient déjà des données, pour ne pas enregistrer
    deux fois les mêmes versements. Lève FichierError si un fichier manque.
    """
    manquants = [nom for nom in FICHIERS_IMPORT if not (dossier / nom).is_file()]
    if manquants:
        raise FichierError(f"Fichier(s) manquant(s) dans {dossier} : {', '.join(manquants)}.")
    stockage = registre.stockage
    if stockage.lister_filieres() or stockage.lister_etudiants():
        raise DonneeInvalideError(
            "L'importation est réservée à une base vide : la base contient déjà des données."
        )
    return [
        importer_filieres(registre, dossier / "filieres.csv"),
        importer_etudiants(registre, dossier / "etudiants.csv"),
        importer_inscriptions(registre, dossier / "inscriptions.csv"),
        importer_versements(registre, dossier / "versements.csv"),
    ]


def ecrire_csv(
    chemin: Path, colonnes: Sequence[str], lignes: Iterable[Mapping[str, object]]
) -> None:
    """Écrit un fichier CSV (UTF-8, avec en-tête) en créant le dossier si besoin."""
    try:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        with chemin.open("w", newline="", encoding="utf-8") as fichier:
            ecrivain = csv.DictWriter(fichier, fieldnames=list(colonnes), lineterminator="\n")
            ecrivain.writeheader()
            ecrivain.writerows(lignes)
    except OSError as erreur:
        raise FichierError(f"Écriture impossible de {chemin} : {erreur}") from erreur


def exporter_bilan(registre: RegistreInscriptions, chemin: Path, annee: str | None = None) -> int:
    """Exporte le bilan des paiements (une ligne par inscription) en JSON ou en CSV.

    Le format est choisi d'après l'extension du fichier (.json ou .csv).
    Renvoie le nombre de lignes écrites.
    """
    suffixe = chemin.suffix.lower()
    if suffixe not in (".json", ".csv"):
        raise FichierError(f"Format non pris en charge : « {chemin.suffix} » (.json ou .csv).")
    lignes = [
        {
            "matricule": ligne.matricule,
            "nom": ligne.nom,
            "prenom": ligne.prenom,
            "filiere": ligne.filiere,
            "annee": ligne.annee,
            "statut": ligne.statut.value,
            "frais_dus": ligne.frais_dus,
            "total_verse": ligne.total_verse,
            "reste": ligne.reste,
        }
        for ligne in lire_bilan(registre, annee)
    ]
    if suffixe == ".csv":
        ecrire_csv(chemin, COLONNES_BILAN, lignes)
        return len(lignes)
    try:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        with chemin.open("w", encoding="utf-8") as fichier:
            json.dump(lignes, fichier, ensure_ascii=False, indent=2)
    except OSError as erreur:
        raise FichierError(f"Écriture impossible de {chemin} : {erreur}") from erreur
    return len(lignes)
