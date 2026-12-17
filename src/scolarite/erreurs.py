"""Exceptions de l'application."""


class ErreurScolarite(Exception):
    """Exception de base de l'application."""


class DonneeInvalideError(ErreurScolarite):
    """Une valeur fournie est incohérente (nom vide, montant négatif...)."""


class VersementTropEleveError(ErreurScolarite):
    """Le total des versements dépasserait les frais dus (règle R2)."""


class ElementIntrouvableError(ErreurScolarite):
    """L'élément demandé n'existe pas dans le stockage."""


class StockageError(ErreurScolarite):
    """Une opération de stockage a échoué (contrainte, connexion...)."""
