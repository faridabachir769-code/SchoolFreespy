"""Stockage PostgreSQL et choix du stockage par variable d'environnement.

Variables d'environnement :
    STOCKAGE      "sqlite" (défaut) ou "postgresql"
    SQLITE_CHEMIN chemin du fichier SQLite (défaut : scolarite.db)
    DATABASE_URL  adresse de connexion PostgreSQL

Nécessite le paquet psycopg (version 3) uniquement pour PostgreSQL.
"""

import os
from datetime import date
from typing import Any

from scolarite.erreurs import ElementIntrouvableError, StockageError
from scolarite.modeles import Etudiant, Filiere, Inscription, StatutInscription, Versement
from scolarite.stockage import Stockage
from scolarite.stockage_sqlite import StockageSqlite

SCHEMA_POSTGRES = """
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
    id    SERIAL PRIMARY KEY,
    nom   TEXT    NOT NULL UNIQUE CHECK (length(trim(nom)) > 0),
    frais INTEGER NOT NULL CHECK (frais > 0)
);

CREATE TABLE IF NOT EXISTS inscription (
    id          SERIAL PRIMARY KEY,
    matricule   TEXT    NOT NULL REFERENCES etudiant(matricule),
    annee       TEXT    NOT NULL,
    statut      TEXT    NOT NULL DEFAULT 'en_attente'
                CHECK (statut IN ('en_attente', 'validee', 'soldee')),
    filiere_id  INTEGER NOT NULL REFERENCES filiere(id),
    UNIQUE (matricule, annee)
);

CREATE TABLE IF NOT EXISTS versement (
    id             SERIAL PRIMARY KEY,
    inscription_id INTEGER NOT NULL REFERENCES inscription(id),
    montant        INTEGER NOT NULL CHECK (montant > 0),
    date_versement DATE    NOT NULL
);
"""


