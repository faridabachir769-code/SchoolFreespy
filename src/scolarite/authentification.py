"""Comptes utilisateurs : hachage et vérification des mots de passe.

Le mot de passe n'est jamais enregistré : seuls un sel aléatoire et l'empreinte le sont.
"""

import hashlib
import hmac
import secrets

from scolarite.erreurs import DonneeInvalideError
from scolarite.stockage import Stockage

LONGUEUR_MINIMALE = 6
_ITERATIONS = 600_000


def _empreinte(mot_de_passe: str, sel: str) -> str:
    """Calcule l'empreinte PBKDF2 d'un mot de passe."""
    return hashlib.pbkdf2_hmac(
        "sha256", mot_de_passe.encode(), bytes.fromhex(sel), _ITERATIONS
    ).hex()


def creer_compte(stockage: Stockage, identifiant: str, mot_de_passe: str) -> None:
    """Crée un compte après avoir vérifié l'identifiant et le mot de passe."""
    identifiant = identifiant.strip()
    if not identifiant:
        raise DonneeInvalideError("L'identifiant ne peut pas être vide.")
    if len(mot_de_passe) < LONGUEUR_MINIMALE:
        raise DonneeInvalideError(
            f"Le mot de passe doit contenir au moins {LONGUEUR_MINIMALE} caractères."
        )
    sel = secrets.token_hex(16)
    stockage.enregistrer_utilisateur(identifiant, sel, _empreinte(mot_de_passe, sel))


def verifier(stockage: Stockage, identifiant: str, mot_de_passe: str) -> bool:
    """Indique si l'identifiant et le mot de passe correspondent à un compte."""
    compte = stockage.retrouver_utilisateur(identifiant.strip())
    if compte is None:
        return False
    sel, attendue = compte
    return hmac.compare_digest(_empreinte(mot_de_passe, sel), attendue)
