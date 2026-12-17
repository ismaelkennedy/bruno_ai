"""Vérifie les contrôles des devis PDF, de la compta et du lien avec le référentiel."""
import pandas as pd
import pytest

import compta
import devis_pdf
import tarifs

DEVIS = {"fichier": "test.pdf", "numero": "D2026-001", "client": "Client", "ville": "Angers",
         "total_ht": 250.0, "tva": 10.0, "montant_tva": 25.0, "total_ttc": 275.0, "pose_ht": 50.0}
PRODUITS = [{"total_ht": 200.0}]


def test_devis_pdf_correct():
    devis_pdf.verifier(DEVIS, PRODUITS)


@pytest.mark.parametrize("champ, valeur", [
    ("total_ht", 260.0), ("montant_tva", 30.0), ("total_ttc", 280.0), ("client", None),
])
def test_devis_pdf_faux_refuse(champ, valeur):
    with pytest.raises(ValueError):
        devis_pdf.verifier({**DEVIS, champ: valeur}, PRODUITS)


@pytest.mark.parametrize("journal, type_piece, libelle, debit, credit, attendu", [
    ("vente", "facture", "Fact Client", None, 100.0, None),
    ("achat", "avoir", "KPRO avoir", 100.0, None, "avoir enregistré comme un achat"),
    ("banque", None, "VIR CLIENT", 100.0, None, None),
    ("banque", None, "VIR CLIENT", None, 100.0, "sens débit/crédit à vérifier"),
    ("banque", None, "VIR CLIENT", None, None, "aucun montant"),
    ("banque", None, "VIR CLIENT", 100.0, 100.0, "débit et crédit en même temps"),
])
def test_anomalie_compta(journal, type_piece, libelle, debit, credit, attendu):
    ecriture = {"journal": journal, "type_piece": type_piece, "libelle": libelle,
                "debit": debit, "credit": credit}
    assert compta.trouver_anomalie(ecriture) == attendu


REFERENCES = [ref for ref, _ in tarifs.LIENS.values() if ref]


def test_lien_avec_le_referentiel():
    refs, liens = tarifs.relier(["FEN-PVC-2V", "VB-BOIS"], REFERENCES)
    assert refs == ["PVC-FEN-CONF-04", None]
    assert liens == ["même type", "sans équivalent"]


def test_produit_ou_reference_inconnus_refuses():
    with pytest.raises(ValueError, match="LIENS"):
        tarifs.relier(["PRODUIT-NOUVEAU"], REFERENCES)
    with pytest.raises(ValueError, match="absentes"):
        tarifs.relier(["FEN-PVC-2V"], REFERENCES[1:])


@pytest.mark.skipif(not tarifs.SORTIE.exists(), reason="les CSV propres ne sont pas là")
def test_lignes_de_facture_reliees():
    """Sur 19 lignes : 11 reliées, 4 à confirmer, 4 sans équivalent."""
    lignes = pd.read_csv(tarifs.SORTIE.parent / "factures_lignes.csv")
    liens = lignes.merge(pd.read_csv(tarifs.SORTIE), on="produit", validate="many_to_one")
    assert liens["lien_referentiel"].value_counts().to_dict() == {
        "même type": 11, "à confirmer": 4, "sans équivalent": 4}
