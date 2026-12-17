"""Donne un seul nom à chaque client, fournisseur et produit.

La table data/raw/correspondances.csv dit quel nom garder pour chaque écriture.
"""
from pathlib import Path

import pandas as pd

TABLE = Path(__file__).resolve().parent.parent / "data" / "raw" / "correspondances.csv"


def unifier(colonne, type_nom):
    """'kpro' -> 'KPRO Menuiseries'. S'arrête si un nom n'est pas dans la table."""
    table = pd.read_csv(TABLE)
    table = table[table["type"] == type_nom].set_index("alias")["nom"]
    noms = colonne.str.strip()
    inconnus = sorted(set(noms.dropna()) - set(table.index))
    if inconnus:
        raise ValueError(f"{type_nom} à ajouter dans correspondances.csv : {', '.join(inconnus)}")
    return noms.map(table)
