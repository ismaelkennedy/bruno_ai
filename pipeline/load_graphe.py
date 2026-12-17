"""Copie le référentiel PostgreSQL dans Neo4j sous forme de graphe."""
import argparse
import os
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from neo4j import GraphDatabase
from psycopg.rows import dict_row

RACINE = Path(__file__).resolve().parent.parent

CONTRAINTES_UNIQUES = (
    "CREATE CONSTRAINT produit_ref IF NOT EXISTS "
    "FOR (n:Produit) REQUIRE n.ref IS UNIQUE",
    "CREATE CONSTRAINT categorie_code IF NOT EXISTS "
    "FOR (n:Categorie) REQUIRE n.code IS UNIQUE",
    "CREATE CONSTRAINT categorie_nom IF NOT EXISTS "
    "FOR (n:Categorie) REQUIRE n.nom IS UNIQUE",
    "CREATE CONSTRAINT fournisseur_nom IF NOT EXISTS "
    "FOR (n:Fournisseur) REQUIRE n.nom IS UNIQUE",
    "CREATE CONSTRAINT accord_fournisseur IF NOT EXISTS "
    "FOR (n:Accord) REQUIRE n.fournisseur IS UNIQUE",
    "CREATE CONSTRAINT regle_code IF NOT EXISTS "
    "FOR (n:Regle) REQUIRE n.code IS UNIQUE",
    "CREATE CONSTRAINT contexte_tva_code IF NOT EXISTS "
    "FOR (n:ContexteTVA) REQUIRE n.code IS UNIQUE",
    "CREATE CONSTRAINT contrainte_chantier_code IF NOT EXISTS "
    "FOR (n:ContrainteChantier) REQUIRE n.code IS UNIQUE",
)


def lire_table(connexion, table):
    with connexion.cursor(row_factory=dict_row) as curseur:
        curseur.execute(f"SELECT * FROM {table}")
        return [dict(ligne) for ligne in curseur.fetchall()]


def valeur_neo4j(valeur):
    if isinstance(valeur, Decimal):
        return float(valeur)
    if isinstance(valeur, (date, datetime)):
        return valeur.isoformat()
    return valeur


def preparer_lignes(lignes):
    return [
        {cle: valeur_neo4j(valeur) for cle, valeur in ligne.items()}
        for ligne in lignes
    ]


def verifier_correspondances(produits, regles, categories, liens_regles):
    codes_categories = {categorie["code"] for categorie in categories}
    noms_categories = {categorie["nom"] for categorie in categories}
    codes_regles = {regle["code"] for regle in regles}

    categories_manquantes = {
        produit["categorie"] for produit in produits
    } - noms_categories
    if categories_manquantes:
        raise ValueError(
            "Catégories de produits sans identifiant : "
            + ", ".join(sorted(categories_manquantes))
        )

    regles_sans_lien = codes_regles - {
        lien["code_regle"] for lien in liens_regles
    }
    if regles_sans_lien:
        raise ValueError(
            "Règles sans lien défini dans PostgreSQL : "
            + ", ".join(sorted(regles_sans_lien))
        )

    for lien in liens_regles:
        if lien["code_regle"] not in codes_regles:
            raise ValueError(
                f"Règle inconnue dans un lien : {lien['code_regle']}"
            )
        if lien["type_cible"] not in {
            "categorie", "contexte_tva", "contrainte_chantier"
        }:
            raise ValueError(f"Type de cible inconnu : {lien['type_cible']}")
        if (
            lien["type_cible"] == "categorie"
            and lien["cible_code"] not in codes_categories
        ):
            raise ValueError(
                f"Catégorie inconnue dans un lien : {lien['cible_code']}"
            )


