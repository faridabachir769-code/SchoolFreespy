"""Lecture du registre pour préparer les états, les statistiques et les retards.

Ce module ne fait aucune entrée/sortie et ne contient pas de SQL : il passe
uniquement par les méthodes du stockage, donc il fonctionne avec SQLite
comme avec PostgreSQL.
"""

from dataclasses import dataclass
from datetime import date

from scolarite.modeles import StatutInscription
from scolarite.registre import RegistreInscriptions


@dataclass(frozen=True)
class LigneBilan:
    """Situation de paiement d'une inscription.

    Attributes:
        inscription_id: numéro de l'inscription.
        matricule: matricule de l'étudiant.
        nom: nom de l'étudiant.
        prenom: prénom de l'étudiant.
        filiere: nom de la filière suivie.
        annee: année universitaire (ex. « 2026-2027 »).
        statut: statut de l'inscription (règle R3).
        frais_dus: frais de la filière, en FCFA.
        total_verse: total des versements déjà faits, en FCFA.
    """

    inscription_id: int
    matricule: str
    nom: str
    prenom: str
    filiere: str
    annee: str
    statut: StatutInscription
    frais_dus: int
    total_verse: int

    @property
    def reste(self) -> int:
        """Ce qu'il reste à payer, en FCFA."""
        return self.frais_dus - self.total_verse


@dataclass(frozen=True)
class LigneVersement:
    """Un versement, avec les informations de son inscription.

    Attributes:
        inscription_id: numéro de l'inscription concernée.
        matricule: matricule de l'étudiant.
        filiere: nom de la filière suivie.
        annee: année universitaire de l'inscription.
        montant: montant versé, en FCFA.
        date_versement: date du paiement.
    """

    inscription_id: int
    matricule: str
    filiere: str
    annee: str
    montant: int
    date_versement: date


def lire_bilan(registre: RegistreInscriptions, annee: str | None = None) -> list[LigneBilan]:
    """Renvoie une ligne par inscription (toutes, ou celles d'une seule année)."""
    stockage = registre.stockage
    noms = {f.id: f.nom for f in stockage.lister_filieres() if f.id is not None}
    lignes: list[LigneBilan] = []
    for inscription in registre.lister(annee):
        if inscription.id is None:
            continue
        lignes.append(
            LigneBilan(
                inscription_id=inscription.id,
                matricule=inscription.matricule,
                nom=inscription.etudiant.nom,
                prenom=inscription.etudiant.prenom,
                filiere=noms[inscription.filiere_id],
                annee=inscription.annee_universitaire,
                statut=inscription.statut,
                frais_dus=stockage.frais_dus(inscription.id),
                total_verse=stockage.total_verse(inscription.id),
            )
        )
    return lignes


def lire_versements(
    registre: RegistreInscriptions, annee: str | None = None
) -> list[LigneVersement]:
    """Renvoie tous les versements (de toutes les inscriptions, ou d'une seule année)."""
    stockage = registre.stockage
    noms = {f.id: f.nom for f in stockage.lister_filieres() if f.id is not None}
    lignes: list[LigneVersement] = []
    for inscription in registre.lister(annee):
        if inscription.id is None:
            continue
        for versement in stockage.lister_versements(inscription.id):
            lignes.append(
                LigneVersement(
                    inscription_id=inscription.id,
                    matricule=inscription.matricule,
                    filiere=noms[inscription.filiere_id],
                    annee=inscription.annee_universitaire,
                    montant=versement.montant,
                    date_versement=versement.date_versement,
                )
            )
    return lignes
