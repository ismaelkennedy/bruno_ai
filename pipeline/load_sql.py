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

# Chaque table avec la colonne qui identifie une ligne
CLES = {"clients": "nom", "produits": "ref", "accords": "fournisseur",
        "regles": "code", "devis": "numero"}


def lire_csv(nom):
    """Lit un CSV ; une case vide devient None (inconnu)."""
    tableau = pd.read_csv(CSV / f"{nom}.csv").astype(object)
    return tableau.where(tableau.notna(), None)


def ranger(connexion, table, tableau):
    """Ajoute les lignes, ou les met à jour si elles existent déjà."""
    cle = CLES[table]
    colonnes = list(tableau.columns)
    requete = sql.SQL(
        "INSERT INTO {table} ({colonnes}) VALUES ({valeurs}) "
        "ON CONFLICT ({cle}) DO UPDATE SET {maj}"
    ).format(
        table=sql.Identifier(table),
        colonnes=sql.SQL(", ").join(map(sql.Identifier, colonnes)),
        valeurs=sql.SQL(", ").join(sql.Placeholder() * len(colonnes)),
        cle=sql.Identifier(cle),
        maj=sql.SQL(", ").join(
            sql.SQL("{0} = EXCLUDED.{0}").format(sql.Identifier(c)) for c in colonnes),
    )
    with connexion.cursor() as curseur:
        curseur.executemany(requete, list(tableau.itertuples(index=False, name=None)))


def charger(connexion):
    """Crée les tables, les remplit et renvoie le nombre de lignes attendu."""
    connexion.execute(SCHEMA.read_text(encoding="utf-8"))

    devis = lire_csv("devis").rename(columns={"date": "date_devis"})
    tableaux = {nom: lire_csv(nom) for nom in ("produits", "accords", "regles")}
    tableaux["clients"] = pd.DataFrame({"nom": sorted(devis["client"].unique())})
    for table, tableau in tableaux.items():
        ranger(connexion, table, tableau)

    # Dans devis, le nom du client est remplacé par son identifiant
    identifiants = dict(connexion.execute("SELECT nom, id FROM clients").fetchall())
    devis["client_id"] = devis.pop("client").map(identifiants)
    ranger(connexion, "devis", devis)
    tableaux["devis"] = devis
    return {table: len(tableau) for table, tableau in tableaux.items()}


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
