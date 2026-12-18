"""Lit les anciens devis PDF de Bruno et en fait 2 CSV propres.

Lancer : python src/pipeline/devis_pdf.py   (après src/pipeline/devis.py)
Autre dossier : python src/pipeline/devis_pdf.py "chemin/du/dossier"

Les PDF ne sont jamais modifiés. Une information absente reste vide.
Le nom du fichier ne donne pas le bon client : on garde celui écrit dans le devis.
"""
import re
import sys
from pathlib import Path

import pandas as pd
import pdfplumber

RACINE = Path(__file__).resolve().parents[2]
SOURCE = RACINE / "data" / "04-Devis-anciens"
SORTIE = RACINE / "data" / "processed"

MONTANT = r"\d{1,3}(?: \d{3})+(?:\.\d{2})?|\d+(?:\.\d{2})?"  # 8 600.00 ou 780

# Les lignes que l'on sait lire
NUMERO = re.compile(r"DEVIS n° (\S+)")
CLIENT = re.compile(r".*Client : (.+)")
PRODUIT = re.compile(rf"(\d+) x (.+?) ({MONTANT}) €")
POSE = re.compile(rf"Pose et dépose ({MONTANT}) €")
POSE_A_VERIFIER = re.compile(r"Pose incluse \? -")
TOTAL_HT = re.compile(rf"Total HT ({MONTANT})")
TVA = re.compile(rf"TVA (\d+(?:\.\d+)?)% ({MONTANT})")
TOTAL_TTC = re.compile(rf"TTC ({MONTANT})")
ATTESTATION = re.compile(r"Attestation TVA réduite : (.+)")
A_IGNORER = re.compile(r"(A\. MICHEL|ATELIERS MICHEL|DONNÉES FICTIVES).*", re.IGNORECASE)


def en_nombre(texte):
    """'8 600.00' -> 8600.0"""
    return float(texte.replace(" ", ""))


def lire_devis(fichier, texte):
    """Renvoie le devis (un dictionnaire) et ses produits (une liste)."""
    devis = {"fichier": fichier, "numero": None, "client": None, "ville": None,
             "total_ht": None, "tva": None, "montant_tva": None, "total_ttc": None,
             "pose_ht": None, "pose_a_verifier": False, "attestation_tva": "non précisé"}
    produits = []
    ville_attendue = False

    for ligne in filter(None, map(str.strip, texte.splitlines())):
        if ville_attendue:  # la ville est toujours juste sous le client
            devis["ville"] = ligne
            ville_attendue = False
        elif m := NUMERO.fullmatch(ligne):
            devis["numero"] = m[1]
        elif m := CLIENT.fullmatch(ligne):
            devis["client"] = m[1]
            ville_attendue = True
        elif m := PRODUIT.fullmatch(ligne):
            quantite, total = int(m[1]), en_nombre(m[3])
            produits.append({"fichier": fichier, "ligne": len(produits) + 1,
                             "designation": m[2], "quantite": quantite,
                             "prix_unitaire_ht": round(total / quantite, 2), "total_ht": total})
        elif m := POSE.fullmatch(ligne):
            devis["pose_ht"] = en_nombre(m[1])
        elif POSE_A_VERIFIER.fullmatch(ligne):
            devis["pose_a_verifier"] = True
        elif m := TOTAL_HT.fullmatch(ligne):
            devis["total_ht"] = en_nombre(m[1])
        elif m := TVA.fullmatch(ligne):
            devis["tva"], devis["montant_tva"] = float(m[1]), en_nombre(m[2])
        elif m := TOTAL_TTC.fullmatch(ligne):
            devis["total_ttc"] = en_nombre(m[1])
        elif m := ATTESTATION.fullmatch(ligne):
            devis["attestation_tva"] = m[1].lower()
        elif not A_IGNORER.fullmatch(ligne):
            raise ValueError(f"{fichier} : ligne non comprise : {ligne}")
    return devis, produits


def verifier(devis, produits):
    """Refait les calculs du devis et s'arrête si quelque chose est faux ou manquant."""
    nom = devis["fichier"]
    for champ in ("numero", "client", "ville", "total_ht", "tva", "montant_tva", "total_ttc"):
        if devis[champ] is None:
            raise ValueError(f"{nom} : {champ} introuvable")
    if not produits:
        raise ValueError(f"{nom} : aucun produit trouvé")

    somme = sum(p["total_ht"] for p in produits) + (devis["pose_ht"] or 0)
    calculs = {
        "Total HT": (somme, devis["total_ht"]),
        "TVA": (devis["total_ht"] * devis["tva"] / 100, devis["montant_tva"]),
        "TTC": (devis["total_ht"] + devis["montant_tva"], devis["total_ttc"]),
    }
    for libelle, (calcule, ecrit) in calculs.items():
        if abs(calcule - ecrit) > 0.02:  # on accepte les centimes d'arrondi
            raise ValueError(f"{nom} : {libelle} écrit {ecrit}, calculé {calcule:.2f}")


def main():
    dossier = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    fichiers = sorted(dossier.glob("*.pdf"))
    if not fichiers:
        sys.exit(f"Aucun PDF dans {dossier}")

    tous_devis, tous_produits = [], []
    for fichier in fichiers:
        with pdfplumber.open(fichier) as pdf:
            texte = "\n".join(page.extract_text() or "" for page in pdf.pages)
        devis, produits = lire_devis(fichier.name, texte)
        verifier(devis, produits)
        tous_devis.append(devis)
        tous_produits.extend(produits)

    devis, produits = pd.DataFrame(tous_devis), pd.DataFrame(tous_produits)

    # Un même numéro peut désigner un autre devis dans le suivi Excel
    suivi = pd.read_csv(SORTIE / "devis.csv")
    devis["numero_deja_dans_suivi"] = devis["numero"].isin(suivi["numero"])

    devis.to_csv(SORTIE / "devis_pdf.csv", index=False, encoding="utf-8")
    produits.to_csv(SORTIE / "devis_pdf_lignes.csv", index=False, encoding="utf-8")

    print(f"devis_pdf.csv : {len(devis)} devis")
    print(f"devis_pdf_lignes.csv : {len(produits)} produits")
    sans_preuve = devis[(devis["tva"] == 5.5) & (devis["attestation_tva"] == "non fournie")]
    print("TVA 5,5 % sans attestation :", ", ".join(sans_preuve["numero"]) or "aucun")
    print("Pose à vérifier :", ", ".join(devis.loc[devis["pose_a_verifier"], "numero"]) or "aucun")
    print("Numéro déjà utilisé dans le suivi :",
          ", ".join(devis.loc[devis["numero_deja_dans_suivi"], "numero"]) or "aucun")
    inconnus = sorted(set(devis["client"]) - set(suivi["client"]))
    print("Clients absents du suivi :", ", ".join(inconnus) or "aucun")


if __name__ == "__main__":
    main()
