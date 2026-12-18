"""Lit les factures fournisseurs scannées avec un OCR et en fait 2 CSV propres.

Lancer : python src/pipeline/factures.py
Autre dossier : python src/pipeline/factures.py "chemin/du/dossier"

L'OCR (RapidOCR) est gratuit et marche sans internet une fois installé.
Il peut se tromper : le script refait donc tous les calculs de la facture.
Une facture mal lue est refusée et signalée, elle n'entre pas dans les CSV.
"""
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from statistics import median

import pandas as pd

from noms import unifier

RACINE = Path(__file__).resolve().parents[2]
SCANS = RACINE / "data" / "03-Factures-fournisseurs-scannees"
SORTIE = RACINE / "data" / "processed"

CONFIANCE_MIN = 0.80  # en dessous, l'OCR n'est pas assez sûr de ce qu'il lit
MONTANT = r"(\d[\d ]*,\d{2})"

NUMERO = re.compile(r"FACTURE\s*N\s*[°º]?\s*(\S+)")
DATE = re.compile(r"Date\s*:\s*(\d{2}/\d{2}/\d{4})")
TOTAL_HT = re.compile(rf"Total\s*HT\s*:\s*{MONTANT}\s*€")
TVA = re.compile(rf"TVA\s*20\s*%\s*:\s*{MONTANT}\s*€")
TOTAL_TTC = re.compile(rf"TTC\s*:\s*{MONTANT}\s*€")
PIED_DE_PAGE = re.compile(r"DONN[ÉE]ES FICTIVES.*")


def en_nombre(texte):
    """'1 548,72' -> 1548.72"""
    return float(texte.replace(" ", "").replace(",", "."))


def lire_image(chemin, moteur):
    """Renvoie les textes de l'image avec leur position, page remise droite."""
    resultat = moteur(str(chemin))
    if resultat.txts is None:
        raise ValueError("aucun texte lu")

    # Le scan est de travers : l'angle se mesure sur le bord haut des textes longs
    angles = [math.atan2(b[1][1] - b[0][1], b[1][0] - b[0][0])
              for b in resultat.boxes if b[1][0] - b[0][0] > 100]
    angle = median(angles) if angles else 0.0

    textes = []
    for boite, texte, score in zip(resultat.boxes, resultat.txts, resultat.scores):
        x = sum(p[0] for p in boite) / 4
        y = sum(p[1] for p in boite) / 4
        textes.append({
            "texte": texte.strip(),
            "score": float(score),
            "x": x * math.cos(angle) + y * math.sin(angle),
            "y": y * math.cos(angle) - x * math.sin(angle),
            "hauteur": math.dist(boite[0], boite[3]),
        })
    return sorted(textes, key=lambda t: t["y"])


def regrouper_en_lignes(textes):
    """Met ensemble les textes à la même hauteur, de gauche à droite."""
    lignes = []
    for t in sorted(textes, key=lambda t: t["y"]):
        if lignes and t["y"] - lignes[-1][-1]["y"] < t["hauteur"] / 2:
            lignes[-1].append(t)
        else:
            lignes.append([t])
    return [[t["texte"] for t in sorted(ligne, key=lambda t: t["x"])] for ligne in lignes]


def trouver(motif, textes, libelle):
    """Cherche une information ; s'arrête si elle manque ou si elle est en double."""
    trouves = [(t, m[1]) for t in textes if (m := motif.fullmatch(t["texte"]))]
    if len(trouves) != 1:
        raise ValueError(f"{libelle} : {len(trouves)} trouvé(s) au lieu de 1")
    return trouves[0]


