"""Modèles du domaine : Étudiant, Inscription, Filière et Versement.

Aucune entrée/sortie, aucun SQL ici : uniquement des données et leur validation.
Les montants sont des entiers en FCFA.
"""

import re  # re = expressions régulières, pour vérifier le format « 2026-2027 »
from dataclasses import dataclass  # décorateur qui fabrique automatiquement __init__, __repr__...
from datetime import date  # type « date » (utilisé par Versement)
from enum import Enum  # pour créer une énumération (liste fermée de valeurs)

from scolarite.erreurs import DonneeInvalideError  # notre exception pour les valeurs incohérentes

# Motif de l'année : 4 chiffres, un tiret, 4 chiffres. Les parenthèses « capturent » chaque année.
# Le r devant la chaîne = « raw » : le backslash est pris tel quel. ^ = début, $ = fin.
_FORMAT_ANNEE = re.compile(r"^(\d{4})-(\d{4})$")

# Motif d'un nom ou d'un prénom : uniquement des LETTRES (accents compris),
# sans chiffre. L'espace, le tiret et l'apostrophe sont permis entre deux groupes de lettres
# (Jean-Pierre, N'Diaye). [^\W\d_] = « tout caractère de mot qui n'est ni chiffre ni _ » = lettre.
_FORMAT_NOM = re.compile(r"^[^\W\d_]+(?:[ '’-][^\W\d_]+)*$")


def _texte_non_vide(valeur: str, champ: str) -> str:
    """Retourne le texte sans espaces superflus ou lève DonneeInvalideError."""
    # Refuse ce qui n'est pas du texte, ou du texte vide / fait uniquement d'espaces.
    if not isinstance(valeur, str) or not valeur.strip():
        # `champ` sert à écrire un message précis (« Le champ « nom » ... »).
        raise DonneeInvalideError(f"Le champ « {champ} » ne peut pas être vide.")
    return valeur.strip()  # on renvoie le texte nettoyé (sans espaces au début/à la fin)


def _nom_propre(valeur: str, champ: str) -> str:
    """Valide un nom ou un prénom et le met avec une majuscule initiale."""
    texte = " ".join(_texte_non_vide(valeur, champ).split())  # retire les espaces en trop
    if not _FORMAT_NOM.match(texte):  # un chiffre ou un symbole : refusé
        raise DonneeInvalideError(
            f"Le champ « {champ} » doit contenir uniquement des lettres "
            "(ni chiffre, ni caractère spécial ; espace, tiret et apostrophe sont permis)."
        )
    # .title() met la majuscule en tête de chaque morceau : « jean-pierre » -> « Jean-Pierre ».
    return texte.title()


def valider_annee(annee: str) -> str:
    """Valide une année universitaire au format « 2026-2027 »."""
    texte = _texte_non_vide(annee, "année universitaire")  # d'abord : pas vide
    correspondance = _FORMAT_ANNEE.match(texte)  # compare le texte au motif (ou None)
    # Deux cas d'erreur : mauvais format, OU la 2e année n'est pas la 1re + 1 (ex. 2026-2028).
    # correspondance[1] = première année capturée, correspondance[2] = seconde.
    if correspondance is None or int(correspondance[2]) != int(correspondance[1]) + 1:
        raise DonneeInvalideError(
            f"Année universitaire invalide : « {texte} » (attendu : 2026-2027)."
        )
    return texte  # tout est correct : on renvoie l'année


class StatutInscription(Enum):
    """Statut d'une inscription (règle R3). La valeur est celle stockée en base."""

    # Chaque ligne = un statut possible. Le texte à droite est ce qui est écrit dans la base
    # (et contrôlé par la contrainte CHECK de SQL). On ne peut pas en inventer d'autres.
    EN_ATTENTE = "en_attente"  # aucun versement
    VALIDEE = "validee"  # au moins un versement (première tranche réglée)
    SOLDEE = "soldee"  # tout est payé

    @property  # permet d'écrire statut.libelle (sans parenthèses) comme un attribut
    def libelle(self) -> str:
        """Texte lisible pour l'affichage."""
        # Dictionnaire statut -> texte avec accents, puis [self] choisit celui du statut courant.
        return {
            StatutInscription.EN_ATTENTE: "en attente",
            StatutInscription.VALIDEE: "validée",
            StatutInscription.SOLDEE: "soldée",
        }[self]


