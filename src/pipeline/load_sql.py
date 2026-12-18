"""Crée les tables et y range les CSV propres.

Lancer : python src/pipeline/load_sql.py [--referentiel-seul]
L'adresse de la base est lue dans le fichier .env (DATABASE_URL, sinon NEON_DATABASE_URL).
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

RACINE = Path(__file__).resolve().parents[2]
CSV = RACINE / "data" / "processed"
RELATIONS = RACINE / "data" / "relations"
SCHEMA = RACINE / "src" / "backend" / "sql" / "schema.sql"

# Chaque table avec la colonne qui identifie une ligne
CLES = {
    "clients": ["nom"],
    "categories": ["code"],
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

TABLES_REFERENTIEL = ("categories", "produits", "accords", "regles", "correspondances")
TABLES_HISTORIQUES = (
    "tarifs_perso",
    "devis",
    "devis_pdf",
    "devis_pdf_lignes",
    "poses",
    "ecritures_compta",
    "factures_fournisseurs",
    "factures_lignes",
)


def lire_csv(nom, dossier=CSV):
    """Lit un CSV ; une case vide devient None (inconnu)."""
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

    sources = {"categories": RELATIONS, "correspondances": CSV.parent}
    tables_a_lire = list(TABLES_REFERENTIEL)
    if inclure_historique:
        tables_a_lire.extend(TABLES_HISTORIQUES)
    tableaux = {
        table: lire_csv(table, sources.get(table, CSV))
        for table in tables_a_lire
    }

    if "devis" in tableaux:
        tableaux["devis"] = tableaux["devis"].rename(columns={"date": "date_devis"})

    attendus = {}
    for table in TABLES_REFERENTIEL:
        ranger(connexion, table, tableaux[table])
        attendus[table] = len(tableaux[table])

    liens_regles = lire_csv("liens_regles", RELATIONS)
    ranger_liens_regles(connexion, liens_regles)
    attendus["liens_regles"] = len(liens_regles)
    if not inclure_historique:
        return attendus

    noms_clients = set()
    for table in TABLES_HISTORIQUES:
        if "client" in tableaux[table]:
            noms_clients.update(
                nom.strip()
                for nom in tableaux[table]["client"].dropna()
                if isinstance(nom, str) and nom.strip()
            )
    clients = pd.DataFrame({"nom": sorted(noms_clients)})
    ranger(connexion, "clients", clients)
    attendus["clients"] = len(clients)

    identifiants = dict(connexion.execute("SELECT nom, id FROM clients").fetchall())
    for table in TABLES_HISTORIQUES:
        tableau = tableaux[table]
        if "client" in tableau:
            noms = tableau.pop("client").map(
                lambda nom: nom.strip() if isinstance(nom, str) else nom
            ).replace("", None)
            absents = set(noms.dropna()) - set(identifiants)
            if absents:
                raise ValueError(f"{table} : clients inconnus : {', '.join(sorted(absents))}")
            client_ids = noms.map(identifiants).astype(object)
            client_ids.loc[noms.isna()] = None
            tableau["client_id"] = client_ids
        ranger(connexion, table, tableau)
        attendus[table] = len(tableau)
    return attendus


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
        help="charge uniquement les référentiels et les correspondances",
    )
    args = parser.parse_args()

    load_dotenv(RACINE / ".env")
    adresse = os.getenv("DATABASE_URL") or os.getenv("NEON_DATABASE_URL")
    if not adresse:
        sys.exit("DATABASE_URL est vide : remplissez le fichier .env")
    # Si une étape échoue, rien n'est enregistré dans la base
    with psycopg.connect(adresse, connect_timeout=15, prepare_threshold=None) as connexion:
        attendu = charger(connexion, inclure_historique=not args.referentiel_seul)
        verifier(connexion, attendu)
    print("La base est remplie.")


if __name__ == "__main__":
    main()