def lire_facture(fichier, textes):
    """Transforme les textes lus en une facture et ses lignes de produits."""
    textes = [t for t in textes if not PIED_DE_PAGE.fullmatch(t["texte"])]
    douteux = [t["texte"] for t in textes if t["score"] < CONFIANCE_MIN]
    if douteux:
        raise ValueError(f"lecture peu sûre : {douteux}")

    _, numero = trouver(NUMERO, textes, "numéro")
    _, jour = trouver(DATE, textes, "date")
    t_ht, total_ht = trouver(TOTAL_HT, textes, "total HT")
    t_tva, montant_tva = trouver(TVA, textes, "TVA")
    t_ttc, total_ttc = trouver(TOTAL_TTC, textes, "total TTC")
    t_entete, _ = trouver(re.compile(r"(Réf\.?)"), textes, "en-tête du tableau")

    # Le fournisseur est le premier texte à gauche, en haut de la page
    haut = [t for t in textes if t["y"] < t_entete["y"] and not NUMERO.fullmatch(t["texte"])]
    fournisseur = min(haut, key=lambda t: t["y"])["texte"]

    # Les produits sont entre l'en-tête du tableau et le total HT
    marge = t_entete["hauteur"] / 2
    tableau = [t for t in textes if t_entete["y"] + marge < t["y"] < t_ht["y"] - marge]
    produits = []
    for rang, cellules in enumerate(regrouper_en_lignes(tableau), start=1):
        if len(cellules) != 4 or not cellules[2].isdigit() or not re.fullmatch(MONTANT, cellules[3]):
            raise ValueError(f"ligne de produit mal lue : {cellules}")
        quantite, prix = int(cellules[2]), en_nombre(cellules[3])
        produits.append({"numero": numero, "ligne": rang, "reference": cellules[0],
                         "designation": cellules[1], "quantite": quantite,
                         "prix_unitaire_ht": prix, "total_ht": round(quantite * prix, 2)})

    # Ce qui reste sous le tableau est un mot ajouté sur la facture : « PAYÉ »
    reste = [t["texte"] for t in textes
             if t["y"] >= t_ht["y"] - marge and t not in (t_ht, t_tva, t_ttc)]
    facture = {
        "fichier": fichier,
        "fournisseur": fournisseur,
        "numero": numero,
        "date_facture": datetime.strptime(jour, "%d/%m/%Y").date(),
        "total_ht": en_nombre(total_ht),
        "montant_tva": en_nombre(montant_tva),
        "total_ttc": en_nombre(total_ttc),
        "mention": " ".join(reste) or None,
    }
    return facture, produits


def verifier(facture, produits):
    """Refait les totaux, à 2 centimes près : une erreur de lecture les fausse."""
    if not produits:
        raise ValueError("aucun produit trouvé")
    calculs = {
        "total HT": (sum(p["total_ht"] for p in produits), facture["total_ht"]),
        "TVA": (facture["total_ht"] * 0.20, facture["montant_tva"]),
        "total TTC": (facture["total_ht"] + facture["montant_tva"], facture["total_ttc"]),
    }
    for libelle, (calcule, ecrit) in calculs.items():
        if abs(calcule - ecrit) > 0.02:
            raise ValueError(f"{libelle} lu {ecrit}, calculé {calcule:.2f}")


def unifier_noms(facture, produits):
    """Remplace les noms lus par ceux de la table des correspondances."""
    facture["fournisseur"] = unifier(pd.Series([facture["fournisseur"]]), "fournisseur").iloc[0]
    for p in produits:
        par_reference, par_nom = unifier(pd.Series([p["reference"], p["designation"]]), "produit")
        if par_reference != par_nom:
            raise ValueError(f"{p['reference']} ne correspond pas à {p['designation']}")
        p["produit"] = par_reference


def lire_dossier(dossier):
    """Lit toutes les factures ; renvoie les bonnes et la liste des refusées."""
    from rapidocr import RapidOCR  # chargé ici car il est lent à démarrer
    moteur = RapidOCR(params={"Global.log_level": "error"})

    factures, lignes, refusees = [], [], []
    images = sorted(f for f in Path(dossier).iterdir()
                    if f.suffix.lower() in {".jpg", ".jpeg", ".png"})
    for image in images:
        try:
            facture, produits = lire_facture(image.name, lire_image(image, moteur))
            verifier(facture, produits)
            unifier_noms(facture, produits)
            if facture["numero"] in {f["numero"] for f in factures}:
                raise ValueError(f"numéro {facture['numero']} déjà lu")
        except ValueError as erreur:
            refusees.append(f"{image.name} : {erreur}")
        else:
            factures.append(facture)
            lignes.extend(produits)
    return factures, lignes, refusees


def main():
    dossier = Path(sys.argv[1]) if len(sys.argv) > 1 else SCANS
    factures, lignes, refusees = lire_dossier(dossier)

    if factures:
        colonnes = ["numero", "ligne", "produit", "reference", "designation",
                    "quantite", "prix_unitaire_ht", "total_ht"]
        pd.DataFrame(factures).to_csv(SORTIE / "factures_fournisseurs.csv", index=False, encoding="utf-8")
        pd.DataFrame(lignes)[colonnes].to_csv(SORTIE / "factures_lignes.csv", index=False, encoding="utf-8")
    print(f"factures_fournisseurs.csv : {len(factures)} factures")
    print(f"factures_lignes.csv : {len(lignes)} produits")
    if refusees:
        print("FACTURES REFUSÉES, à vérifier à la main :")
        print("\n".join(refusees))
        sys.exit(1)


if __name__ == "__main__":
    main()
