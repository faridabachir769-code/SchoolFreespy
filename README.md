# SchoolFreespy

**Projet intégrateur de Programmation Python** - Université Islamique du Niger (UIN), Bachelor 3, 2026-2027

**Sujet 1 : Inscriptions et frais de scolarité**

**Groupe** : Farida, Aminata, Hanifa

## Description du service

Application en ligne de commande (menu) pour le service de la scolarité d'une université.
Elle enregistre l'inscription annuelle des étudiants dans une filière et suit le paiement des frais, réglés en plusieurs versements.
Elle conserve ses données dans une base (SQLite par défaut, PostgreSQL au choix) et refuse les opérations incohérentes grâce à des règles de gestion.
Elle produit des statistiques par filière (dû, perçu, restant, taux de recouvrement) et des graphiques enregistrés dans des fichiers.
Une tâche automatique, distincte du menu, exporte en CSV la liste des étudiants en retard de paiement.

Toutes les données du dépôt sont fictives.

## Installation et lancement

```bash
git clone <adresse-du-depot>
cd <dossier>
uv sync
uv run pytest
uv run scolarite
```

La commande `uv run scolarite` lance le menu. Au premier lancement, elle demande de créer un compte ; ensuite, de se connecter. La tâche automatique se lance avec une commande distincte (voir plus bas).

### Choix du stockage (variables d'environnement)

| Variable | Rôle |
|---|---|
| `STOCKAGE` | `sqlite` (défaut) ou `postgresql` |
| `SQLITE_CHEMIN` | fichier SQLite (défaut : `scolarite.db`, dans le dossier courant) |
| `DATABASE_URL` | adresse PostgreSQL (avec `uv sync --extra postgres`) |

Le menu et la tâche automatique doivent partager la même base : lance-les depuis le même dossier, ou définis `SQLITE_CHEMIN`.

### Données d'essai

Le dossier `donnees/` contient un jeu de données fictif (4 filières, 36 étudiants, 44 inscriptions, 83 versements) :

| Fichier | Colonnes |
|---|---|
| `filieres.csv` | `nom,frais` |
| `etudiants.csv` | `matricule,nom,prenom` |
| `inscriptions.csv` | `matricule,filiere,annee` |
| `versements.csv` | `matricule,annee,montant,date` (date au format AAAA-MM-JJ) |

Pour l'importer dans une base neuve : lancer `uv run scolarite`, choisir l'entrée **12** et indiquer le dossier `donnees`.
Le sous-dossier `donnees/demo_erreurs/` contient des lignes volontairement fautives, pour montrer qu'elles sont écartées et signalées avec leur numéro.
Le script `scripts/generer_donnees.py` régénère le jeu de données (`uv run python scripts/generer_donnees.py`).

### Tâche automatique : retards de paiement

```bash
uv run scolarite-retards --date-limite 2027-01-31 --annee 2026-2027
```

| Option | Rôle |
|---|---|
| `--date-limite` | obligatoire, au format AAAA-MM-JJ |
| `--annee` | année universitaire à contrôler (défaut : toutes) |
| `--sortie` | fichier CSV produit (défaut : `sorties/retards.csv`) |
| `--journal` | fichier du journal (défaut : `sorties/retards.log`) |

Définition du retard : une inscription est en retard si elle n'est pas soldée et si la date limite donnée à la commande est dépassée. Avant (ou le jour même de) la date limite, personne n'est en retard. La date limite n'est pas stockée en base : elle est passée en option.

Code de retour : `0` tâche réussie (même sans aucun retard), `1` erreur (stockage, fichier, année invalide...), `2` options incorrectes.

Pour une exécution hebdomadaire, la commande peut être planifiée avec le planificateur du système (par exemple `cron` sous Linux).

## Fonctions de l'application (menu)

