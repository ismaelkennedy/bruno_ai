"""Nettoie l'onglet « tarifs perso » de Bruno.

Lancer : python pipeline/tarifs.py

Ces prix ne sont pas ceux du référentiel : les deux listes restent séparées.
"""
from pathlib import Path

import pandas as pd

from noms import unifier

RACINE = Path(__file__).resolve().parent.parent
SOURCE = RACINE / "data" / "01-Tableurs-de-Bruno" / "SUIVI DEVIS 2026 v3 FINAL (2).xlsx"
SORTIE = RACINE / "data" / "processed" / "tarifs_perso.csv"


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
    if not tarifs["produit"].is_unique:
        raise ValueError("Un produit apparaît deux fois")
    if not (tarifs["prix_vente_ht"] > tarifs["prix_achat_ht"]).all():
        raise ValueError("Un prix de vente est plus bas que le prix d'achat")
    tarifs.to_csv(SORTIE, index=False, encoding="utf-8")
    print(f"tarifs_perso.csv : {len(tarifs)} produits")


if __name__ == "__main__":
    main()