def transferer(tx, produits, accords, regles, categories, liens_regles):
    resultat = {}

    tx.run(
        """
        UNWIND $lignes AS ligne
        OPTIONAL MATCH (ancienne:Categorie {nom: ligne.nom})
        FOREACH (n IN CASE WHEN ancienne IS NULL THEN [] ELSE [ancienne] END |
            SET n.code = ligne.code
        )
        """,
        lignes=categories,
    ).consume()

    tx.run(
        """
        UNWIND $lignes AS ligne
        MERGE (c:Categorie {code: ligne.code})
        SET c.nom = ligne.nom
        """,
        lignes=categories,
    ).consume()

    resultat["produits"] = tx.run(
        """
        UNWIND $lignes AS ligne
        MERGE (p:Produit {ref: ligne.ref})
        SET p.nom = ligne.designation,
            p.dimensions = ligne.dimensions,
            p.prix_achat_ht = ligne.prix_achat_ht,
            p.prix_vente_ht = ligne.prix_vente_ht,
            p.coef_marge = ligne.coef_marge,
            p.temps_pose_h = ligne.temps_pose_h,
            p.taux_horaire_ht = ligne.taux_horaire_ht,
            p.valeur_thermique = ligne.coef_thermique,
            p.mesure_thermique = CASE
                WHEN ligne.categorie CONTAINS 'Volets' THEN 'Delta R'
                WHEN ligne.categorie CONTAINS 'Porte' THEN 'Ud'
                WHEN ligne.categorie CONTAINS 'Fenêtres'
                  OR ligne.categorie CONTAINS 'Baies' THEN 'Uw'
                ELSE null
            END,
            p.source = ligne.source
        MATCH (c:Categorie {code: ligne.categorie_code})
        MERGE (p)-[:APPARTIENT_A]->(c)
        MERGE (f:Fournisseur {nom: ligne.fournisseur})
        MERGE (p)-[:FOURNI_PAR]->(f)
        RETURN count(p) AS nombre
        """,
        lignes=produits,
    ).single()["nombre"]

    resultat["accords"] = tx.run(
        """
        UNWIND $lignes AS ligne
        MERGE (f:Fournisseur {nom: ligne.fournisseur})
        MERGE (a:Accord {fournisseur: ligne.fournisseur})
        SET a.actif = ligne.actif,
            a.remise_pct = ligne.remise_pct,
            a.date_fin = ligne.date_fin,
            a.note = ligne.note
        MERGE (f)-[:A_UN_ACCORD]->(a)
        RETURN count(a) AS nombre
        """,
        lignes=accords,
    ).single()["nombre"]

    resultat["regles"] = tx.run(
        """
        UNWIND $lignes AS ligne
        MERGE (r:Regle {code: ligne.code})
        SET r.type_regle = ligne.type_regle,
            r.categorie_source = ligne.categorie,
            r.condition = ligne.condition,
            r.seuil_operateur = ligne.seuil_operateur,
            r.seuil_valeur = ligne.seuil_valeur,
            r.taux_tva = CASE
                WHEN ligne.type_regle = 'tva' THEN ligne.taux_tva
                ELSE null
            END,
            r.majoration_pose_pct = CASE
                WHEN ligne.type_regle = 'majoration'
                    THEN ligne.majoration_pose_pct
                ELSE null
            END,
            r.mention_devis = ligne.mention_devis,
            r.source = ligne.source
        RETURN count(r) AS nombre
        """,
        lignes=regles,
    ).single()["nombre"]

    tx.run(
        """
        UNWIND $liens AS lien
        WITH lien WHERE lien.type_cible = 'categorie'
        MATCH (r:Regle {code: lien.code_regle})
        MATCH (c:Categorie {code: lien.cible_code})
        MERGE (r)-[:S_APPLIQUE_A]->(c)
        """,
        liens=liens_regles,
    ).consume()

    tx.run(
        """
        UNWIND $liens AS lien
        WITH lien WHERE lien.type_cible = 'contexte_tva'
        MATCH (r:Regle {code: lien.code_regle})
        MERGE (c:ContexteTVA {code: lien.cible_code})
        MERGE (r)-[:S_APPLIQUE_DANS]->(c)
        """,
        liens=liens_regles,
    ).consume()

    tx.run(
        """
        UNWIND $liens AS lien
        WITH lien WHERE lien.type_cible = 'contrainte_chantier'
        MATCH (r:Regle {code: lien.code_regle})
        MERGE (c:ContrainteChantier {code: lien.cible_code})
        SET c.nom = r.categorie_source,
            c.condition = r.condition,
            c.majoration_pose_pct = r.majoration_pose_pct
        MERGE (r)-[:SE_DECLENCHE_SI]->(c)
        """,
        liens=liens_regles,
    ).consume()

    return resultat


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="lit PostgreSQL et valide les liens sans écrire dans Neo4j",
    )
    args = parser.parse_args()

    load_dotenv(RACINE / ".env")
    database_url = os.getenv("DATABASE_URL") or os.getenv("NEON_DATABASE_URL")
    neo4j_uri = os.getenv("NEO4J_URI")
    neo4j_user = os.getenv("NEO4J_USER")
    neo4j_password = os.getenv("NEO4J_PASSWORD")

    if not database_url:
        raise RuntimeError("DATABASE_URL ou NEON_DATABASE_URL est absent du fichier .env")
    if not args.dry_run and not all((neo4j_uri, neo4j_user, neo4j_password)):
        raise RuntimeError("NEO4J_URI, NEO4J_USER et NEO4J_PASSWORD sont requis")

    with psycopg.connect(database_url) as connexion:
        produits = preparer_lignes(lire_table(connexion, "produits"))
        accords = preparer_lignes(lire_table(connexion, "accords"))
        regles = preparer_lignes(lire_table(connexion, "regles"))
        categories = preparer_lignes(lire_table(connexion, "categories"))
        liens_regles = preparer_lignes(lire_table(connexion, "liens_regles"))

    codes_categories = {categorie["nom"]: categorie["code"] for categorie in categories}
    for produit in produits:
        produit["categorie_code"] = codes_categories.get(produit["categorie"])

    verifier_correspondances(produits, regles, categories, liens_regles)

    print(
        "Référentiel prêt : "
        f"{len(produits)} produits, {len(regles)} règles, {len(accords)} accords."
    )
    if args.dry_run:
        print("Simulation terminée : aucune écriture dans Neo4j.")
        return

    with GraphDatabase.driver(
        neo4j_uri,
        auth=(neo4j_user, neo4j_password),
    ) as driver:
        driver.verify_connectivity()
        with driver.session() as session:
            for contrainte in CONTRAINTES_UNIQUES:
                session.run(contrainte).consume()
            comptes = session.execute_write(
                transferer, produits, accords, regles, categories, liens_regles
            )

    print("Graphe chargé dans Neo4j :")
    for nom, nombre in comptes.items():
        print(f"{nom} : {nombre} nœuds")


if __name__ == "__main__":
    main()