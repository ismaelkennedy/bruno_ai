"""Transforme le référentiel Excel de Bruno en 3 CSV propres.

Entrée  : data/2-Referentiels-Ateliers-Michel.xlsx (jamais modifié)
Sorties : data/processed/produits.csv, regles.csv, accords.csv

Lancer  : python pipeline/referentiel.py
"""
import re
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
SOURCE = RACINE / "data" / "raw" / "2-Referentiels-Ateliers-Michel.xlsx"
SORTIE = RACINE / "data" / "processed"


def en_nombre(valeur):
    """'1 470,00 €' -> 1470.0 ; '2,5 h' -> 2.5 ; '5,5%' -> 5.5 ; vide -> None"""
    if pd.isna(valeur):
        return None
    texte = re.sub(r"[^\d,.\-]", "", str(valeur)).replace(",", ".")
    return float(texte) if texte else None


def lire_seuil(texte):
    """'Ud <= 1.40 W/m²K' -> ('<=', 1.4) ; 'Non requis' -> (None, None)"""
    trouve = re.search(r"(<=|>=|<|>)\s*(\d+(?:[.,]\d+)?)", str(texte))
    if not trouve:
        return None, None
    return trouve.group(1), float(trouve.group(2).replace(",", "."))


def nettoyer_produits(df):
    return pd.DataFrame({
        "ref": df["Ref_Produit"].str.strip(),
        "categorie": df["Categorie"].str.strip(),
        "fournisseur": df["Fournisseur"].str.strip(),
        "designation": df["Designation"].str.strip(),
        "dimensions": df["Dimensions_Standard"].str.strip(),
        "prix_achat_ht": df["Prix_Achat_HT"].map(en_nombre),
        "coef_marge": df["Coefficient_Marge"].map(en_nombre),
        "prix_vente_ht": df["Prix_Vente_Base_HT"].map(en_nombre),
        "temps_pose_h": df["Temps_Pose_Heures"].map(en_nombre),
        "taux_horaire_ht": df["Taux_Horaire_Pose_HT"].map(en_nombre),
        "coef_thermique": df["Coef_Uw_Thermique"].map(en_nombre),
        "source": df["Source_Catalogue"].str.strip(),
    })


def nettoyer_regles(df):
    seuils = df["Seuil_Technique_Uw"].map(lire_seuil)
    codes = df["Code_Regle"].str.strip()
    return pd.DataFrame({
        "code": codes,
        # Les règles MAJ-... changent le temps de pose, elles ne décident pas de la TVA.
        "type_regle": ["majoration" if c.startswith("MAJ") else "tva" for c in codes],
        "categorie": df["Categorie_Regle"].str.strip(),
        "condition": df["Condition_Declenchement"].str.strip(),
        "seuil_operateur": [s[0] for s in seuils],
        "seuil_valeur": [s[1] for s in seuils],
        "taux_tva": df["Taux_TVA_Applicable"].map(en_nombre),
        "majoration_pose_pct": df["Majoration_Temps_Pose_Pct"].map(en_nombre),
        "mention_devis": df["Mention_Obligatoire_Devis"].str.strip(),
        "source": df["Source_Reglementaire"].str.strip(),
    })


def nettoyer_accords(df):
    return pd.DataFrame({
        "fournisseur": df["Fournisseur"].str.strip(),
        "actif": df["Accord_Actif"].str.strip().str.lower().eq("oui"),
        "remise_pct": df["Remise_Negociee_Pct"].map(en_nombre),
        "date_fin": pd.to_datetime(df["Date_Fin_Accord"]).dt.date,
        "note": df["Note"].str.strip(),
    })


def verifier(produits, regles, accords):
    """Arrête le script si les données sont incomplètes ou incohérentes."""
    assert len(produits) == 14, f"14 produits attendus, {len(produits)} trouvés"
    assert len(regles) == 9, f"9 règles attendues, {len(regles)} trouvées"
    assert len(accords) == 5, f"5 accords attendus, {len(accords)} trouvés"
    assert produits["ref"].is_unique, "Référence produit en double"
    assert regles["code"].is_unique, "Code de règle en double"
    prix = ["prix_achat_ht", "coef_marge", "prix_vente_ht", "temps_pose_h", "taux_horaire_ht"]
    assert produits[prix].notna().all().all(), "Prix ou temps de pose manquant"
    ecart = (produits["prix_achat_ht"] * produits["coef_marge"] - produits["prix_vente_ht"]).abs()
    assert (ecart < 0.01).all(), "Prix de vente différent de achat x marge"


def main():
    onglets = pd.read_excel(SOURCE, sheet_name=None)
    produits = nettoyer_produits(onglets["Grille_Tarifs_Fournisseurs"])
    regles = nettoyer_regles(onglets["Regles_RGE_2026"])
    accords = nettoyer_accords(onglets["Accords_Fournisseurs"])
    verifier(produits, regles, accords)

    SORTIE.mkdir(parents=True, exist_ok=True)
    for nom, table in {"produits": produits, "regles": regles, "accords": accords}.items():
        table.to_csv(SORTIE / f"{nom}.csv", index=False, encoding="utf-8")
        print(f"{nom}.csv : {len(table)} lignes")

    sans_accord = sorted(set(produits["fournisseur"]) - set(accords["fournisseur"]))
    print("Fournisseurs sans accord :", ", ".join(sans_accord) or "aucun")


if __name__ == "__main__":
    main()
