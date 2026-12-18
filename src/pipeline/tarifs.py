"""Nettoie l'onglet « tarifs perso » de Bruno.

Lancer : python src/pipeline/tarifs.py

Ces prix ne sont pas ceux du référentiel : les deux listes restent séparées.
Chaque produit est seulement relié au produit du référentiel du même type.
Lancer referentiel.py avant : les références y sont vérifiées.
"""
from pathlib import Path

import pandas as pd

from noms import unifier

RACINE = Path(__file__).resolve().parents[2]
SOURCE = RACINE / "data" / "01-Tableurs-de-Bruno" / "SUIVI DEVIS 2026 v3 FINAL (2).xlsx"
REFERENTIEL = RACINE / "data" / "processed" / "produits.csv"
SORTIE = RACINE / "data" / "processed" / "tarifs_perso.csv"

# Produit de Bruno -> (produit du référentiel, type de lien)
# « même type » : même genre d'ouvrage, mais ni le même fournisseur ni le même prix.
LIENS = {
    "FEN-PVC-2V": ("PVC-FEN-CONF-04", "même type"),
    "PF-PVC": ("PVC-PORTE-FEN-05", "même type"),
    "BAIE-ALU-240": ("KL-BAIE-ALU-02", "même type"),  # 210 cm de large au lieu de 240
    "PE-ALU": ("KL-PORTE-ALU-03", "même type"),
    "VR-ELEC": ("VR-ELEC-SOMFY-09", "même type"),
    # Bruno ne précise pas le bois. La fenêtre en chêne est fabriquée par l'atelier :
    # s'il l'achète, c'est plutôt celle en mélèze.
    "FEN-BOIS-2V": ("BOIS-FEN-MELEZE-13", "à confirmer"),
    "FEN-ALU-1V": (None, "sans équivalent"),  # le référentiel n'a que la 2 vantaux
    "VB-BOIS": (None, "sans équivalent"),  # aucun volet battant dans le référentiel
}


def relier(produits, references):
    """Renvoie la référence et le type de lien de chaque produit de Bruno."""
    absents = set(produits) - set(LIENS)
    if absents:
        raise ValueError(f"Produits à ajouter dans LIENS : {absents}")
    fausses = {ref for ref, _ in LIENS.values() if ref} - set(references)
    if fausses:
        raise ValueError(f"Références absentes du référentiel : {fausses}")
    return [LIENS[p][0] for p in produits], [LIENS[p][1] for p in produits]


def main():
    brut = pd.read_excel(SOURCE, sheet_name="tarifs perso", header=1, dtype=object).dropna(how="all")
    vente = brut["prix vente"].astype(str).str.strip()
    tarifs = pd.DataFrame({
        "produit": unifier(brut["réf"], "produit"),
        "designation": brut["désignation"].str.strip(),
        "prix_achat_ht": brut["prix achat HT"].astype(float),
        "prix_vente_ht": vente.str.replace(r"[~€\s]", "", regex=True).astype(float),
        "prix_approximatif": vente.str.startswith("~"),  # « ~495 »
        "fournisseur": unifier(brut["fournisseur"], "fournisseur"),
        "mise_a_jour": brut["MAJ"].astype(str).str.strip().replace("?", None),  # « ? » = inconnu
        "a_verifier": brut["fournisseur"].str.contains("?", regex=False),  # « nouveau tarif? »
    })
    references = pd.read_csv(REFERENTIEL)["ref"]
    tarifs["ref_referentiel"], tarifs["lien_referentiel"] = relier(tarifs["produit"], references)
    if not tarifs["produit"].is_unique:
        raise ValueError("Un produit apparaît deux fois")
    if not (tarifs["prix_vente_ht"] > tarifs["prix_achat_ht"]).all():
        raise ValueError("Un prix de vente est plus bas que le prix d'achat")
    tarifs.to_csv(SORTIE, index=False, encoding="utf-8")
    print(f"tarifs_perso.csv : {len(tarifs)} produits")
    print(tarifs["lien_referentiel"].value_counts().to_string())


if __name__ == "__main__":
    main()
