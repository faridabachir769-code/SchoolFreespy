"""Registre des inscriptions : relie le domaine au stockage.

Il applique la règle R3 (statut selon les paiements). R1, R2, R4 et R5 sont
appliquées par les modèles et par le stockage.
"""

from datetime import date

from scolarite.modeles import Inscription, StatutInscription, Versement
from scolarite.stockage import Stockage


def calculer_statut(frais_dus: int, total_verse: int) -> StatutInscription:
    """R3 : déduit le statut d'après le total versé.

    Aucun versement : en attente. Premier versement : validée.
    Tout payé : soldée.
    """
    if total_verse >= frais_dus:
        return StatutInscription.SOLDEE
    if total_verse > 0:
        return StatutInscription.VALIDEE
    return StatutInscription.EN_ATTENTE


class RegistreInscriptions:
    """Service qui gère les inscriptions et fait évoluer leur statut."""

    def __init__(self, stockage: Stockage) -> None:
        """Crée le registre au-dessus d'un stockage (SQLite ou PostgreSQL)."""
        self._stockage = stockage

    @property
    def stockage(self) -> Stockage:
        """Le stockage utilisé (pour les étudiants et les filières)."""
        return self._stockage

    def inscrire(self, matricule: str, filiere_id: int, annee_universitaire: str) -> Inscription:
        """Inscrit un étudiant existant à une filière existante (R1 et R5)."""
        etudiant = self._stockage.retrouver_etudiant(matricule.strip())
        inscription = Inscription(etudiant, filiere_id, annee_universitaire)
        return self._stockage.enregistrer_inscription(inscription)

    def rechercher(self, matricule: str, annee_universitaire: str) -> Inscription | None:
        """Retrouve l'inscription d'un étudiant pour une année, ou None."""
        return self._stockage.rechercher_inscription(
            matricule.strip(), annee_universitaire.strip()
        )

    def lister(self, annee_universitaire: str | None = None) -> list[Inscription]:
        """Liste les inscriptions, éventuellement pour une seule année."""
        return self._stockage.lister_inscriptions(annee_universitaire)

    def enregistrer_versement(
        self, inscription_id: int, montant: int, date_versement: date
    ) -> Versement:
        """Enregistre un versement (R2, R4) puis met le statut à jour (R3)."""
        versement = self._stockage.enregistrer_versement(
            Versement(inscription_id, montant, date_versement)
        )
        self.actualiser_statut(inscription_id)
        return versement

    def modifier_versement(self, versement: Versement) -> None:
        """Modifie un versement (R2, R4) puis met le statut à jour (R3)."""
        self._stockage.modifier_versement(versement)
        self.actualiser_statut(versement.inscription_id)

    def actualiser_statut(self, inscription_id: int) -> StatutInscription:
        """R3 : recalcule le statut d'après les versements et l'enregistre."""
        statut = calculer_statut(
            self._stockage.frais_dus(inscription_id),
            self._stockage.total_verse(inscription_id),
        )
        self._stockage.modifier_statut(inscription_id, statut)
        return statut
