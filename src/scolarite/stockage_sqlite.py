"""Stockage SQLite.

Toutes les requêtes sont paramétrées (jamais de f-string contenant du SQL).
"""

import sqlite3
from datetime import date

from scolarite.erreurs import ElementIntrouvableError, StockageError
from scolarite.modeles import Etudiant, Filiere, Inscription, StatutInscription, Versement
from scolarite.stockage import Stockage

# Le schéma est une constante : il ne contient aucune valeur venant de l'utilisateur.
SCHEMA = """
CREATE TABLE IF NOT EXISTS etudiant (
    matricule TEXT PRIMARY KEY CHECK (length(trim(matricule)) > 0),
    nom       TEXT NOT NULL CHECK (length(trim(nom)) > 0),
    prenom    TEXT NOT NULL CHECK (length(trim(prenom)) > 0)
);

CREATE TABLE IF NOT EXISTS corbeille (
    matricule        TEXT PRIMARY KEY REFERENCES etudiant(matricule),
    date_suppression TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS utilisateur (
    identifiant TEXT PRIMARY KEY,
    sel         TEXT NOT NULL,
    empreinte   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS filiere (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    nom   TEXT    NOT NULL UNIQUE CHECK (length(trim(nom)) > 0),
    frais INTEGER NOT NULL CHECK (frais > 0)
);

CREATE TABLE IF NOT EXISTS inscription (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    matricule   TEXT    NOT NULL REFERENCES etudiant(matricule),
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

    # --- Étudiants ------------------------------------------------------
    def enregistrer_etudiant(self, etudiant: Etudiant) -> Etudiant:
        """Enregistre un étudiant (le matricule doit être nouveau)."""
        try:
            with self._connexion:
                self._connexion.execute(
                    "INSERT INTO etudiant (matricule, nom, prenom) VALUES (?, ?, ?)",
                    (etudiant.matricule, etudiant.nom, etudiant.prenom),
                )
        except sqlite3.Error as erreur:
            raise StockageError(f"Enregistrement de l'étudiant refusé : {erreur}") from erreur
        return etudiant

    def retrouver_etudiant(self, matricule: str) -> Etudiant:
        """Retrouve un étudiant par son matricule."""
        ligne = self._connexion.execute(
            "SELECT matricule, nom, prenom FROM etudiant WHERE matricule = ? "
            "AND matricule NOT IN (SELECT matricule FROM corbeille)",
            (matricule,),
        ).fetchone()
        if ligne is None:
            raise ElementIntrouvableError(f"Aucun étudiant avec le matricule {matricule}.")
        return self._ligne_vers_etudiant(ligne)

    def lister_etudiants(self) -> list[Etudiant]:
        """Liste tous les étudiants, triés par nom puis prénom."""
        lignes = self._connexion.execute(
            "SELECT matricule, nom, prenom FROM etudiant "
            "WHERE matricule NOT IN (SELECT matricule FROM corbeille) ORDER BY nom, prenom"
        ).fetchall()
        return [self._ligne_vers_etudiant(ligne) for ligne in lignes]

    def modifier_etudiant(self, etudiant: Etudiant) -> None:
        """Modifie le nom et le prénom d'un étudiant existant."""
        try:
            with self._connexion:
                curseur = self._connexion.execute(
                    "UPDATE etudiant SET nom = ?, prenom = ? WHERE matricule = ?",
                    (etudiant.nom, etudiant.prenom, etudiant.matricule),
                )
        except sqlite3.Error as erreur:
            raise StockageError(f"Modification de l'étudiant refusée : {erreur}") from erreur
        if curseur.rowcount == 0:
            raise ElementIntrouvableError(f"Aucun étudiant avec le matricule {etudiant.matricule}.")

    # --- Utilisateurs ---------------------------------------------------
    def compter_utilisateurs(self) -> int:
        """Renvoie le nombre de comptes."""
        return int(self._connexion.execute("SELECT COUNT(*) FROM utilisateur").fetchone()[0])

    def enregistrer_utilisateur(self, identifiant: str, sel: str, empreinte: str) -> None:
        """Enregistre un compte."""
        try:
            with self._connexion:
                self._connexion.execute(
                    "INSERT INTO utilisateur (identifiant, sel, empreinte) VALUES (?, ?, ?)",
                    (identifiant, sel, empreinte),
                )
        except sqlite3.Error as erreur:
            raise StockageError(f"Création du compte refusée : {erreur}") from erreur

    def retrouver_utilisateur(self, identifiant: str) -> tuple[str, str] | None:
        """Renvoie (sel, empreinte) du compte, ou None."""
        ligne = self._connexion.execute(
            "SELECT sel, empreinte FROM utilisateur WHERE identifiant = ?", (identifiant,)
        ).fetchone()
        return None if ligne is None else (ligne[0], ligne[1])

    # --- Corbeille ------------------------------------------------------
    def supprimer_etudiant(self, matricule: str) -> None:
        """Met un étudiant à la corbeille."""
        self.retrouver_etudiant(matricule)  # erreur si inconnu ou déjà supprimé
        with self._connexion:
            self._connexion.execute(
                "INSERT INTO corbeille (matricule, date_suppression) VALUES (?, ?)",
                (matricule, date.today().isoformat()),
            )

    def restaurer_etudiant(self, matricule: str) -> None:
        """Sort un étudiant de la corbeille."""
        with self._connexion:
            curseur = self._connexion.execute(
                "DELETE FROM corbeille WHERE matricule = ?", (matricule,)
            )
        if curseur.rowcount == 0:
            raise ElementIntrouvableError(f"Le matricule {matricule} n'est pas dans la corbeille.")

    def lister_corbeille(self) -> list[tuple[Etudiant, str]]:
        """Liste les étudiants supprimés avec leur date de suppression."""
        lignes = self._connexion.execute(
            "SELECT e.matricule, e.nom, e.prenom, c.date_suppression "
            "FROM corbeille c JOIN etudiant e ON e.matricule = c.matricule ORDER BY e.nom, e.prenom"
        ).fetchall()
        return [(self._ligne_vers_etudiant(ligne), ligne[3]) for ligne in lignes]

    # --- Inscriptions ---------------------------------------------------
    _SELECT_INSCRIPTION = (
        "SELECT i.id, e.matricule, e.nom, e.prenom, i.filiere_id, i.annee, i.statut "
        "FROM inscription i JOIN etudiant e ON e.matricule = i.matricule "
        "AND e.matricule NOT IN (SELECT matricule FROM corbeille) "
    )

    def rechercher_inscription(self, matricule: str, annee: str) -> Inscription | None:
        """Renvoie l'inscription d'un étudiant pour une année, ou None."""
        ligne = self._connexion.execute(
            self._SELECT_INSCRIPTION + "WHERE i.matricule = ? AND i.annee = ?",
            (matricule, annee),
        ).fetchone()
        return None if ligne is None else self._ligne_vers_inscription(ligne)

    def retrouver_inscription(self, inscription_id: int) -> Inscription:
        """Retrouve une inscription par son identifiant."""
        ligne = self._connexion.execute(
            self._SELECT_INSCRIPTION + "WHERE i.id = ?", (inscription_id,)
        ).fetchone()
        if ligne is None:
            raise ElementIntrouvableError(f"Aucune inscription avec l'id {inscription_id}.")
        return self._ligne_vers_inscription(ligne)

    def lister_inscriptions(self, annee: str | None = None) -> list[Inscription]:
        """Liste les inscriptions, éventuellement pour une seule année."""
        lignes = self._connexion.execute(
            self._SELECT_INSCRIPTION
            + "WHERE (? IS NULL OR i.annee = ?) ORDER BY i.annee, e.nom, i.id",
            (annee, annee),
        ).fetchall()
        return [self._ligne_vers_inscription(ligne) for ligne in lignes]

    def modifier_statut(self, inscription_id: int, statut: StatutInscription) -> None:
        """Change le statut d'une inscription."""
        try:
            with self._connexion:
                curseur = self._connexion.execute(
                    "UPDATE inscription SET statut = ? WHERE id = ?",
                    (statut.value, inscription_id),
                )
        except sqlite3.Error as erreur:
            raise StockageError(f"Modification du statut refusée : {erreur}") from erreur
        if curseur.rowcount == 0:
            raise ElementIntrouvableError(f"Aucune inscription avec l'id {inscription_id}.")

    def _inserer_inscription(self, inscription: Inscription) -> Inscription:
        """Insère une inscription."""
        try:
            with self._connexion:
                curseur = self._connexion.execute(
                    "INSERT INTO inscription (matricule, annee, statut, filiere_id) "
                    "VALUES (?, ?, ?, ?)",
                    (
                        inscription.matricule,
                        inscription.annee_universitaire,
                        inscription.statut.value,
                        inscription.filiere_id,
                    ),
                )
        except sqlite3.Error as erreur:
            raise StockageError(f"Enregistrement de l'inscription refusé : {erreur}") from erreur
        return Inscription(
            etudiant=inscription.etudiant,
            filiere_id=inscription.filiere_id,
            annee_universitaire=inscription.annee_universitaire,
            statut=inscription.statut,
            id=curseur.lastrowid,
        )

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
