"""Fabrique le jeu de données d'essai (données fictives) dans le dossier donnees/.

Usage : uv run python scripts/generer_donnees.py

Le résultat est toujours le même (graine fixe). Toutes les personnes sont inventées.
Les dates sont fixes et dans le passé, donc valides avec la règle R4.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent.parent / "donnees"

FILIERES = [
    ("Informatique", 350_000),
    ("Télécommunications", 380_000),
    ("Réseaux et Sécurité", 400_000),
    ("Gestion des Systèmes", 300_000),
]
NOMS = [
    "Amadou",
    "Boubacar",
    "Chaibou",
    "Dan Dano",
    "Garba",
    "Hamidou",
    "Idrissa",
    "Kane",
    "Maiga",
    "Moussa",
    "Oumarou",
    "Sani",
    "Souley",
    "Tahirou",
    "Yacouba",
    "Zakari",
]
PRENOMS = [
    "Aïcha",
    "Bintou",
    "Djamila",
    "Fatouma",
    "Habiba",
    "Ibrahim",
    "Kadidja",
    "Laouali",
    "Mariama",
    "Nafissa",
    "Rahila",
    "Salamatou",
    "Sadio",
    "Yasmine",
    "Zeinabou",
    "Abdoul",
    "Issoufou",
    "Mahamane",
    "Nasser",
    "Soumana",
]
NB_ETUDIANTS = 36
ANNEE = "2026-2027"
ANNEE_PRECEDENTE = "2025-2026"


def _arrondir(montant: float) -> int:
    """Arrondit un montant au multiple de 5 000 FCFA le plus proche."""
    return int(round(montant / 5_000) * 5_000)


def _dates(rng: random.Random, debut: date, fin: date, nombre: int) -> list[date]:
    """Tire `nombre` dates croissantes entre deux dates."""
    ecart = (fin - debut).days
    jours = sorted(rng.sample(range(ecart + 1), nombre))
    return [debut + timedelta(days=j) for j in jours]


def _tranches(frais: int, profil: str, rng: random.Random) -> list[int]:
    """Découpe les paiements d'une inscription selon son profil."""
    premiere = _arrondir(frais * 0.4)
    deuxieme = _arrondir(frais * 0.3)
    if profil == "soldee":
        return [premiere, deuxieme, frais - premiere - deuxieme]
    if profil == "partielle":
        return [premiere] if rng.random() < 0.5 else [premiere, deuxieme]
    if profil == "debut":
        return [_arrondir(frais * 0.1)]
    return []


def main() -> None:
    """Écrit les quatre fichiers CSV du jeu de données et un exemple avec des erreurs."""
    rng = random.Random(2026)
    DOSSIER.mkdir(exist_ok=True)

    etudiants = []
    for numero in range(1, NB_ETUDIANTS + 1):
        etudiants.append((f"UIN26{numero:03d}", rng.choice(NOMS), rng.choice(PRENOMS)))

    inscriptions: list[tuple[str, str, str]] = []
    versements: list[tuple[str, str, int, date]] = []
    frais_par_filiere = dict(FILIERES)
    for matricule, _nom, _prenom in etudiants:
        filiere = rng.choice(FILIERES)[0]
        inscriptions.append((matricule, filiere, ANNEE))
        profil = rng.choices(["soldee", "partielle", "debut", "aucun"], weights=[30, 40, 15, 15])[0]
        tranches = _tranches(frais_par_filiere[filiere], profil, rng)
        if tranches:
            dates = _dates(rng, date(2026, 9, 15), date(2026, 12, 18), len(tranches))
            versements += [(matricule, ANNEE, m, d) for m, d in zip(tranches, dates, strict=True)]

    for matricule, _nom, _prenom in etudiants[:8]:
        filiere = rng.choice(FILIERES)[0]
        inscriptions.append((matricule, filiere, ANNEE_PRECEDENTE))
        tranches = _tranches(frais_par_filiere[filiere], "soldee", rng)
        dates = _dates(rng, date(2025, 10, 1), date(2026, 3, 31), len(tranches))
        versements += [
            (matricule, ANNEE_PRECEDENTE, m, d) for m, d in zip(tranches, dates, strict=True)
        ]

    _ecrire("filieres.csv", ["nom", "frais"], FILIERES)
    _ecrire("etudiants.csv", ["matricule", "nom", "prenom"], etudiants)
    _ecrire("inscriptions.csv", ["matricule", "filiere", "annee"], inscriptions)
    _ecrire("versements.csv", ["matricule", "annee", "montant", "date"], versements)
    _ecrire_demo_erreurs()
    print(
        f"{len(etudiants)} étudiants, {len(inscriptions)} inscriptions, "
        f"{len(versements)} versements écrits dans {DOSSIER}"
    )


def _ecrire(
    nom: str, colonnes: list[str], lignes: list[tuple[object, ...]], dossier: Path = DOSSIER
) -> None:
    """Écrit un fichier CSV (UTF-8, avec en-tête)."""
    dossier.mkdir(parents=True, exist_ok=True)
    with (dossier / nom).open("w", newline="", encoding="utf-8") as fichier:
        ecrivain = csv.writer(fichier, lineterminator="\n")
        ecrivain.writerow(colonnes)
        ecrivain.writerows(lignes)


def _ecrire_demo_erreurs() -> None:
    """Écrit un petit jeu avec des lignes fautives, pour montrer les lignes écartées."""
    dossier = DOSSIER / "demo_erreurs"
    _ecrire(
        "filieres.csv",
        ["nom", "frais"],
        [
            ("Informatique", 350000),
            ("Gestion", -1000),
            ("", 200000),
            ("Informatique", 350000),
        ],
        dossier,
    )
    _ecrire(
        "etudiants.csv",
        ["matricule", "nom", "prenom"],
        [
            ("DEMO001", "Garba", "Aïcha"),
            ("DEMO002", "", "Sadio"),
            ("DEMO001", "Kane", "Nasser"),
            ("DEMO003", "Sani", "Yasmine"),
        ],
        dossier,
    )
    _ecrire(
        "inscriptions.csv",
        ["matricule", "filiere", "annee"],
        [
            ("DEMO001", "Informatique", "2026-2027"),
            ("DEMO999", "Informatique", "2026-2027"),
            ("DEMO003", "Biologie", "2026-2027"),
            ("DEMO003", "Informatique", "2026-27"),
            ("DEMO001", "Informatique", "2026-2027"),
        ],
        dossier,
    )
    _ecrire(
        "versements.csv",
        ["matricule", "annee", "montant", "date"],
        [
            ("DEMO001", "2026-2027", 100000, date(2026, 10, 10)),
            ("DEMO001", "2026-2027", -5000, date(2026, 10, 12)),
            ("DEMO001", "2026-2027", 50000, date(2099, 1, 1)),
            ("DEMO001", "2026-2027", 900000, date(2026, 11, 2)),
            ("DEMO001", "2026-2027", "abc", date(2026, 11, 3)),
        ],
        dossier,
    )


if __name__ == "__main__":
    main()