class Etudiant:
    """Un étudiant, identifié par son matricule (données fictives)."""

    def __init__(self, matricule: str, nom: str, prenom: str) -> None:
        """Crée un étudiant ; refuse matricule, nom ou prénom vides."""
        # Ces trois lignes n'écrivent pas directement : elles passent par les « setters »
        # ci-dessous, qui valident la valeur. Un étudiant incohérent ne peut donc pas exister.
        self.matricule = matricule
        self.nom = nom
        self.prenom = prenom

    @property  # « getter » : lire etudiant.matricule appelle cette méthode
    def matricule(self) -> str:
        """Identifiant unique de l'étudiant."""
        return self._matricule  # le _ devant = attribut « privé » (stockage interne)

    @matricule.setter  # « setter » : écrire etudiant.matricule = "..." appelle cette méthode
    def matricule(self, valeur: str) -> None:
        self._matricule = _texte_non_vide(valeur, "matricule")  # valide puis range

    @property
    def nom(self) -> str:
        """Nom de famille, avec une majuscule initiale (lettres uniquement)."""
        return self._nom

    @nom.setter
    def nom(self, valeur: str) -> None:
        # « moussa » devient « Moussa » ; refuse chiffres, espaces et caractères spéciaux.
        self._nom = _nom_propre(valeur, "nom")

    @property
    def prenom(self) -> str:
        """Prénom, avec une majuscule initiale (lettres uniquement)."""
        return self._prenom

    @prenom.setter
    def prenom(self, valeur: str) -> None:
        # « ali » devient « Ali » ; mêmes règles que pour le nom.
        self._prenom = _nom_propre(valeur, "prénom")

    def __eq__(self, autre: object) -> bool:
        """Deux étudiants sont égaux s'ils ont le même matricule."""
        if not isinstance(autre, Etudiant):  # on ne compare pas un étudiant à autre chose
            return NotImplemented  # Python essaiera alors l'autre sens ou répondra « différent »
        return self.matricule == autre.matricule  # égalité = même matricule

    def __hash__(self) -> int:
        """Hachage basé sur le matricule (cohérent avec __eq__)."""
        # Nécessaire dès qu'on définit __eq__ : permet de mettre des étudiants dans un set/dict.
        return hash(self.matricule)

    def __repr__(self) -> str:
        """Représentation lisible pour le débogage."""
        return f"Etudiant({self.matricule!r}, {self.nom!r}, {self.prenom!r})"  # !r : guillemets


@dataclass  # fabrique __init__, __repr__ et __eq__ à partir des champs ci-dessous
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

    etudiant: Etudiant  # l'objet Etudiant complet (pas seulement son matricule)
    filiere_id: int  # on garde seulement l'identifiant de la filière
    annee_universitaire: str  # exemple : "2026-2027"
    statut: StatutInscription = StatutInscription.EN_ATTENTE  # valeur par défaut à la création
    id: int | None = None  # None tant que la base n'a pas donné d'identifiant

    def __post_init__(self) -> None:
        """Valide les champs à la création."""
        # __post_init__ s'exécute juste après le __init__ fabriqué par @dataclass.
        # isinstance(..., bool) : en Python, True est un entier ; on le refuse explicitement.
        if isinstance(self.filiere_id, bool) or not isinstance(self.filiere_id, int):
            raise DonneeInvalideError("L'identifiant de filière doit être un entier.")
        self.annee_universitaire = valider_annee(self.annee_universitaire)  # format vérifié

    @property
    def matricule(self) -> str:
        """Matricule de l'étudiant inscrit."""
        return self.etudiant.matricule  # raccourci pratique : inscription.matricule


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
