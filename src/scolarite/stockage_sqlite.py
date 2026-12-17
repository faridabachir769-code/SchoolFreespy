"""Stockage SQLite."""

import sqlite3
from datetime import date

from scolarite.erreurs import ElementIntrouvableError, StockageError
from scolarite.modeles import Filiere, Versement
from scolarite.stockage import Stockage

# Le schéma est une constante : il ne contient aucune valeur venant de l'utilisateur.
# La table inscription est un minimum pour les clés étrangères : à aligner avec Hanifa.
SCHEMA = """
CREATE TABLE IF NOT EXISTS filiere (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    nom   TEXT    NOT NULL UNIQUE CHECK (length(trim(nom)) > 0),
    frais INTEGER NOT NULL CHECK (frais > 0)
);

CREATE TABLE IF NOT EXISTS inscription (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    matricule   TEXT    NOT NULL CHECK (length(trim(matricule)) > 0),
    annee       TEXT    NOT NULL,
    statut      TEXT    NOT NULL DEFAULT 'en_attente'
                CHECK (statut IN ('en_attente', 'validee', 'soldee')),
    filiere_id  INTEGER NOT NULL REFERENCES filiere(id),
    UNIQUE (matricule, annee)
);

CREATE TABLE IF NOT EXISTS versement (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    inscription_id INTEGER NOT NULL REFERENCES inscription(id),
    montant        INTEGER NOT NULL CHECK (montant > 0),
    date_versement TEXT    NOT NULL
);
"""