| N° | Fonction |
|---|---|
| 1 | Ajouter un étudiant |
| 2 | Lister les étudiants |
| 3 | Modifier un étudiant |
| 4 | Ajouter une filière |
| 5 | Lister les filières |
| 6 | Modifier une filière |
| 7 | Inscrire un étudiant |
| 8 | Rechercher une inscription |
| 9 | Lister les inscriptions |
| 10 | Enregistrer un versement |
| 11 | Voir les versements d'une inscription |
| 12 | Importer les données initiales (CSV) |
| 13 | Exporter le bilan (JSON ou CSV) |
| 14 | Afficher les statistiques par filière |
| 15 | Générer les graphiques |
| 16 | Supprimer un étudiant (avec confirmation) |
| 17 | Corbeille : voir et restaurer |
| 18 | Rechercher un étudiant |
| 0 | Quitter |

Le menu se réaffiche après chaque opération. Une saisie incorrecte ne provoque jamais l'arrêt du programme ni l'affichage d'une trace d'appels.

Les graphiques (`versements_cumules.png` et `taux_recouvrement.png`) et les exports sont écrits dans le dossier `sorties/`, ignoré par Git.

## Règles de gestion

- **R1** Un étudiant n'a qu'une inscription par année universitaire.
- **R2** Le total des versements ne dépasse jamais les frais dus.
- **R3** Une inscription est « validée » dès le premier versement et « soldée » quand tout est payé.
- **R4** Un versement a un montant strictement positif et une date qui n'est pas dans le futur.
- **R5** On ne peut inscrire qu'un étudiant et une filière qui existent.

## Rôle de chaque module (`src/scolarite/`)

| Module | Rôle | Auteure |
|---|---|---|
| `modeles.py` | Étudiant, Inscription, statut, Filière, Versement | Hanifa, Aminata |
| `erreurs.py` | Hiérarchie d'exceptions (base : `ScolariteError`) | Hanifa, Aminata, Farida |
| `registre.py` | Inscriptions et statut (R3) au-dessus du stockage | Hanifa |
| `stockage.py` | Classe abstraite + règles R1, R2, R5 | Aminata, Hanifa |
| `stockage_sqlite.py` | Implémentation SQLite | Aminata |
| `stockage_postgres.py` | Implémentation PostgreSQL + choix par variable d'environnement | Aminata |
| `bilan.py` | Lecture du registre : situation de paiement et versements, pour les états et les statistiques | Farida |
| `fichiers.py` | Importation des CSV (lignes fautives signalées) et exportation du bilan en JSON ou CSV | Farida |
| `statistiques.py` | Statistiques pandas et graphiques Matplotlib | Farida |
| `retards.py` | Tâche automatique des retards (`argparse`, `logging`, code de retour) | Farida |
| `menu_donnees.py` | Entrées 12 à 15 du menu | Farida |
| `menu.py` | Menu en ligne de commande | toutes |

## Tests

```bash
uv run pytest
uv run ruff check
uv run ruff format --check
uv run mypy src
```

- Nombre de tests : 120 (109 exécutés, 11 ignorés : les tests PostgreSQL sont sautés quand `DATABASE_URL` n'est pas défini).
- Couverture : 83 % au total ; 95 % sur `modeles.py` et 100 % sur `registre.py` (`uv run pytest --cov=scolarite --cov-report=term-missing`).

Les tests n'utilisent que des fichiers et des bases temporaires (ou en mémoire).

## Répartition du travail

| Membre | Responsabilités |
|---|---|
| **Hanifa** | Étudiant et Inscription, énumération du statut, règles d'inscription (R1, R3, R5), registre, menu, tests correspondants |
| **Aminata** | Filière et Versement, classe abstraite de stockage, SQLite et PostgreSQL, règles R2 et R4, tests correspondants |
| **Farida** | Importation et exportation, statistiques pandas, graphiques Matplotlib, tâche automatique, jeu de données fictif, entrées 12 à 15 du menu, tests correspondants |

Chaque membre relit les parties qu'elle n'a pas écrites.

## Limites connues et extensions

- L'importation des données initiales est réservée à une base vide, pour ne pas enregistrer deux fois les mêmes versements.
- La date limite de paiement n'est pas stockée en base : elle est donnée à la tâche automatique (`--date-limite`). Un échéancier par filière serait une extension possible.
- Les types de pandas ne sont pas fournis : `mypy` ignore ce module (réglage dans `pyproject.toml`).
- Extensions réalisées : *à compléter par l'équipe*.
