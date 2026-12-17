"""Contrat de stockage (classe abstraite) et règle R2.

La règle R2 (le total des versements ne dépasse jamais les frais dus) est
écrite une seule fois ici : SQLite et PostgreSQL en héritent.
"""

from abc import ABC, abstractmethod

from scolarite.erreurs import VersementTropEleveError
from scolarite.modeles import Filiere, Versement


class Stockage(ABC):
    """Contrat que toute implémentation de stockage doit respecter."""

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

    # --- Opérations qui appliquent la règle R2 ---------------------------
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
