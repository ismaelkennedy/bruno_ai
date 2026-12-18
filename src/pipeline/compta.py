"""Nettoie l'export comptable du cabinet.

Lancer : python src/pipeline/compta.py

Aucun montant n'est corrigé ni supprimé. Une écriture douteuse garde ses
valeurs d'origine, et la colonne « anomalie » dit pourquoi elle est douteuse.
"""
from pathlib import Path

import pandas as pd

from noms import unifier

RACINE = Path(__file__).resolve().parents[2]
SOURCE = RACINE / "data" / "02-Comptabilite" / "export_compta_2026_cabinet.csv"
SORTIE = RACINE / "data" / "processed" / "ecritures_compta.csv"

JOURNAUX = {"VE": "vente", "AC": "achat", "BQ": "banque"}


def en_nombre(colonne):
    """'7525,08' -> 7525.08 ; case vide -> vide"""
    return colonne.str.replace(",", ".", regex=False).astype(float)


def trouver_anomalie(ecriture):
    """Dit ce qui est douteux dans une écriture, ou None si tout va bien."""
    debit, credit = pd.notna(ecriture["debit"]), pd.notna(ecriture["credit"])
    if not debit and not credit:
        return "aucun montant"
    if debit and credit:
        return "débit et crédit en même temps"
    # Un avoir est un remboursement : il devrait être au crédit, pas au débit
    if ecriture["type_piece"] == "avoir" and debit:
        return "avoir enregistré comme un achat"
    # Sur le compte banque : débit = argent reçu, crédit = argent dépensé
    if ecriture["journal"] == "banque":
        recu_attendu = ecriture["libelle"].startswith("VIR CLIENT")
        if recu_attendu != debit:
            return "sens débit/crédit à vérifier"
    return None


def nettoyer(brut):
    libelle = brut["EcritureLib"].str.strip()
    compta = pd.DataFrame({
        "piece_ref": brut["PieceRef"].str.strip(),
        "journal": brut["JournalCode"].map(JOURNAUX),
        "date_ecriture": pd.to_datetime(brut["EcritureDate"], format="%Y%m%d").dt.date,
        "compte": brut["CompteNum"],
        "compte_libelle": brut["CompteLib"],
        "libelle": libelle,
        "debit": en_nombre(brut["Debit"]),
        "credit": en_nombre(brut["Credit"]),
    })
    vente, achat = compta["journal"] == "vente", compta["journal"] == "achat"

    # « Fact M. Le Goff » -> client M. Le Goff ; « KPRO avoir » -> fournisseur KPRO Menuiseries
    compta["client"] = unifier(libelle[vente].str.removeprefix("Fact "), "client")
    compta["fournisseur"] = unifier(
        libelle[achat].str.replace(r" (avoir|fact)$", "", regex=True), "fournisseur")
    compta["type_piece"] = None
    compta.loc[vente | libelle.str.endswith(" fact"), "type_piece"] = "facture"
    compta.loc[libelle.str.endswith(" avoir"), "type_piece"] = "avoir"
    compta["anomalie"] = compta.apply(trouver_anomalie, axis=1)
    return compta


def verifier(brut, compta):
    """Arrête le script si une écriture a été perdue ou mal lue."""
    if len(compta) != len(brut):
        raise ValueError("Des écritures ont disparu")
    if not compta["piece_ref"].is_unique:
        raise ValueError("Deux écritures ont la même référence")
    if compta[["journal", "date_ecriture", "libelle"]].isna().any().any():
        raise ValueError("Journal, date ou libellé manquant")
    for avant, apres in (("Debit", "debit"), ("Credit", "credit")):
        if brut[avant].notna().sum() != compta[apres].notna().sum():
            raise ValueError(f"Des montants ont disparu dans {apres}")


def main():
    brut = pd.read_csv(SOURCE, sep=";", encoding="latin-1", dtype=str, skiprows=1)
    compta = nettoyer(brut)
    verifier(brut, compta)
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    compta.to_csv(SORTIE, index=False, encoding="utf-8")

    print(f"ecritures_compta.csv : {len(compta)} écritures")
    print(compta["journal"].value_counts().to_string())
    print(f"Total facturé aux clients : {compta.loc[compta['journal'] == 'vente', 'credit'].sum():.2f}")
    print("Anomalies :")
    print(compta.groupby(["journal", "anomalie"]).size().to_string())


if __name__ == "__main__":
    main()
