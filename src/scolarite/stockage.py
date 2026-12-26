"""Contrat de stockage (classe abstraite) et règles R1, R2 et R5.

Les règles sont écrites une seule fois ici : SQLite et PostgreSQL en héritent.
"""

from abc import ABC, abstractmethod
from typing import Any

from scolarite.erreurs import InscriptionDoubleError, VersementTropEleveError
from scolarite.modeles import Etudiant, Filiere, Inscription, StatutInscription, Versement


class Stockage(ABC):
    """Contrat que toute implémentation de stockage doit respecter."""

    @abstractmethod
    def fermer(self) -> None:
        """Ferme la connexion."""

    # --- Étudiants ------------------------------------------------------
    @abstractmethod
    def enregistrer_etudiant(self, etudiant: Etudiant) -> Etudiant:
        """Enregistre un étudiant (le matricule doit être nouveau)."""

    @abstractmethod
    def retrouver_etudiant(self, matricule: str) -> Etudiant:
        """Retrouve un étudiant (ElementIntrouvableError s'il n'existe pas)."""

    @abstractmethod
    def lister_etudiants(self) -> list[Etudiant]:
        """Liste tous les étudiants, triés par nom puis prénom."""

    @abstractmethod
    def modifier_etudiant(self, etudiant: Etudiant) -> None:
        """Modifie le nom et le prénom d'un étudiant existant."""

    # --- Utilisateurs ---------------------------------------------------
    @abstractmethod
    def compter_utilisateurs(self) -> int:
        """Renvoie le nombre de comptes."""

    @abstractmethod
    def enregistrer_utilisateur(self, identifiant: str, sel: str, empreinte: str) -> None:
        """Enregistre un compte (l'identifiant doit être nouveau)."""

    @abstractmethod
    def retrouver_utilisateur(self, identifiant: str) -> tuple[str, str] | None:
        """Renvoie (sel, empreinte) du compte, ou None."""

    # --- Corbeille ------------------------------------------------------
    @abstractmethod
    def supprimer_etudiant(self, matricule: str) -> None:
        """Met un étudiant à la corbeille (ses inscriptions sont conservées, mais masquées)."""

    @abstractmethod
    def restaurer_etudiant(self, matricule: str) -> None:
        """Sort un étudiant de la corbeille."""

    @abstractmethod
    def lister_corbeille(self) -> list[tuple[Etudiant, str]]:
        """Liste les étudiants supprimés avec leur date de suppression (AAAA-MM-JJ)."""

    # --- Filières -------------------------------------------------------
    @abstractmethod
    def enregistrer_filiere(self, filiere: Filiere) -> Filiere:
        """Enregistre une filière et la renvoie avec son identifiant."""

    @abstractmethod
    def retrouver_filiere(self, filiere_id: int) -> Filiere:
        """Retrouve une filière (ElementIntrouvableError si elle n'existe pas)."""

    @abstractmethod
    def lister_filieres(self) -> list[Filiere]:
        """Liste toutes les filières, triées par nom."""

    @abstractmethod
    def modifier_filiere(self, filiere: Filiere) -> None:
        """Modifie une filière existante (identifiée par son id)."""

    # --- Inscriptions ---------------------------------------------------
    @abstractmethod
    def rechercher_inscription(self, matricule: str, annee: str) -> Inscription | None:
        """Renvoie l'inscription d'un étudiant pour une année, ou None."""

    @abstractmethod
    def retrouver_inscription(self, inscription_id: int) -> Inscription:
        """Retrouve une inscription (ElementIntrouvableError si elle n'existe pas)."""

    @abstractmethod
    def lister_inscriptions(self, annee: str | None = None) -> list[Inscription]:
        """Liste les inscriptions, éventuellement pour une seule année."""

    @abstractmethod
    def modifier_statut(self, inscription_id: int, statut: StatutInscription) -> None:
        """Change le statut d'une inscription."""

    @abstractmethod
    def _inserer_inscription(self, inscription: Inscription) -> Inscription:
        """Insère l'inscription en base (sans contrôle de règle)."""

    # --- Versements -----------------------------------------------------
    @abstractmethod
    def retrouver_versement(self, versement_id: int) -> Versement:
        """Retrouve un versement (ElementIntrouvableError s'il n'existe pas)."""

    @abstractmethod
    def lister_versements(self, inscription_id: int) -> list[Versement]:
        """Liste les versements d'une inscription, du plus ancien au plus récent."""

    @abstractmethod
    def frais_dus(self, inscription_id: int) -> int:
        """Renvoie les frais de la filière liée à l'inscription."""

    @abstractmethod
    def total_verse(self, inscription_id: int, sauf_versement_id: int | None = None) -> int:
        """Renvoie le total versé, en ignorant éventuellement un versement."""

    @abstractmethod
    def _inserer_versement(self, versement: Versement) -> Versement:
        """Insère le versement en base (sans contrôle de règle)."""

    @abstractmethod
    def _mettre_a_jour_versement(self, versement: Versement) -> None:
        """Met à jour le versement en base (sans contrôle de règle)."""

    # --- Opérations qui appliquent les règles ----------------------------
    def enregistrer_inscription(self, inscription: Inscription) -> Inscription:
        """Enregistre une inscription après avoir vérifié R5 puis R1.

        R5 : l'étudiant et la filière doivent exister.
        R1 : une seule inscription par étudiant et par année universitaire.
        """
        self.retrouver_etudiant(inscription.matricule)
        self.retrouver_filiere(inscription.filiere_id)
        if self.rechercher_inscription(inscription.matricule, inscription.annee_universitaire):
            raise InscriptionDoubleError(
                f"L'étudiant {inscription.matricule} est déjà inscrit "
                f"pour {inscription.annee_universitaire}."
            )
        return self._inserer_inscription(inscription)

    def enregistrer_versement(self, versement: Versement) -> Versement:
        """Enregistre un versement après avoir vérifié R2."""
        self._verifier_r2(versement)
        return self._inserer_versement(versement)

    def modifier_versement(self, versement: Versement) -> None:
        """Modifie un versement après avoir vérifié R2."""
        self._verifier_r2(versement)
        self._mettre_a_jour_versement(versement)

    def reste_a_payer(self, inscription_id: int) -> int:
        """Renvoie ce qu'il reste à payer pour une inscription."""
        return self.frais_dus(inscription_id) - self.total_verse(inscription_id)

    def _verifier_r2(self, versement: Versement) -> None:
        """Refuse le versement si le total dépasserait les frais dus."""
        dus = self.frais_dus(versement.inscription_id)
        deja_verse = self.total_verse(versement.inscription_id, sauf_versement_id=versement.id)
        if deja_verse + versement.montant > dus:
            raise VersementTropEleveError(
                f"Versement refusé : {deja_verse} déjà versés + {versement.montant} "
                f"dépasse les frais dus ({dus})."
            )

    @staticmethod
    def _ligne_vers_etudiant(ligne: tuple[Any, ...]) -> Etudiant:
        """Transforme (matricule, nom, prenom) en Etudiant."""
        return Etudiant(ligne[0], ligne[1], ligne[2])

    @staticmethod
    def _ligne_vers_inscription(ligne: tuple[Any, ...]) -> Inscription:
        """Transforme (id, matricule, nom, prenom, filiere_id, annee, statut) en Inscription."""
        return Inscription(
            id=ligne[0],
            etudiant=Etudiant(ligne[1], ligne[2], ligne[3]),
            filiere_id=ligne[4],
            annee_universitaire=ligne[5],
            statut=StatutInscription(ligne[6]),
        )
