"""Crée les tables et y range les CSV propres.

Lancer : python pipeline/load_sql.py
L'adresse de la base est lue dans le fichier .env (DATABASE_URL).
On peut relancer le script : une ligne déjà présente est mise à jour.
"""
import os
import sys
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv
from psycopg import sql

RACINE = Path(__file__).resolve().parent.parent
CSV = RACINE / "data" / "processed"
SCHEMA = RACINE / "backend" / "sql" / "schema.sql"

# Chaque table avec la ou les colonnes qui identifient une ligne.
# L'ordre compte : une table vient après celles dont elle dépend.
CLES = {
    "clients": ["nom"],
    "produits": ["ref"],
    "accords": ["fournisseur"],
    "regles": ["code"],
    "correspondances": ["alias", "type"],
    "tarifs_perso": ["produit"],
    "devis": ["numero"],
    "devis_pdf": ["fichier"],
    "devis_pdf_lignes": ["fichier", "ligne"],
    "poses": ["id"],
    "ecritures_compta": ["piece_ref"],
    "factures_fournisseurs": ["numero"],
    "factures_lignes": ["numero", "ligne"],
}


def lire_csv(nom):
    """Lit un CSV ; une case vide devient None (inconnu)."""
    dossier = CSV.parent if nom == "correspondances" else CSV
    tableau = pd.read_csv(dossier / f"{nom}.csv", dtype={"compte": str}).astype(object)
    return tableau.where(tableau.notna(), None)


def ranger(connexion, table, tableau):
    """Ajoute les lignes, ou les met à jour si elles existent déjà."""
    colonnes = list(tableau.columns)
    requete = sql.SQL(
        "INSERT INTO {table} ({colonnes}) VALUES ({valeurs}) "
        "ON CONFLICT ({cles}) DO UPDATE SET {maj}"
    ).format(
        table=sql.Identifier(table),
        colonnes=sql.SQL(", ").join(map(sql.Identifier, colonnes)),
        valeurs=sql.SQL(", ").join(sql.Placeholder() * len(colonnes)),
        cles=sql.SQL(", ").join(map(sql.Identifier, CLES[table])),
        maj=sql.SQL(", ").join(
            sql.SQL("{0} = EXCLUDED.{0}").format(sql.Identifier(c)) for c in colonnes),
    )
    with connexion.cursor() as curseur:
        curseur.executemany(requete, list(tableau.itertuples(index=False, name=None)))


def charger(connexion):
    """Crée les tables, les remplit et renvoie le nombre de lignes attendu."""
    connexion.execute(SCHEMA.read_text(encoding="utf-8"))

    tableaux = {nom: lire_csv(nom) for nom in CLES if nom != "clients"}
    tableaux["devis"] = tableaux["devis"].rename(columns={"date": "date_devis"})
    tableaux["clients"] = pd.DataFrame({"nom": sorted(tableaux["devis"]["client"].unique())})
    ranger(connexion, "clients", tableaux["clients"])
    identifiants = dict(connexion.execute("SELECT nom, id FROM clients").fetchall())

    for table in list(CLES)[1:]:
        tableau = tableaux[table]
        if "client" in tableau:  # le nom du client est remplacé par son identifiant
            noms = tableau.pop("client")
            absents = set(noms.dropna()) - set(identifiants)
            if absents:
                raise ValueError(f"{table} : clients inconnus : {absents}")
            tableau["client_id"] = [identifiants.get(nom) for nom in noms]
            tableau["client_id"] = tableau["client_id"].astype(object).where(noms.notna(), None)
        ranger(connexion, table, tableau)
    return {table: len(tableaux[table]) for table in CLES}


def verifier(connexion, attendu):
    """Compare le nombre de lignes de la base avec celui des CSV."""
    for table, nombre in attendu.items():
        trouve = connexion.execute(
            sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))
        ).fetchone()[0]
        if trouve != nombre:
            raise ValueError(f"{table} : {trouve} lignes dans la base, {nombre} attendues")
        print(f"{table} : {trouve} lignes")


def main():
    load_dotenv(RACINE / ".env")
    adresse = os.getenv("DATABASE_URL")
    if not adresse:
        sys.exit("DATABASE_URL est vide : remplissez le fichier .env")
    # Si une étape échoue, rien n'est enregistré dans la base
    with psycopg.connect(adresse, connect_timeout=15, prepare_threshold=None) as connexion:
        attendu = charger(connexion)
        verifier(connexion, attendu)
    print("La base est remplie.")


if __name__ == "__main__":
    main()
