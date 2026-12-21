# SchoolFreespy


Application en ligne de commande de gestion des inscriptions et des frais de scolarité d'une université:
inscriptions annuelles, versements, règles de gestion, statistiques et graphiques, tache automatique des retards de paiement.

 ## Inscriptions et frais de scolarité

Projet intégrateur de programmation Python - (UIN,  B3), 
Groupe :Farida, Aminata, Hanifa


## Installation et lancement

```
git clone <adresse-du-depot>
cd <dossier>
uv sync
uv run pytest
uv run scolarite
```

Choix du stockage (variables d'environnement) :

| Variable | Rôle |
|---|---|
| `STOCKAGE` | `sqlite` (défaut) ou `postgresql` |
| `SQLITE_CHEMIN` | fichier SQLite (défaut : `scolarite.db`) |
| `DATABASE_URL` | adresse PostgreSQL (avec `uv sync --extra postgres`) |

## Règles de gestion

- **R1** Un étudiant n'a qu'une inscription par année universitaire.
- **R2** Le total des versements ne dépasse jamais les frais dus.
- **R3** Une inscription est « validée » dès le premier versement et « soldée » quand tout est payé.
- **R4** Un versement a un montant strictement positif et une date qui n'est pas dans le futur.
- **R5** (proposée) On ne peut inscrire qu'un étudiant et une filière qui existent.

## Rôle de chaque module (`src/scolarite/`)

| Module | Rôle | Auteure |
|---|---|---|
| `modeles.py` | Étudiant, Inscription, statut, Filière, Versement | Hanifa, Aminata |
| `erreurs.py` | Hiérarchie d'exceptions (base : `ScolariteError`) | Hanifa, Aminata |
| `registre.py` | Inscriptions et statut (R3) au-dessus du stockage | Hanifa |
| `stockage.py` | Classe abstraite + règles R1, R2, R5 | Aminata, Hanifa |
| `stockage_sqlite.py` | Implémentation SQLite | Aminata |
| `stockage_postgres.py` | Implémentation PostgreSQL + choix par variable d'environnement | Aminata |
| `menu.py` | Menu en ligne de commande | toutes |

## À compléter par l'équipe

Import/export CSV, statistiques et graphiques, tâche automatique (Farida), puis :
fonctions du menu, répartition du travail, limites et extensions.
