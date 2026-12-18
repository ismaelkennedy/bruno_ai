"""Génère data/correspondances.csv : un seul nom pour chaque client, fournisseur et produit.

Lancer : python src/pipeline/correspondances.py   (avant tarifs.py, planning.py, compta.py, factures.py)

Règles, de la plus sûre à la moins sûre :
1. Une décision humaine écrite dans data/relations/decisions_noms.csv passe toujours en premier.
2. Deux écritures identiques une fois normalisées (majuscules, accents, espaces, tirets, points)
   désignent la même chose : « FENETRALU » = « FenêtrAlu », « FEN-PVC-2V » = « FENPVC2V ».
3. Un produit est relié au code de Bruno quand il correspond au code ou à la désignation
   de son onglet « tarifs perso ».
4. Tout le reste n'est JAMAIS fusionné : le nom reste seul, et il est listé dans
   data/processed/noms_a_valider.csv avec une suggestion. Un humain tranche en ajoutant
   une ligne dans decisions_noms.csv, puis on relance ce script.
"""
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

import compta
import factures
import planning
import tarifs

RACINE = Path(__file__).resolve().parents[2]
DECISIONS = RACINE / "data" / "relations" / "decisions_noms.csv"
SORTIE = RACINE / "data" / "correspondances.csv"
A_VALIDER = RACINE / "data" / "processed" / "noms_a_valider.csv"
SEUIL_SUGGESTION = 0.8


def cle(nom):
    """« FenêtrAlu » -> « fenetralu » ; « FEN-PVC-2V » -> « fenpvc2v »"""
    sans_accents = unicodedata.normalize("NFKD", str(nom)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", sans_accents.casefold())


def collecter():
    """Tous les noms bruts lus par les scripts de nettoyage, avec leur type."""
    noms = []  # (alias, type)

    brut = pd.read_excel(tarifs.SOURCE, sheet_name="tarifs perso", header=1, dtype=object).dropna(how="all")
    references = dict(zip(brut["réf"].str.strip(), brut["désignation"].str.strip()))
    noms += [(n, "produit") for n in references]
    noms += [(n, "fournisseur") for n in brut["fournisseur"].str.strip()]

    brut = pd.read_excel(planning.SOURCE, header=1, dtype=object).dropna(how="all")
    noms += [(n, "client") for n in brut["client"].str.strip()]
    noms += [(n, "produit") for n in brut["ouvrage"].str.strip()]

    brut = pd.read_csv(compta.SOURCE, sep=";", encoding="latin-1", dtype=str, skiprows=1)
    libelle = brut["EcritureLib"].str.strip()
    vente, achat = brut["JournalCode"] == "VE", brut["JournalCode"] == "AC"
    noms += [(n, "client") for n in libelle[vente].str.removeprefix("Fact ")]
    noms += [(n, "fournisseur") for n in libelle[achat].str.replace(r" (avoir|fact)$", "", regex=True)]

    # Les factures scannées : on lit les noms au passage, sans écrire de fichier
    lus = []
    def noter(colonne, type_nom):
        lus.extend((n, type_nom) for n in colonne)
        return pd.Series(["lu"] * len(colonne))  # même valeur partout : la lecture continue

    factures.unifier = noter
    factures.lire_dossier(factures.SCANS)
    noms += lus

    return [(str(a).strip(), t) for a, t in noms if isinstance(a, str) and a.strip()], references


def nom_officiel(ecritures):
    """L'écriture la plus fréquente, en préférant celles qui ne sont pas tout en majuscules."""
    compte = Counter(ecritures)
    return max(compte, key=lambda n: (not n.isupper(), compte[n], len(n)))


def generer(noms, references, decisions):
    lignes, a_valider = {}, []

    for (alias, type_nom), nom in decisions.items():  # 1. décisions humaines
        lignes[(alias, type_nom)] = nom

    par_type = defaultdict(list)
    for alias, type_nom in noms:
        par_type[type_nom].append(alias)

    for type_nom, ecritures in par_type.items():
        groupes = defaultdict(list)  # 2. même nom une fois normalisé
        for alias in ecritures:
            groupes[cle(alias)].append(alias)

        if type_nom == "produit":  # 3. code ou désignation de l'onglet « tarifs perso »
            ancres = {cle(ref): ref for ref in references}
            ancres.update({cle(designation): ref for ref, designation in references.items()})
        else:
            ancres = {k: nom_officiel(v) for k, v in groupes.items()}

        for k, membres in groupes.items():
            officiel = ancres.get(k)
            for alias in set(membres):
                if (alias, type_nom) in lignes:
                    continue
                if officiel:
                    lignes[(alias, type_nom)] = officiel
                else:  # 4. inconnu : reste seul, à faire valider
                    lignes[(alias, type_nom)] = alias
                    proche = max(ancres, key=lambda a: SequenceMatcher(None, k, a).ratio(), default=None)
                    score = SequenceMatcher(None, k, proche).ratio() if proche else 0
                    a_valider.append({"alias": alias, "type": type_nom,
                                      "suggestion": ancres[proche] if score >= SEUIL_SUGGESTION else "",
                                      "score": round(score, 2)})

    # Les petites variantes d'un même client ou fournisseur (« KPRO » / « KPRO Menuiseries »)
    # ne sont pas fusionnées : on les signale.
    for type_nom in ("client", "fournisseur"):
        officiels = sorted({n for (a, t), n in lignes.items() if t == type_nom})
        for i, a in enumerate(officiels):
            for b in officiels[i + 1:]:
                ka, kb = cle(a), cle(b)
                score = SequenceMatcher(None, ka, kb).ratio()
                if ka in kb or kb in ka or score >= SEUIL_SUGGESTION:
                    a_valider.append({"alias": a, "type": type_nom, "suggestion": b,
                                      "score": round(score, 2)})

    table = pd.DataFrame([{"alias": a, "type": t, "nom": n} for (a, t), n in lignes.items()])
    return table.sort_values(["type", "nom", "alias"]), pd.DataFrame(a_valider, columns=["alias", "type", "suggestion", "score"])


def lire_decisions():
    if not DECISIONS.exists():
        return {}
    table = pd.read_csv(DECISIONS, dtype=str).fillna("")
    return {(l.alias.strip(), l.type.strip()): l.nom.strip() for l in table.itertuples()}


def main():
    noms, references = collecter()
    table, a_valider = generer(noms, references, lire_decisions())
    table.to_csv(SORTIE, index=False, encoding="utf-8")
    A_VALIDER.parent.mkdir(parents=True, exist_ok=True)
    a_valider.to_csv(A_VALIDER, index=False, encoding="utf-8")
    print(f"correspondances.csv : {len(table)} écritures pour {table['nom'].nunique()} noms")
    if len(a_valider):
        print(f"{len(a_valider)} cas à valider dans {A_VALIDER.relative_to(RACINE)} :")
        print(a_valider.to_string(index=False))
        print("Pour trancher : ajouter « alias,type,nom » dans data/relations/decisions_noms.csv, puis relancer.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
