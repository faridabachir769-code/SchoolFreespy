"""Statistiques avec pandas et graphiques Matplotlib.

Les données viennent de bilan.py (donc du registre) : ce module ne touche ni au
stockage ni à SQL. Les graphiques sont dessinés avec l'interface « objet » de
Matplotlib (Figure) et enregistrés dans des fichiers PNG : aucune fenêtre ne s'ouvre.
"""

from collections.abc import Sequence
from pathlib import Path

import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from scolarite.bilan import LigneBilan, LigneVersement, lire_bilan, lire_versements
from scolarite.erreurs import DonneeInvalideError, FichierError
from scolarite.registre import RegistreInscriptions

COLONNES_TABLEAU = ["filiere", "inscriptions", "du", "percu", "restant", "taux_recouvrement"]
COLONNES_CUMUL = ["mois", "total_mois", "cumul"]


def tableau_par_filiere(lignes: Sequence[LigneBilan]) -> pd.DataFrame:
    """Calcule, par filière : nombre d'inscriptions, montant dû, perçu, restant et taux.

    Le taux de recouvrement est le perçu divisé par le dû, en pourcentage.
    """
    if not lignes:
        return pd.DataFrame(columns=COLONNES_TABLEAU)
    donnees = pd.DataFrame(
        {
            "filiere": [ligne.filiere for ligne in lignes],
            "n": 1,
            "du": [ligne.frais_dus for ligne in lignes],
            "percu": [ligne.total_verse for ligne in lignes],
        }
    )
    tableau = donnees.groupby("filiere", as_index=False).agg(
        inscriptions=("n", "sum"), du=("du", "sum"), percu=("percu", "sum")
    )
    tableau["restant"] = tableau["du"] - tableau["percu"]
    # Les frais d'une filière sont strictement positifs : le dû n'est jamais nul.
    tableau["taux_recouvrement"] = (tableau["percu"] / tableau["du"] * 100).round(1)
    return tableau[COLONNES_TABLEAU]


def taux_global(tableau: pd.DataFrame) -> float:
    """Renvoie le taux de recouvrement de l'ensemble des filières, en pourcentage."""
    if tableau.empty:
        return 0.0
    du = int(tableau["du"].sum())
    percu = int(tableau["percu"].sum())
    return round(percu / du * 100, 1)


def versements_cumules_par_mois(versements: Sequence[LigneVersement]) -> pd.DataFrame:
    """Calcule le total versé chaque mois et le cumul depuis le premier versement.

    Les mois sans versement apparaissent avec un total de 0, pour que la courbe
    du cumul reste continue.
    """
    if not versements:
        return pd.DataFrame(columns=COLONNES_CUMUL)
    donnees = pd.DataFrame(
        {
            "mois": pd.to_datetime([v.date_versement for v in versements]).to_period("M"),
            "montant": [v.montant for v in versements],
        }
    )
    par_mois = donnees.groupby("mois")["montant"].sum()
    tous_les_mois = pd.period_range(par_mois.index.min(), par_mois.index.max(), freq="M")
    par_mois = par_mois.reindex(tous_les_mois, fill_value=0)
    resultat = pd.DataFrame(
        {
            "mois": [str(mois) for mois in par_mois.index],
            "total_mois": par_mois.to_numpy(),
            "cumul": par_mois.cumsum().to_numpy(),
        }
    )
    return resultat


def calculer_statistiques(registre: RegistreInscriptions, annee: str | None = None) -> pd.DataFrame:
    """Calcule le tableau des statistiques par filière (toutes années, ou une seule)."""
    return tableau_par_filiere(lire_bilan(registre, annee))


def pour_affichage(tableau: pd.DataFrame) -> pd.DataFrame:
    """Renomme les colonnes du tableau avec des titres lisibles pour l'écran."""
    return tableau.rename(
        columns={
            "filiere": "Filière",
            "inscriptions": "Inscrits",
            "du": "Dû (FCFA)",
            "percu": "Perçu (FCFA)",
            "restant": "Restant (FCFA)",
            "taux_recouvrement": "Taux (%)",
        }
    )


def _formater_montant(valeur: float, _position: int) -> str:
    """Affiche un montant avec des espaces entre les milliers (pour les axes)."""
    return f"{valeur:,.0f}".replace(",", " ")


def _enregistrer(figure: Figure, chemin: Path) -> None:
    """Enregistre la figure dans un fichier image, en créant le dossier si besoin."""
    try:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        figure.savefig(chemin, dpi=150)
    except OSError as erreur:
        raise FichierError(f"Écriture impossible de {chemin} : {erreur}") from erreur


def graphique_versements_cumules(cumuls: pd.DataFrame, chemin: Path) -> None:
    """Trace la courbe des versements cumulés par mois et l'enregistre."""
    if cumuls.empty:
        raise DonneeInvalideError("Aucun versement à représenter.")
    figure = Figure(figsize=(8, 4.5))
    axes = figure.subplots()
    axes.plot(cumuls["mois"], cumuls["cumul"], marker="o", color="#1F3A5F")
    axes.set_title("Versements cumulés par mois")
    axes.set_xlabel("Mois")
    axes.set_ylabel("Montant cumulé (FCFA)")
    axes.yaxis.set_major_formatter(FuncFormatter(_formater_montant))
    axes.grid(True, alpha=0.3)
    axes.tick_params(axis="x", labelrotation=30)
    figure.tight_layout()
    _enregistrer(figure, chemin)


def graphique_recouvrement(tableau: pd.DataFrame, chemin: Path) -> None:
    """Trace le taux de recouvrement par filière (diagramme en barres) et l'enregistre."""
    if tableau.empty:
        raise DonneeInvalideError("Aucune inscription à représenter.")
    figure = Figure(figsize=(8, 4.5))
    axes = figure.subplots()
    barres = axes.bar(tableau["filiere"], tableau["taux_recouvrement"], color="#2A7F8E")
    axes.bar_label(barres, fmt="%.1f %%")
    axes.set_title("Taux de recouvrement par filière")
    axes.set_ylabel("Perçu / dû (%)")
    axes.set_ylim(0, 100)
    axes.grid(True, axis="y", alpha=0.3)
    axes.tick_params(axis="x", labelrotation=15)
    figure.tight_layout()
    _enregistrer(figure, chemin)


def produire_graphiques(
    registre: RegistreInscriptions, dossier: Path, annee: str | None = None
) -> list[Path]:
    """Produit les deux graphiques dans `dossier` et renvoie les fichiers créés."""
    cumuls = versements_cumules_par_mois(lire_versements(registre, annee))
    fichier_cumul = dossier / "versements_cumules.png"
    fichier_taux = dossier / "taux_recouvrement.png"
    graphique_versements_cumules(cumuls, fichier_cumul)
    graphique_recouvrement(calculer_statistiques(registre, annee), fichier_taux)
    return [fichier_cumul, fichier_taux]
