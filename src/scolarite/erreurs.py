"""Hiérarchie d'exceptions propre à l'application.

Toutes les erreurs héritent de ScolariteError : le menu n'a besoin de
capturer que cette classe (jamais Exception) pour afficher un message clair.
"""


class ScolariteError(Exception):
    """Exception de base de l'application."""


class DonneeInvalideError(ScolariteError):
    """Une valeur fournie est incohérente (vide, négative, mal formée...)."""


class InscriptionDoubleError(ScolariteError):
    """R1 : l'étudiant a déjà une inscription pour cette année universitaire."""


class VersementTropEleveError(ScolariteError):
    """R2 : le total des versements dépasserait les frais dus."""


class ElementIntrouvableError(ScolariteError):
    """L'élément demandé n'existe pas dans le stockage."""


class StockageError(ScolariteError):
    """Une opération de stockage a échoué (contrainte, connexion...)."""


class FichierError(ScolariteError):
    """Un fichier est introuvable, illisible ou mal formé (import, export)."""
