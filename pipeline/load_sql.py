"""Crée les tables et y range les CSV propres.

Lancer : python pipeline/load_sql.py [--referentiel-seul]
L'adresse de la base est lue dans le fichier .env (DATABASE_URL).
On peut relancer le script : une ligne déjà présente est mise à jour.
"""
import argparse
import os
import sys
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv
from psycopg import sql

RACINE = Path(__file__).resolve().parent.parent
CSV = RACINE / "data" / "processed"
RELATIONS = RACINE / "data" / "relations"
SCHEMA = RACINE / "backend" / "sql" / "schema.sql"

# Chaque table avec la colonne qui identifie une ligne
CLES = {
    "clients": "nom",
    "categories": "code",
    "produits": "ref",
    "accords": "fournisseur",
    "regles": "code",
    "devis": "numero",
}


def lire_csv(nom, dossier=CSV):
    """Lit un CSV ; une case vide devient None (inconnu)."""
    tableau = pd.read_csv(dossier / f"{nom}.csv").astype(object)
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


def ranger_liens_regles(connexion, tableau):
    """Remplace les liens par la version complète de la source CSV."""
    with connexion.cursor() as curseur:
        curseur.execute("DELETE FROM liens_regles")
        curseur.executemany(
            """
            INSERT INTO liens_regles (code_regle, type_cible, cible_code)
            VALUES (%s, %s, %s)
            """,
            list(tableau.itertuples(index=False, name=None)),
        )


def charger(connexion, inclure_historique=True):
    """Crée les tables, charge le référentiel et éventuellement l'historique."""
    connexion.execute(SCHEMA.read_text(encoding="utf-8"))

    tableaux = {
        "categories": lire_csv("categories", RELATIONS),
        "produits": lire_csv("produits"),
        "accords": lire_csv("accords"),
        "regles": lire_csv("regles"),
    }
    for table, tableau in tableaux.items():
        ranger(connexion, table, tableau)

    liens_regles = lire_csv("liens_regles", RELATIONS)
    ranger_liens_regles(connexion, liens_regles)

    attendu = {table: len(tableau) for table, tableau in tableaux.items()}
    attendu["liens_regles"] = len(liens_regles)
    if not inclure_historique:
        return attendu

    devis = lire_csv("devis").rename(columns={"date": "date_devis"})
    clients = pd.DataFrame({"nom": sorted(devis["client"].unique())})
    ranger(connexion, "clients", clients)

    # Dans devis, le nom du client est remplacé par son identifiant
    identifiants = dict(connexion.execute("SELECT nom, id FROM clients").fetchall())
    devis["client_id"] = devis.pop("client").map(identifiants)
    ranger(connexion, "devis", devis)
    attendu["clients"] = len(clients)
    attendu["devis"] = len(devis)
    return attendu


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
    parser = argparse.ArgumentParser(description="Charge les données nettoyées dans PostgreSQL.")
    parser.add_argument(
        "--referentiel-seul",
        action="store_true",
        help="charge uniquement les produits, règles et accords fournisseurs",
    )
    args = parser.parse_args()

    load_dotenv(RACINE / ".env")
    adresse = os.getenv("NEON_DATABASE_URL")
    if not adresse:
        sys.exit("NEON_DATABASE_URL est vide : remplissez le fichier .env")
    # Si une étape échoue, rien n'est enregistré dans la base
    with psycopg.connect(adresse, connect_timeout=15, prepare_threshold=None) as connexion:
        attendu = charger(connexion, inclure_historique=not args.referentiel_seul)
        verifier(connexion, attendu)
    print("La base est remplie.")


if __name__ == "__main__":
    main()
