"""Modèles du domaine : Étudiant, Inscription, Filière et Versement.

Aucune entrée/sortie, aucun SQL ici : uniquement des données et leur validation.
Les montants sont des entiers en FCFA.
"""

import re
from dataclasses import dataclass
from datetime import date
from enum import Enum

from scolarite.erreurs import DonneeInvalideError

_FORMAT_ANNEE = re.compile(r"^(\d{4})-(\d{4})$")


def _texte_non_vide(valeur: str, champ: str) -> str:
    """Retourne le texte sans espaces superflus ou lève DonneeInvalideError."""
    if not isinstance(valeur, str) or not valeur.strip():
        raise DonneeInvalideError(f"Le champ « {champ} » ne peut pas être vide.")
    return valeur.strip()


def valider_annee(annee: str) -> str:
    """Valide une année universitaire au format « 2026-2027 »."""
    texte = _texte_non_vide(annee, "année universitaire")
    correspondance = _FORMAT_ANNEE.match(texte)
    if correspondance is None or int(correspondance[2]) != int(correspondance[1]) + 1:
        raise DonneeInvalideError(
            f"Année universitaire invalide : « {texte} » (attendu : 2026-2027)."
        )
    return texte


class StatutInscription(Enum):
    """Statut d'une inscription (règle R3). La valeur est celle stockée en base."""

    EN_ATTENTE = "en_attente"
    VALIDEE = "validee"
    SOLDEE = "soldee"

    @property
    def libelle(self) -> str:
        """Texte lisible pour l'affichage."""
        return {
            StatutInscription.EN_ATTENTE: "en attente",
            StatutInscription.VALIDEE: "validée",
            StatutInscription.SOLDEE: "soldée",
        }[self]


class Etudiant:
    """Un étudiant, identifié par son matricule (données fictives)."""

    def __init__(self, matricule: str, nom: str, prenom: str) -> None:
        """Crée un étudiant ; refuse matricule, nom ou prénom vides."""
        self.matricule = matricule
        self.nom = nom
        self.prenom = prenom

    @property
    def matricule(self) -> str:
        """Identifiant unique de l'étudiant."""
        return self._matricule

    @matricule.setter
    def matricule(self, valeur: str) -> None:
        self._matricule = _texte_non_vide(valeur, "matricule")

    @property
    def nom(self) -> str:
        """Nom de famille, en majuscules."""
        return self._nom

    @nom.setter
    def nom(self, valeur: str) -> None:
        self._nom = _texte_non_vide(valeur, "nom").upper()

    @property
    def prenom(self) -> str:
        """Prénom."""
        return self._prenom

    @prenom.setter
    def prenom(self, valeur: str) -> None:
        self._prenom = _texte_non_vide(valeur, "prénom").title()

    def __eq__(self, autre: object) -> bool:
        """Deux étudiants sont égaux s'ils ont le même matricule."""
        if not isinstance(autre, Etudiant):
            return NotImplemented
        return self.matricule == autre.matricule

    def __hash__(self) -> int:
        """Hachage basé sur le matricule (cohérent avec __eq__)."""
        return hash(self.matricule)

    def __repr__(self) -> str:
        """Représentation lisible pour le débogage."""
        return f"Etudiant({self.matricule!r}, {self.nom!r}, {self.prenom!r})"


@dataclass
class Inscription:
    """Inscription annuelle d'un étudiant à une filière.

    Les frais dus ne sont pas copiés ici : ils viennent de la filière
    (une seule source de vérité).

    Attributes:
        etudiant: l'étudiant inscrit.
        filiere_id: identifiant de la filière suivie.
        annee_universitaire: année au format « 2026-2027 ».
        statut: statut de paiement (règle R3).
        id: identifiant attribué par le stockage (None avant l'enregistrement).
    """

    etudiant: Etudiant
    filiere_id: int
    annee_universitaire: str
    statut: StatutInscription = StatutInscription.EN_ATTENTE
    id: int | None = None

    def __post_init__(self) -> None:
        """Valide les champs à la création."""
        if isinstance(self.filiere_id, bool) or not isinstance(self.filiere_id, int):
            raise DonneeInvalideError("L'identifiant de filière doit être un entier.")
        self.annee_universitaire = valider_annee(self.annee_universitaire)

    @property
    def matricule(self) -> str:
        """Matricule de l'étudiant inscrit."""
        return self.etudiant.matricule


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
        if re.search(r"\d{2,}", self.nom):
            raise DonneeInvalideError("Un seul chiffre à la suite est permis dans le nom.")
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
