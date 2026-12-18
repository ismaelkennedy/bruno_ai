"""Connexion à la base Postgres et lecture des requêtes SQL de l'équipe.

L'adresse de la base est lue dans le fichier .env (DATABASE_URL), jamais écrite dans le code.
Les routes de lecture passent par `lire` : la base est ouverte en lecture seule,
une erreur de code ne peut donc rien modifier. Seul le pré-devis écrit, avec `ecrire`,
et uniquement dans ses propres tables (src/backend/sql/pre_devis.sql).
"""
import os
import re
from functools import cache
from pathlib import Path

from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# Racine du dépôt (où se trouve .env) : src/backend/app/db.py -> 3 dossiers plus haut
RACINE = Path(__file__).resolve().parents[3]
DOSSIER_SQL = Path(__file__).resolve().parents[1] / "sql"  # src/backend/sql

# Chaque requête des fichiers SQL commence par un titre numéroté : « -- 1. Taux de signature »
TITRE = re.compile(r"^-- (\d+)\. ", re.MULTILINE)

_pool: ConnectionPool | None = None


def ouvrir():
    """Ouvre les connexions à la base au démarrage de l'API."""
    global _pool
    load_dotenv(RACINE / ".env")
    adresse = os.getenv("DATABASE_URL")
    if not adresse:
        raise RuntimeError("DATABASE_URL est vide : remplissez le fichier .env")
    _pool = ConnectionPool(
        adresse,
        min_size=1,
        max_size=5,
        open=True,
        # prepare_threshold=None : nécessaire avec le « pooler » de Supabase
        kwargs={"prepare_threshold": None, "row_factory": dict_row, "connect_timeout": 15},
    )


def migrer():
    """Crée les tables du pré-devis si elles n'existent pas (sans toucher aux autres)."""
    with _pool.connection() as connexion:
        connexion.execute((DOSSIER_SQL / "pre_devis.sql").read_text(encoding="utf-8"))


def ecrire(fonction):
    """Exécute fonction(connexion) dans une transaction : tout est écrit, ou rien."""
    if _pool is None:
        raise RuntimeError("La base n'est pas ouverte")
    with _pool.connection() as connexion:
        with connexion.transaction():
            return fonction(connexion)


def fermer():
    """Ferme les connexions à l'arrêt de l'API."""
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def lire(requete, parametres=None):
    """Lance une requête en lecture seule et renvoie les lignes (une liste de dict)."""
    if _pool is None:
        raise RuntimeError("La base n'est pas ouverte")
    with _pool.connection() as connexion:
        connexion.execute("SET TRANSACTION READ ONLY")
        return connexion.execute(requete, parametres).fetchall()


@cache
def requetes(fichier):
    """Découpe un fichier SQL de l'équipe en requêtes numérotées : {1: "...", 2: "..."}.

    Les requêtes restent écrites dans src/backend/sql/ : on ne les recopie pas dans le code.
    """
    texte = (DOSSIER_SQL / fichier).read_text(encoding="utf-8")
    debuts = list(TITRE.finditer(texte))
    resultat = {}
    for i, debut in enumerate(debuts):
        fin = debuts[i + 1].start() if i + 1 < len(debuts) else len(texte)
        resultat[int(debut.group(1))] = texte[debut.start():fin].strip()
    return resultat
