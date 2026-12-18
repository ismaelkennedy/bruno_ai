"""Nettoie le suivi des devis de Bruno.

Entrée : data/01-Tableurs-de-Bruno/SUIVI DEVIS 2026 v3 FINAL (2).xlsx (jamais modifié)
Sortie : data/processed/devis.csv

Lancer : python src/pipeline/devis.py
     ou : python src/pipeline/devis.py "chemin/vers/nouveau_fichier.xlsx"
"""
import re
import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[2]
SOURCE = RACINE / "data" / "01-Tableurs-de-Bruno" / "SUIVI DEVIS 2026 v3 FINAL (2).xlsx"
SORTIE = RACINE / "data" / "processed" / "devis.csv"

ANNEE = 2026  # le fichier est le suivi 2026 : on l'utilise quand l'année manque

# Ce que Bruno écrit -> le statut que l'on garde
STATUTS = {
    "signe": "signé",
    "signé": "signé",
    "ok": "signé",
    "perdu": "refusé",
    "à refaire": "refusé",
    "envoyé": "envoyé",
    "relancé 2x": "relancé",
    "en attente": "à compléter",
    "": "inconnu",
}

# Statut inconnu : la remarque de Bruno donne un indice, que Bruno confirme dans le site
PROPOSITIONS = {
    "a rappelé": "envoyé",
    "attente aides MaPrimeRénov": "envoyé",
    "voir avec fournisseur": "à compléter",
}


def texte(valeur):
    """Case vide -> '' ; sinon le texte sans espaces autour."""
    return "" if pd.isna(valeur) else str(valeur).strip()


def nettoyer_numero(valeur):
    """'D4' -> 'D2026-004' ; '2026/7' -> 'D2026-007'"""
    numero = int(re.findall(r"\d+", texte(valeur))[-1])
    return f"D{ANNEE}-{numero:03d}"


def nettoyer_date(valeur):
    """'11/10' -> 2026-10-11 ; '17-10-26' -> 2026-10-17"""
    if isinstance(valeur, datetime):
        return valeur.date()
    morceaux = [int(m) for m in re.split(r"[/-]", texte(valeur))]
    jour, mois = morceaux[0], morceaux[1]
    annee = morceaux[2] if len(morceaux) == 3 else ANNEE
    if annee < 100:
        annee += 2000
    return date(annee, mois, jour)


def annee_manquante(valeur):
    """Vrai si Bruno a écrit seulement le jour et le mois."""
    return bool(re.fullmatch(r"\d{1,2}/\d{1,2}", texte(valeur)))


def nettoyer_montant(valeur):
    """'8 330€' -> 8330.0"""
    return float(re.sub(r"[^\d,.]", "", texte(valeur)).replace(",", "."))


def nettoyer_tva(valeur):
    """'5,5 RGE' -> 5.5 ; '10%' -> 10.0 ; '?' ou vide -> None (inconnu)"""
    trouve = re.search(r"\d+(?:[.,]\d+)?", texte(valeur))
    return float(trouve.group().replace(",", ".")) if trouve else None


def nettoyer_statut(statut, relance):
    """'SIGNE' -> 'signé' ; vide ou 'envoyé' mais client relancé -> 'relancé' ; vide ou mot nouveau -> 'inconnu'"""
    mot = texte(statut).lower()
    if mot in ("", "envoyé") and texte(relance) != "":
        return "relancé"
    return STATUTS.get(mot, "inconnu")


def nettoyer_clients(colonne):
    """'MME PASQUIER' et 'Mme Pasquier' -> 'Mme Pasquier'"""
    noms = {}
    for nom in colonne.map(texte):
        if not nom.isupper():
            noms[nom.lower()] = nom
    return [noms[texte(nom).lower()] for nom in colonne]


def nettoyer(brut):
    brut = brut.dropna(subset=["N°"])  # lignes vides
    remarque = brut["remarque"].map(texte)
    brut = brut[remarque != "DOUBLON"]  # doublons sûrs
    remarque = brut["remarque"].map(texte)

    devis = pd.DataFrame({
        "numero": brut["N°"].map(nettoyer_numero),
        "numero_origine": brut["N°"].map(texte),
        "date": brut["date"].map(nettoyer_date),
        "annee_supposee": brut["date"].map(annee_manquante),
        "client": nettoyer_clients(brut["client"]),
        "ville": brut["ville"].map(texte),
        "objet": brut["objet"].map(texte),
        "montant_ht": brut["montant"].map(nettoyer_montant),
        "tva": brut["TVA?"].map(nettoyer_tva),
        "statut": [nettoyer_statut(s, r) for s, r in zip(brut["statut"], brut["relance"])],
        "statut_origine": brut["statut"].map(texte),
        "relance": brut["relance"].map(texte) != "",
        "doublon_possible": remarque == "doublon ?",
        "remarque": remarque,
    })
    # On propose seulement quand le statut est inconnu ; sinon la case reste vide.
    devis["statut_propose"] = devis["remarque"].map(PROPOSITIONS).where(devis["statut"] == "inconnu")
    return devis


def verifier(brut, devis):
    """Arrête le script si une ligne a été perdue ou mal lue."""
    lignes = brut.dropna(subset=["N°"])
    doublons = lignes[lignes["remarque"].map(texte) == "DOUBLON"]
    assert len(devis) == len(lignes) - len(doublons), "Des devis ont disparu"
    assert devis["numero"].is_unique, "Deux devis ont le même numéro"
    assert set(doublons["N°"].map(nettoyer_numero)) <= set(devis["numero"]), "Doublon sans original"
    assert (devis["montant_ht"] > 0).all(), "Montant nul ou négatif"
    assert devis["tva"].dropna().isin([5.5, 10, 20]).all(), "Taux de TVA inattendu"
    assert all(d.year == ANNEE for d in devis["date"]), "Date hors 2026"


def main():
    # Sans argument : le fichier habituel. Sinon : le fichier donné.
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    brut = pd.read_excel(source, sheet_name=0, header=1, dtype=object)
    devis = nettoyer(brut)
    verifier(brut, devis)

    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    devis.to_csv(SORTIE, index=False, encoding="utf-8")

    print(f"devis.csv : {len(devis)} devis, {devis['client'].nunique()} clients")
    print(f"Dates sans année : {devis['annee_supposee'].sum()}")
    print(f"TVA inconnue : {devis['tva'].isna().sum()}")
    print(f"Doublons possibles à vérifier : {devis['doublon_possible'].sum()}")
    print(devis["statut"].value_counts().to_string())

    print(f"Statuts proposés à Bruno : {devis['statut_propose'].notna().sum()}")

    nouveaux = {s for s in devis["statut_origine"] if s.lower() not in STATUTS}
    if nouveaux:
        print("ATTENTION, statuts jamais vus, à ajouter dans STATUTS :", ", ".join(sorted(nouveaux)))


if __name__ == "__main__":
    main()
