"""Modèles Filière et Versement."""

from dataclasses import dataclass
from datetime import date

from scolarite.erreurs import DonneeInvalideError


@dataclass(frozen=True)
class Filiere:
    """Un parcours d'études et le montant de ses frais de scolarité.

    Attributes:
        nom: nom de la filière (non vide).
        frais: montant des frais en FCFA (entier strictement positif).
        id: identifiant attribué par le stockage (None avant l'enregistrement).
    """

    nom: str
    frais: int
    id: int | None = None

    def __post_init__(self) -> None:
        """Refuse un nom vide ou des frais qui ne sont pas strictement positifs."""
        if not self.nom or not self.nom.strip():
            raise DonneeInvalideError("Le nom de la filière ne peut pas être vide.")
        if isinstance(self.frais, bool) or not isinstance(self.frais, int):
            raise DonneeInvalideError("Les frais doivent être un nombre entier.")
        if self.frais <= 0:
            raise DonneeInvalideError("Les frais d'une filière doivent être strictement positifs.")


@dataclass(frozen=True)
class Versement:
    """Un paiement partiel ou total des frais d'une inscription.

    Règle R4 : montant strictement positif, date qui n'est pas dans le futur.

    Attributes:
        inscription_id: identifiant de l'inscription concernée.
        montant: montant versé en FCFA (entier strictement positif).
        date_versement: date du paiement (pas dans le futur).
        id: identifiant attribué par le stockage (None avant l'enregistrement).
    """

    inscription_id: int
    montant: int
    date_versement: date
    id: int | None = None

    def __post_init__(self) -> None:
        """Applique la règle R4."""
        if isinstance(self.montant, bool) or not isinstance(self.montant, int):
            raise DonneeInvalideError("Le montant du versement doit être un nombre entier.")
        if self.montant <= 0:
            raise DonneeInvalideError("Le montant d'un versement doit être strictement positif.")
        if self.date_versement > date.today():
            raise DonneeInvalideError("La date d'un versement ne peut pas être dans le futur.")