class StockagePostgres(Stockage):
    """Implémentation du stockage dans un serveur PostgreSQL."""

    def __init__(self, url: str) -> None:
        """Se connecte au serveur et crée les tables si besoin."""
        try:
            import psycopg
        except ImportError as erreur:
            raise StockageError("Le paquet psycopg est nécessaire pour PostgreSQL.") from erreur
        try:
            self._connexion: Any = psycopg.connect(url)
            with self._connexion.cursor() as curseur:
                curseur.execute(SCHEMA_POSTGRES)
            self._connexion.commit()
        except psycopg.Error as erreur:
            raise StockageError(f"Connexion PostgreSQL impossible : {erreur}") from erreur

    def fermer(self) -> None:
        """Ferme la connexion."""
        self._connexion.close()

    def _executer(self, requete: str, parametres: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
        """Exécute une requête paramétrée, valide la transaction et renvoie les lignes."""
        try:
            with self._connexion.cursor() as curseur:
                curseur.execute(requete, parametres)
                lignes = curseur.fetchall() if curseur.description else []
                self._ligne_modifiees = curseur.rowcount
            self._connexion.commit()
            return list(lignes)
        except Exception as erreur:  # noqa: BLE001 - psycopg.Error importé à la demande
            self._connexion.rollback()
            raise StockageError(f"Requête PostgreSQL refusée : {erreur}") from erreur

    # --- Étudiants ------------------------------------------------------
    def enregistrer_etudiant(self, etudiant: Etudiant) -> Etudiant:
        """Enregistre un étudiant (le matricule doit être nouveau)."""
        self._executer(
            "INSERT INTO etudiant (matricule, nom, prenom) VALUES (%s, %s, %s)",
            (etudiant.matricule, etudiant.nom, etudiant.prenom),
        )
        return etudiant

    def retrouver_etudiant(self, matricule: str) -> Etudiant:
        """Retrouve un étudiant par son matricule."""
        lignes = self._executer(
            "SELECT matricule, nom, prenom FROM etudiant WHERE matricule = %s "
            "AND matricule NOT IN (SELECT matricule FROM corbeille)",
            (matricule,),
        )
        if not lignes:
            raise ElementIntrouvableError(f"Aucun étudiant avec le matricule {matricule}.")
        return self._ligne_vers_etudiant(lignes[0])

    def lister_etudiants(self) -> list[Etudiant]:
        """Liste tous les étudiants, triés par nom puis prénom."""
        lignes = self._executer(
            "SELECT matricule, nom, prenom FROM etudiant "
            "WHERE matricule NOT IN (SELECT matricule FROM corbeille) ORDER BY nom, prenom"
        )
        return [self._ligne_vers_etudiant(ligne) for ligne in lignes]

    def modifier_etudiant(self, etudiant: Etudiant) -> None:
        """Modifie le nom et le prénom d'un étudiant existant."""
        self._executer(
            "UPDATE etudiant SET nom = %s, prenom = %s WHERE matricule = %s",
            (etudiant.nom, etudiant.prenom, etudiant.matricule),
        )
        if self._ligne_modifiees == 0:
            raise ElementIntrouvableError(f"Aucun étudiant avec le matricule {etudiant.matricule}.")

    # --- Utilisateurs ---------------------------------------------------
    def compter_utilisateurs(self) -> int:
        """Renvoie le nombre de comptes."""
        return int(self._executer("SELECT COUNT(*) FROM utilisateur")[0][0])

    def enregistrer_utilisateur(self, identifiant: str, sel: str, empreinte: str) -> None:
        """Enregistre un compte."""
        self._executer(
            "INSERT INTO utilisateur (identifiant, sel, empreinte) VALUES (%s, %s, %s)",
            (identifiant, sel, empreinte),
        )

    def retrouver_utilisateur(self, identifiant: str) -> tuple[str, str] | None:
        """Renvoie (sel, empreinte) du compte, ou None."""
        lignes = self._executer(
            "SELECT sel, empreinte FROM utilisateur WHERE identifiant = %s", (identifiant,)
        )
        return (lignes[0][0], lignes[0][1]) if lignes else None

    # --- Corbeille ------------------------------------------------------
    def supprimer_etudiant(self, matricule: str) -> None:
        """Met un étudiant à la corbeille."""
        self.retrouver_etudiant(matricule)  # erreur si inconnu ou déjà supprimé
        self._executer(
            "INSERT INTO corbeille (matricule, date_suppression) VALUES (%s, %s)",
            (matricule, date.today().isoformat()),
        )

    def restaurer_etudiant(self, matricule: str) -> None:
        """Sort un étudiant de la corbeille."""
        self._executer("DELETE FROM corbeille WHERE matricule = %s", (matricule,))
        if self._ligne_modifiees == 0:
            raise ElementIntrouvableError(f"Le matricule {matricule} n'est pas dans la corbeille.")

    def lister_corbeille(self) -> list[tuple[Etudiant, str]]:
        """Liste les étudiants supprimés avec leur date de suppression."""
        lignes = self._executer(
            "SELECT e.matricule, e.nom, e.prenom, c.date_suppression "
            "FROM corbeille c JOIN etudiant e ON e.matricule = c.matricule ORDER BY e.nom, e.prenom"
        )
        return [(self._ligne_vers_etudiant(ligne), ligne[3]) for ligne in lignes]

    # --- Inscriptions ---------------------------------------------------
    _SELECT_INSCRIPTION = (
        "SELECT i.id, e.matricule, e.nom, e.prenom, i.filiere_id, i.annee, i.statut "
        "FROM inscription i JOIN etudiant e ON e.matricule = i.matricule "
        "AND e.matricule NOT IN (SELECT matricule FROM corbeille) "
    )

    def rechercher_inscription(self, matricule: str, annee: str) -> Inscription | None:
        """Renvoie l'inscription d'un étudiant pour une année, ou None."""
        lignes = self._executer(
            self._SELECT_INSCRIPTION + "WHERE i.matricule = %s AND i.annee = %s",
            (matricule, annee),
        )
        return self._ligne_vers_inscription(lignes[0]) if lignes else None

    def retrouver_inscription(self, inscription_id: int) -> Inscription:
        """Retrouve une inscription par son identifiant."""
        lignes = self._executer(self._SELECT_INSCRIPTION + "WHERE i.id = %s", (inscription_id,))
        if not lignes:
            raise ElementIntrouvableError(f"Aucune inscription avec l'id {inscription_id}.")
        return self._ligne_vers_inscription(lignes[0])

    def lister_inscriptions(self, annee: str | None = None) -> list[Inscription]:
        """Liste les inscriptions, éventuellement pour une seule année."""
        lignes = self._executer(
            self._SELECT_INSCRIPTION
            + "WHERE (%s::text IS NULL OR i.annee = %s::text) ORDER BY i.annee, e.nom, i.id",
            (annee, annee),
        )
        return [self._ligne_vers_inscription(ligne) for ligne in lignes]

    def modifier_statut(self, inscription_id: int, statut: StatutInscription) -> None:
        """Change le statut d'une inscription."""
        self._executer(
            "UPDATE inscription SET statut = %s WHERE id = %s", (statut.value, inscription_id)
        )
        if self._ligne_modifiees == 0:
            raise ElementIntrouvableError(f"Aucune inscription avec l'id {inscription_id}.")

    def _inserer_inscription(self, inscription: Inscription) -> Inscription:
        """Insère une inscription."""
        lignes = self._executer(
            "INSERT INTO inscription (matricule, annee, statut, filiere_id) "
            "VALUES (%s, %s, %s, %s) RETURNING id",
            (
                inscription.matricule,
                inscription.annee_universitaire,
                inscription.statut.value,
                inscription.filiere_id,
            ),
        )
        return Inscription(
            etudiant=inscription.etudiant,
            filiere_id=inscription.filiere_id,
            annee_universitaire=inscription.annee_universitaire,
            statut=inscription.statut,
            id=lignes[0][0],
        )

    # --- Filières -------------------------------------------------------
    def enregistrer_filiere(self, filiere: Filiere) -> Filiere:
        """Enregistre une filière et la renvoie avec son identifiant."""
        lignes = self._executer(
            "INSERT INTO filiere (nom, frais) VALUES (%s, %s) RETURNING id",
            (filiere.nom, filiere.frais),
        )
        return Filiere(nom=filiere.nom, frais=filiere.frais, id=lignes[0][0])

    def retrouver_filiere(self, filiere_id: int) -> Filiere:
        """Retrouve une filière par son identifiant."""
        lignes = self._executer("SELECT id, nom, frais FROM filiere WHERE id = %s", (filiere_id,))
        if not lignes:
            raise ElementIntrouvableError(f"Aucune filière avec l'id {filiere_id}.")
        return Filiere(id=lignes[0][0], nom=lignes[0][1], frais=lignes[0][2])

    def lister_filieres(self) -> list[Filiere]:
        """Liste toutes les filières, triées par nom."""
        lignes = self._executer("SELECT id, nom, frais FROM filiere ORDER BY nom")
        return [Filiere(id=ligne[0], nom=ligne[1], frais=ligne[2]) for ligne in lignes]

    def modifier_filiere(self, filiere: Filiere) -> None:
        """Modifie une filière existante."""
        if filiere.id is None:
            raise ElementIntrouvableError("La filière n'a pas encore été enregistrée.")
        self._executer(
            "UPDATE filiere SET nom = %s, frais = %s WHERE id = %s",
            (filiere.nom, filiere.frais, filiere.id),
        )
        if self._ligne_modifiees == 0:
            raise ElementIntrouvableError(f"Aucune filière avec l'id {filiere.id}.")

    # --- Versements -----------------------------------------------------
    def retrouver_versement(self, versement_id: int) -> Versement:
        """Retrouve un versement par son identifiant."""
        lignes = self._executer(
            "SELECT id, inscription_id, montant, date_versement FROM versement WHERE id = %s",
            (versement_id,),
        )
        if not lignes:
            raise ElementIntrouvableError(f"Aucun versement avec l'id {versement_id}.")
        return self._ligne_vers_versement(lignes[0])

    def lister_versements(self, inscription_id: int) -> list[Versement]:
        """Liste les versements d'une inscription, du plus ancien au plus récent."""
        lignes = self._executer(
            "SELECT id, inscription_id, montant, date_versement FROM versement "
            "WHERE inscription_id = %s ORDER BY date_versement, id",
            (inscription_id,),
        )
        return [self._ligne_vers_versement(ligne) for ligne in lignes]

    def frais_dus(self, inscription_id: int) -> int:
        """Renvoie les frais de la filière liée à l'inscription."""
        lignes = self._executer(
            "SELECT filiere.frais FROM inscription "
            "JOIN filiere ON filiere.id = inscription.filiere_id "
            "WHERE inscription.id = %s",
            (inscription_id,),
        )
        if not lignes:
            raise ElementIntrouvableError(f"Aucune inscription avec l'id {inscription_id}.")
        return int(lignes[0][0])

    def total_verse(self, inscription_id: int, sauf_versement_id: int | None = None) -> int:
        """Renvoie le total versé pour une inscription."""
        lignes = self._executer(
            "SELECT COALESCE(SUM(montant), 0) FROM versement "
            "WHERE inscription_id = %s AND (%s::int IS NULL OR id <> %s::int)",
            (inscription_id, sauf_versement_id, sauf_versement_id),
        )
        return int(lignes[0][0])

    def _inserer_versement(self, versement: Versement) -> Versement:
        """Insère un versement."""
        lignes = self._executer(
            "INSERT INTO versement (inscription_id, montant, date_versement) "
            "VALUES (%s, %s, %s) RETURNING id",
            (versement.inscription_id, versement.montant, versement.date_versement),
        )
        return Versement(
            inscription_id=versement.inscription_id,
            montant=versement.montant,
            date_versement=versement.date_versement,
            id=lignes[0][0],
        )

    def _mettre_a_jour_versement(self, versement: Versement) -> None:
        """Met à jour un versement."""
        if versement.id is None:
            raise ElementIntrouvableError("Le versement n'a pas encore été enregistré.")
        self._executer(
            "UPDATE versement SET inscription_id = %s, montant = %s, date_versement = %s "
            "WHERE id = %s",
            (versement.inscription_id, versement.montant, versement.date_versement, versement.id),
        )
        if self._ligne_modifiees == 0:
            raise ElementIntrouvableError(f"Aucun versement avec l'id {versement.id}.")

    @staticmethod
    def _ligne_vers_versement(ligne: tuple[Any, ...]) -> Versement:
        """Transforme une ligne de la base en objet Versement."""
        valeur: date = ligne[3]
        return Versement(
            id=ligne[0], inscription_id=ligne[1], montant=ligne[2], date_versement=valeur
        )


def creer_stockage() -> Stockage:
    """Crée le stockage choisi par la variable d'environnement STOCKAGE."""
    choix = os.environ.get("STOCKAGE", "sqlite").lower()
    if choix == "sqlite":
        return StockageSqlite(os.environ.get("SQLITE_CHEMIN", "scolarite.db"))
    if choix == "postgresql":
        url = os.environ.get("DATABASE_URL")
        if not url:
            raise StockageError("DATABASE_URL doit être défini pour utiliser PostgreSQL.")
        return StockagePostgres(url)
    raise StockageError(f"Stockage inconnu : {choix!r} (attendu : sqlite ou postgresql).")
