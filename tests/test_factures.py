"""Vérifie qu'une facture mal lue est refusée, et que l'OCR lit bien les 6 scans."""
import copy

import pandas as pd
import pytest

import factures

SAISIE = factures.RACINE / "data" / "saisie"


def mot(texte, x, y, score=0.99):
    return {"texte": texte, "score": score, "x": x, "y": y, "hauteur": 20}


# Une facture inventée, comme l'OCR la renvoie : 2 x 100 € + 1 x 50 €
FACTURE = [
    mot("FOURNISSEUR TEST", 100, 50), mot("FACTURE N° F-1", 600, 60),
    mot("Date : 05/03/2026", 600, 100),
    mot("Réf.", 100, 200), mot("Désignation", 300, 200), mot("Qté", 600, 200), mot("PU HT", 800, 200),
    mot("A-1", 100, 250), mot("Fenêtre", 300, 250), mot("2", 600, 250), mot("100,00", 800, 250),
    mot("B-2", 100, 300), mot("Volet", 300, 300), mot("1", 600, 300), mot("50,00", 800, 300),
    mot("Total HT : 250,00 €", 700, 400), mot("TVA 20 % : 50,00 €", 700, 440),
    mot("TTC : 300,00 €", 700, 480),
]


def lire(textes):
    facture, produits = factures.lire_facture("test.jpg", textes)
    factures.verifier(facture, produits)
    return facture, produits


def test_facture_correcte():
    facture, produits = lire(copy.deepcopy(FACTURE))
    assert (facture["numero"], facture["total_ttc"], len(produits)) == ("F-1", 300, 2)


@pytest.mark.parametrize("avant, apres, raison", [
    ("2", "3", "total HT"),
    ("Total HT : 250,00 €", "Total HT : 260,00 €", "total HT"),
    ("TVA 20 % : 50,00 €", "TVA 20 % : 60,00 €", "TVA"),
    ("TTC : 300,00 €", "TTC : 310,00 €", "total TTC"),
    ("2", "l2", "ligne de produit mal lue"),
    ("FACTURE N° F-1", "illisible", "numéro"),
])
def test_facture_fausse_refusee(avant, apres, raison):
    textes = copy.deepcopy(FACTURE)
    next(t for t in textes if t["texte"] == avant)["texte"] = apres
    with pytest.raises(ValueError, match=raison):
        lire(textes)


def test_lecture_peu_sure_refusee():
    textes = copy.deepcopy(FACTURE)
    textes[8]["score"] = 0.5
    with pytest.raises(ValueError, match="peu sûre"):
        lire(textes)


@pytest.mark.skipif(not SAISIE.exists(), reason="le dossier data/ n'est pas là")
def test_ocr_identique_a_la_lecture_manuelle():
    """Compare l'OCR avec les 6 factures recopiées à la main (environ 30 secondes)."""
    lues, lignes, refusees = factures.lire_dossier(factures.SCANS)
    assert refusees == []

    main = pd.read_csv(SAISIE / "factures.csv")
    attendu = {(f.fichier, f.numero, f.date, f.total_ht, f.tva, f.total_ttc,
                f.mention if pd.notna(f.mention) else None) for f in main.itertuples()}
    obtenu = {(f["fichier"], f["numero"], f["date_facture"].strftime("%d/%m/%Y"), f["total_ht"],
               f["montant_tva"], f["total_ttc"], f["mention"]) for f in lues}
    assert obtenu == attendu

    colonnes = ["numero", "reference", "designation", "quantite", "prix_unitaire_ht"]
    main = pd.read_csv(SAISIE / "factures_lignes.csv")[colonnes]
    attendu = sorted(main.itertuples(index=False, name=None))
    assert sorted(tuple(ligne[c] for c in colonnes) for ligne in lignes) == attendu
