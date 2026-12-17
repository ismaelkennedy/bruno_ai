"""Connections to the catalog databases and the Anthropic language model."""
import json
import os
from pathlib import Path

import anthropic
import psycopg
from dotenv import load_dotenv
from neo4j import GraphDatabase
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[3]
_DEMAND_TOOL = "extract_quote_request"


def _environment(name):
    load_dotenv(ROOT / ".env")
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} is missing from the project .env file")
    return value


def lire(requete, **parametres):
    """Run a read query against Neo4j and return rows as dictionaries."""
    uri = _environment("NEO4J_URI")
    user = _environment("NEO4J_USER")
    password = _environment("NEO4J_PASSWORD")

    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        driver.verify_connectivity()
        with driver.session() as session:
            return [
                record.data()
                for record in session.run(requete, **parametres)
            ]


def lire_tarifs():
    """Read Bruno's own prices from PostgreSQL, not catalog reference prices."""
    database_url = os.getenv("DATABASE_URL") or os.getenv("NEON_DATABASE_URL")
    if not database_url:
        load_dotenv(ROOT / ".env")
        database_url = os.getenv("DATABASE_URL") or os.getenv("NEON_DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is missing from the project .env file")

    requete = """
        SELECT produit, designation, prix_vente_ht, prix_approximatif,
               fournisseur, mise_a_jour, a_verifier,
               ref_referentiel, lien_referentiel
        FROM tarifs_perso
        ORDER BY produit
    """
    with psycopg.connect(database_url, connect_timeout=15, prepare_threshold=None) as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(requete)
            return [dict(row) for row in cursor.fetchall()]


def demander(note, catalogue):
    """Ask Claude to match a note to Bruno's tariff product codes."""
    api_key = _environment("ANTHROPIC_API_KEY")
    model = _environment("ANTHROPIC_MODEL")
    produits = [
        {"code": produit["produit"], "designation": produit["designation"]}
        for produit in catalogue
    ]
    codes = [produit["code"] for produit in produits]
    if not codes:
        raise ValueError("The personal price list contains no products")

    outil = {
        "name": _DEMAND_TOOL,
        "description": "Extract a quote request using only the supplied products.",
        "input_schema": {
            "type": "object",
            "properties": {
                "age_batiment_annees": {
                    "anyOf": [
                        {"type": "integer", "minimum": 0},
                        {"type": "null"},
                    ]
                },
                "usage": {
                    "type": "string",
                    "enum": ["logement", "local", "inconnu"],
                },
                "lignes": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "produit": {"type": "string", "enum": codes},
                            "quantite": {"type": "integer", "minimum": 1},
                        },
                        "required": ["produit", "quantite"],
                        "additionalProperties": False,
                    },
                },
                "questions": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
            "required": [
                "age_batiment_annees",
                "usage",
                "lignes",
                "questions",
            ],
            "additionalProperties": False,
        },
    }

    client = anthropic.Anthropic(api_key=api_key)
    reponse = client.messages.create(
        model=model,
        max_tokens=1200,
        system=(
            "Tu aides à préparer un brouillon de devis de menuiserie. "
            "Tu n'inventes aucune référence, quantité, dimension ou information. "
            "Choisis uniquement les codes des produits fournis. "
            "Si le produit est incertain ou une information manque, ajoute une "
            "question et ne devine pas. Ne calcule aucun prix ni taux de TVA."
        ),
        tools=[outil],
        tool_choice={"type": "tool", "name": _DEMAND_TOOL},
        messages=[
            {
                "role": "user",
                "content": (
                    f"Note du commercial :\n{note}\n\n"
                    "Produits disponibles :\n"
                    f"{json.dumps(produits, ensure_ascii=False)}"
                ),
            }
        ],
    )
    blocs = [
        bloc for bloc in reponse.content
        if bloc.type == "tool_use" and bloc.name == _DEMAND_TOOL
    ]
    if len(blocs) != 1:
        raise RuntimeError("Claude did not return the required structured result")
    return blocs[0].input
