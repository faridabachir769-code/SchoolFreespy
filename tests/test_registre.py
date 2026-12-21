"""Tests du registre : règles R1, R3 et R5, avec une vraie base temporaire."""

from datetime import date

import pytest

from scolarite.erreurs import (
    DonneeInvalideError,
    ElementIntrouvableError,
    InscriptionDoubleError,
    VersementTropEleveError,
)
from scolarite.modeles import Etudiant, Filiere, StatutInscription
from scolarite.registre import RegistreInscriptions, calculer_statut
from scolarite.stockage_sqlite import StockageSqlite

ANNEE = "2026-2027"


@pytest.fixture
def filiere_id(base: StockageSqlite) -> int:
    """Une filière à 100 000 FCFA et un étudiant E001."""
    base.enregistrer_etudiant(Etudiant("E001", "Moussa", "Ali"))
    filiere = base.enregistrer_filiere(Filiere("Informatique", 100_000))
    assert filiere.id is not None
    return filiere.id


def test_r3_statuts_selon_paiements() -> None:
    assert calculer_statut(100_000, 0) is StatutInscription.EN_ATTENTE
    assert calculer_statut(100_000, 1) is StatutInscription.VALIDEE
    assert calculer_statut(100_000, 99_999) is StatutInscription.VALIDEE
    assert calculer_statut(100_000, 100_000) is StatutInscription.SOLDEE


def test_inscrire_cree_une_inscription_en_attente(
    registre: RegistreInscriptions, filiere_id: int
) -> None:
    inscription = registre.inscrire("E001", filiere_id, ANNEE)
    assert inscription.id is not None
    assert inscription.statut is StatutInscription.EN_ATTENTE


def test_r1_refuse_double_inscription(registre: RegistreInscriptions, filiere_id: int) -> None:
    registre.inscrire("E001", filiere_id, ANNEE)
    with pytest.raises(InscriptionDoubleError):
        registre.inscrire("E001", filiere_id, ANNEE)
    assert len(registre.lister()) == 1


def test_r1_autre_annee_autorisee(registre: RegistreInscriptions, filiere_id: int) -> None:
    registre.inscrire("E001", filiere_id, ANNEE)
    registre.inscrire("E001", filiere_id, "2027-2028")
    assert len(registre.lister()) == 2
    assert len(registre.lister(ANNEE)) == 1


def test_r5_etudiant_inexistant_refuse(registre: RegistreInscriptions, filiere_id: int) -> None:
    with pytest.raises(ElementIntrouvableError):
        registre.inscrire("E999", filiere_id, ANNEE)


def test_r5_filiere_inexistante_refusee(registre: RegistreInscriptions, filiere_id: int) -> None:
    with pytest.raises(ElementIntrouvableError):
        registre.inscrire("E001", 999, ANNEE)


def test_rechercher(registre: RegistreInscriptions, filiere_id: int) -> None:
    inscription = registre.inscrire("E001", filiere_id, ANNEE)
    trouvee = registre.rechercher(" E001 ", ANNEE)
    assert trouvee is not None and trouvee.id == inscription.id
    assert registre.rechercher("E001", "2030-2031") is None


def test_versements_font_evoluer_le_statut(
    registre: RegistreInscriptions, filiere_id: int
) -> None:
    inscription = registre.inscrire("E001", filiere_id, ANNEE)
    assert inscription.id is not None
    registre.enregistrer_versement(inscription.id, 30_000, date.today())
    assert registre.stockage.retrouver_inscription(inscription.id).statut is (
        StatutInscription.VALIDEE
    )
    registre.enregistrer_versement(inscription.id, 70_000, date.today())
    assert registre.stockage.retrouver_inscription(inscription.id).statut is (
        StatutInscription.SOLDEE
    )


def test_versement_trop_eleve_ne_change_pas_le_statut(
    registre: RegistreInscriptions, filiere_id: int
) -> None:
    inscription = registre.inscrire("E001", filiere_id, ANNEE)
    assert inscription.id is not None
    registre.enregistrer_versement(inscription.id, 60_000, date.today())
    with pytest.raises(VersementTropEleveError):
        registre.enregistrer_versement(inscription.id, 50_000, date.today())
    assert registre.stockage.retrouver_inscription(inscription.id).statut is (
        StatutInscription.VALIDEE
    )


def test_r4_versement_negatif_refuse(registre: RegistreInscriptions, filiere_id: int) -> None:
    inscription = registre.inscrire("E001", filiere_id, ANNEE)
    assert inscription.id is not None
    with pytest.raises(DonneeInvalideError):
        registre.enregistrer_versement(inscription.id, -10, date.today())


def test_modifier_versement_met_a_jour_le_statut(
    registre: RegistreInscriptions, filiere_id: int
) -> None:
    from scolarite.modeles import Versement

    inscription = registre.inscrire("E001", filiere_id, ANNEE)
    assert inscription.id is not None
    versement = registre.enregistrer_versement(inscription.id, 40_000, date.today())
    registre.modifier_versement(
        Versement(inscription.id, 100_000, date.today(), id=versement.id)
    )
    assert registre.stockage.retrouver_inscription(inscription.id).statut is (
        StatutInscription.SOLDEE
    )
