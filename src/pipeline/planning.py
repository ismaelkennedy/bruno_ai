"""Nettoie le planning des poses de Bruno.

Lancer : python src/pipeline/planning.py

Les heures réelles manquantes restent vides. La date est calculée à partir du
numéro de semaine (calendrier français) : elle n'est pas écrite par Bruno.
"""
from datetime import date
from pathlib import Path

import pandas as pd

from noms import unifier

RACINE = Path(__file__).resolve().parents[2]
SOURCE = RACINE / "data" / "01-Tableurs-de-Bruno" / "planning poses 2026.xlsx"
SORTIE = RACINE / "data" / "processed" / "poses.csv"
ANNEE = 2026

JOURS = {"lun": "lundi", "lundi": "lundi", "mar": "mardi", "mardi": "mardi",
         "mer": "mercredi", "jeu": "jeudi", "ven": "vendredi"}
NUMERO_JOUR = {"lundi": 1, "mardi": 2, "mercredi": 3, "jeudi": 4, "vendredi": 5}


def doubles_affectations(poses):
    """Repère une personne prévue sur plusieurs poses le même jour.

    L'intérim est ignoré : il peut s'agir de plusieurs personnes.
    """
    personnes = poses[["date_pose", "equipe"]].copy()
    personnes["personne"] = personnes["equipe"].str.split(" + ", regex=False)
    personnes = personnes.explode("personne")
    personnes = personnes[personnes["personne"] != "intérim"]
    en_double = personnes[personnes.duplicated(["date_pose", "personne"], keep=False)]
    return poses.index.isin(en_double.index)


def nettoyer(brut):
    jours = brut["jour"].str.strip().str.lower()
    inconnus = set(jours) - set(JOURS)
    if inconnus:
        raise ValueError(f"Jours inconnus : {inconnus}")

    poses = pd.DataFrame({
        "id": range(1, len(brut) + 1),
        "semaine": brut["semaine"].str.removeprefix("S").astype(int),
        "jour": jours.map(JOURS),
        "equipe": brut["équipe"].str.strip(),
        "client": unifier(brut["client"], "client"),
        "ville": brut["adresse"].str.strip(),
        "produit": unifier(brut["ouvrage"], "produit"),
        "ouvrage": brut["ouvrage"].str.strip(),
        "heures_prevues": brut["heures prévues"].astype(float),
        "heures_reelles": brut["heures réelles"].astype(float),
        "note": brut["note"].str.strip(),
    })
    dates = [date.fromisocalendar(ANNEE, s, NUMERO_JOUR[j])
             for s, j in zip(poses["semaine"], poses["jour"])]
    poses.insert(3, "date_pose", dates)
    poses["double_affectation"] = doubles_affectations(poses)
    return poses


def verifier(brut, poses):
    """Arrête le script si une pose a été perdue ou mal lue."""
    if len(poses) != len(brut):
        raise ValueError("Des poses ont disparu")
    obligatoires = poses.drop(columns=["heures_reelles", "note"])
    if obligatoires.isna().any().any():
        raise ValueError("Une information obligatoire est vide")
    if not (poses["heures_prevues"] > 0).all() or (poses["heures_reelles"] <= 0).any():
        raise ValueError("Heures nulles ou négatives")


def main():
    brut = pd.read_excel(SOURCE, header=1, dtype=object).dropna(how="all")
    poses = nettoyer(brut)
    verifier(brut, poses)
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    poses.to_csv(SORTIE, index=False, encoding="utf-8")

    connues = poses.dropna(subset=["heures_reelles"])
    depassees = connues[connues["heures_reelles"] > connues["heures_prevues"]]
    print(f"poses.csv : {len(poses)} poses, {poses['client'].nunique()} clients")
    print(f"Heures réelles inconnues : {len(poses) - len(connues)}")
    print(f"Heures dépassées : {len(depassees)} poses sur {len(connues)}")
    print(f"Même personne sur plusieurs poses le même jour : {poses['double_affectation'].sum()} poses")


if __name__ == "__main__":
    main()