class StockageSqlite(Stockage):
    """Implémentation du stockage dans un fichier SQLite."""

    def __init__(self, chemin: str) -> None:
        """Ouvre (ou crée) la base et ses tables. ':memory:' pour une base en mémoire."""
        try:
            self._connexion = sqlite3.connect(chemin)
            self._connexion.execute("PRAGMA foreign_keys = ON")
            self._connexion.executescript(SCHEMA)
        except sqlite3.Error as erreur:
            raise StockageError(f"Impossible d'ouvrir la base : {erreur}") from erreur

    def fermer(self) -> None:
        """Ferme la connexion."""
        self._connexion.close()

    # --- Filières -------------------------------------------------------
    def enregistrer_filiere(self, filiere: Filiere) -> Filiere:
        """Enregistre une filière et la renvoie avec son identifiant."""
        try:
            with self._connexion:
                curseur = self._connexion.execute(
                    "INSERT INTO filiere (nom, frais) VALUES (?, ?)",
                    (filiere.nom, filiere.frais),
                )
        except sqlite3.Error as erreur:
            raise StockageError(f"Enregistrement de la filière refusé : {erreur}") from erreur
        return Filiere(nom=filiere.nom, frais=filiere.frais, id=curseur.lastrowid)

    def retrouver_filiere(self, filiere_id: int) -> Filiere:
        """Retrouve une filière par son identifiant."""
        ligne = self._connexion.execute(
            "SELECT id, nom, frais FROM filiere WHERE id = ?", (filiere_id,)
        ).fetchone()
        if ligne is None:
            raise ElementIntrouvableError(f"Aucune filière avec l'id {filiere_id}.")
        return Filiere(id=ligne[0], nom=ligne[1], frais=ligne[2])

    def lister_filieres(self) -> list[Filiere]:
        """Liste toutes les filières, triées par nom."""
        lignes = self._connexion.execute(
            "SELECT id, nom, frais FROM filiere ORDER BY nom"
        ).fetchall()
        return [Filiere(id=ligne[0], nom=ligne[1], frais=ligne[2]) for ligne in lignes]

    def modifier_filiere(self, filiere: Filiere) -> None:
        """Modifie une filière existante."""
        if filiere.id is None:
            raise ElementIntrouvableError("La filière n'a pas encore été enregistrée.")
        try:
            with self._connexion:
                curseur = self._connexion.execute(
                    "UPDATE filiere SET nom = ?, frais = ? WHERE id = ?",
                    (filiere.nom, filiere.frais, filiere.id),
                )
        except sqlite3.Error as erreur:
            raise StockageError(f"Modification de la filière refusée : {erreur}") from erreur
        if curseur.rowcount == 0:
            raise ElementIntrouvableError(f"Aucune filière avec l'id {filiere.id}.")

    # --- Versements -----------------------------------------------------
    def retrouver_versement(self, versement_id: int) -> Versement:
        """Retrouve un versement par son identifiant."""
        ligne = self._connexion.execute(
            "SELECT id, inscription_id, montant, date_versement FROM versement WHERE id = ?",
            (versement_id,),
        ).fetchone()
        if ligne is None:
            raise ElementIntrouvableError(f"Aucun versement avec l'id {versement_id}.")
        return self._ligne_vers_versement(ligne)

    def lister_versements(self, inscription_id: int) -> list[Versement]:
        """Liste les versements d'une inscription, du plus ancien au plus récent."""
        lignes = self._connexion.execute(
            "SELECT id, inscription_id, montant, date_versement FROM versement "
            "WHERE inscription_id = ? ORDER BY date_versement, id",
            (inscription_id,),
        ).fetchall()
        return [self._ligne_vers_versement(ligne) for ligne in lignes]

    def frais_dus(self, inscription_id: int) -> int:
        """Renvoie les frais de la filière liée à l'inscription."""
        ligne = self._connexion.execute(
            "SELECT filiere.frais FROM inscription "
            "JOIN filiere ON filiere.id = inscription.filiere_id "
            "WHERE inscription.id = ?",
            (inscription_id,),
        ).fetchone()
        if ligne is None:
            raise ElementIntrouvableError(f"Aucune inscription avec l'id {inscription_id}.")
        return int(ligne[0])

    def total_verse(self, inscription_id: int, sauf_versement_id: int | None = None) -> int:
        """Renvoie le total versé pour une inscription."""
        ligne = self._connexion.execute(
            "SELECT COALESCE(SUM(montant), 0) FROM versement "
            "WHERE inscription_id = ? AND (? IS NULL OR id <> ?)",
            (inscription_id, sauf_versement_id, sauf_versement_id),
        ).fetchone()
        return int(ligne[0])

    def _inserer_versement(self, versement: Versement) -> Versement:
        """Insère un versement."""
        try:
            with self._connexion:
                curseur = self._connexion.execute(
                    "INSERT INTO versement (inscription_id, montant, date_versement) "
                    "VALUES (?, ?, ?)",
                    (
                        versement.inscription_id,
                        versement.montant,
                        versement.date_versement.isoformat(),
                    ),
                )
        except sqlite3.Error as erreur:
            raise StockageError(f"Enregistrement du versement refusé : {erreur}") from erreur
        return Versement(
            inscription_id=versement.inscription_id,
            montant=versement.montant,
            date_versement=versement.date_versement,
            id=curseur.lastrowid,
        )

    def _mettre_a_jour_versement(self, versement: Versement) -> None:
        """Met à jour un versement."""
        if versement.id is None:
            raise ElementIntrouvableError("Le versement n'a pas encore été enregistré.")
        try:
            with self._connexion:
                curseur = self._connexion.execute(
                    "UPDATE versement SET inscription_id = ?, montant = ?, date_versement = ? "
                    "WHERE id = ?",
                    (
                        versement.inscription_id,
                        versement.montant,
                        versement.date_versement.isoformat(),
                        versement.id,
                    ),
                )
        except sqlite3.Error as erreur:
            raise StockageError(f"Modification du versement refusée : {erreur}") from erreur
        if curseur.rowcount == 0:
            raise ElementIntrouvableError(f"Aucun versement avec l'id {versement.id}.")

    @staticmethod
    def _ligne_vers_versement(ligne: tuple[int, int, int, str]) -> Versement:
        """Transforme une ligne de la base en objet Versement."""
        return Versement(
            id=ligne[0],
            inscription_id=ligne[1],
            montant=ligne[2],
            date_versement=date.fromisoformat(ligne[3]),
        )
