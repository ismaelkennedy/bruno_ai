"""Connections to the catalog databases and the Anthropic language model."""
import base64
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

import anthropic
import psycopg
import truststore
from dotenv import load_dotenv
from neo4j import GraphDatabase
from psycopg.rows import dict_row

# Vérifier les certificats avec le magasin du système (trousseau macOS, Windows, Linux).
# La vérification reste active : on fait seulement confiance aux mêmes autorités que
# le navigateur, ce qui marche aussi derrière un proxy d'entreprise ou d'école.
truststore.inject_into_ssl()

ROOT = Path(__file__).resolve().parents[3]
_DEMAND_TOOL = "extract_quote_request"


def _environment(name):
    load_dotenv(ROOT / ".env")
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} is missing from the project .env file")
    return value


def lire(requete, **parametres):
    """Run a read query against Neo4j and return rows as dictionaries.

    NEO4J_ACCES=https passe par l'API HTTPS de Neo4j (port 443) au lieu du protocole
    bolt (port 7687), souvent bloqué sur les réseaux d'entreprise ou d'école.
    """
    load_dotenv(ROOT / ".env")
    if os.getenv("NEO4J_ACCES", "bolt").lower() == "https":
        return _lire_https(requete, parametres)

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


def _lire_https(requete, parametres):
    """Même requête Cypher, envoyée à l'API HTTPS Query de Neo4j (v2)."""
    hote = re.sub(r"^[a-z0-9+]+://", "", _environment("NEO4J_URI")).split(":")[0].split("/")[0]
    base = os.getenv("NEO4J_DATABASE") or hote.split(".")[0]  # Aura : l'identifiant de l'instance
    identifiants = f"{_environment('NEO4J_USER')}:{_environment('NEO4J_PASSWORD')}"
    demande = urllib.request.Request(
        f"https://{hote}/db/{base}/query/v2",
        data=json.dumps({"statement": requete, "parameters": parametres}).encode(),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Basic " + base64.b64encode(identifiants.encode()).decode(),
        },
    )
    try:
        with urllib.request.urlopen(demande, timeout=30) as reponse:
            corps = json.load(reponse)
    except urllib.error.HTTPError as erreur:
        corps = json.loads(erreur.read() or b"{}")
        if not corps.get("errors"):
            raise RuntimeError(f"Neo4j HTTPS : erreur {erreur.code}") from erreur
    if corps.get("errors"):
        raise RuntimeError(f"Neo4j HTTPS : {corps['errors'][0].get('message')}")
    donnees = corps["data"]
    return [dict(zip(donnees["fields"], valeurs)) for valeurs in donnees["values"]]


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


def lire_clients():
    """Les clients connus de Bruno (table clients), pour reconnaître le client d'une note."""
    database_url = os.getenv("DATABASE_URL") or _environment("DATABASE_URL")
    with psycopg.connect(database_url, connect_timeout=15, prepare_threshold=None) as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute("SELECT id, nom FROM clients ORDER BY nom")
            return [dict(row) for row in cursor.fetchall()]


def lire_forfait_pose():
    """Le forfait de pose que Bruno facture le plus souvent sur ses devis (table devis_pdf)."""
    database_url = os.getenv("DATABASE_URL") or _environment("DATABASE_URL")
    requete = """
        SELECT pose_ht AS montant_ht, count(*) AS devis,
               (SELECT count(*) FROM devis_pdf WHERE pose_ht IS NOT NULL) AS sur
        FROM devis_pdf
        WHERE pose_ht IS NOT NULL
        GROUP BY pose_ht
        ORDER BY devis DESC, pose_ht
        LIMIT 1
    """
    with psycopg.connect(database_url, connect_timeout=15, prepare_threshold=None) as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(requete)
            ligne = cursor.fetchone()
    if not ligne:
        return None
    return {"montant_ht": float(ligne["montant_ht"]), "devis": ligne["devis"], "sur": ligne["sur"]}


def _schema_devis(codes):
    return {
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
    }


def _appeler_ollama(messages, schema=None):
    """Call Ollama on this machine; no prompt or file is sent to a hosted API."""
    load_dotenv(ROOT / ".env")
    model = _environment("OLLAMA_MODEL")
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    demande = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": False,
        # num_predict : un devis tient en quelques centaines de jetons ; au-delà, le modèle
        # boucle ou « réfléchit » : on s'arrête vite plutôt que d'attendre plusieurs minutes.
        "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 2048},
    }
    if schema is not None:
        demande["format"] = schema
    requete = urllib.request.Request(
        f"{base_url}/api/chat",
        data=json.dumps(demande, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(requete, timeout=180) as reponse:
            resultat = json.loads(reponse.read().decode("utf-8"))
    except urllib.error.HTTPError as erreur:
        raise RuntimeError(f"Ollama a répondu avec l'erreur HTTP {erreur.code}.") from erreur
    except (urllib.error.URLError, TimeoutError) as erreur:
        raise RuntimeError(
            "Ollama ne répond pas. Vérifiez qu'il est démarré et que le modèle est installé."
        ) from erreur
    except (UnicodeDecodeError, json.JSONDecodeError) as erreur:
        raise RuntimeError("Ollama a renvoyé une réponse illisible.") from erreur

    message = resultat.get("message", {})
    contenu = message.get("content")
    if not isinstance(contenu, str):
        raise RuntimeError("Ollama n'a pas renvoyé de texte.")
    if not contenu.strip() and message.get("thinking"):
        # Constaté avec qwen3-vl:4b : il « réfléchit » malgré think=false et n'écrit pas la réponse
        raise RuntimeError(
            f"Le modèle {model} a passé sa réponse à réfléchir au lieu de répondre. "
            "Utilisez un modèle sans mode réflexion (par exemple qwen2.5vl:7b) dans OLLAMA_MODEL."
        )
    if resultat.get("done_reason") == "length":
        raise RuntimeError(
            f"La réponse du modèle {model} a été coupée (trop longue) : relancez, "
            "ou utilisez un modèle plus fiable (par exemple qwen2.5vl:7b)."
        )
    return contenu


class _ReponseOllamaInvalide(RuntimeError):
    """Ollama n'a pas renvoyé un objet JSON exploitable."""


def _json_ollama(contenu):
    try:
        resultat = json.loads(contenu)
    except json.JSONDecodeError as erreur:
        raise _ReponseOllamaInvalide(
            "Ollama n'a pas renvoyé le résultat structuré attendu."
        ) from erreur
    if not isinstance(resultat, dict):
        raise _ReponseOllamaInvalide("Ollama n'a pas renvoyé un objet structuré.")
    return resultat


def _demander_json_ollama(messages, schema):
    try:
        return _json_ollama(_appeler_ollama(messages, schema=schema))
    except _ReponseOllamaInvalide:
        messages_relance = [
            {
                **messages[0],
                "content": (
                    messages[0]["content"]
                    + " Réponds uniquement par un objet JSON conforme au schéma, "
                    "sans texte ni balise Markdown."
                ),
            },
            *messages[1:],
        ]
    try:
        return _json_ollama(_appeler_ollama(messages_relance, schema=schema))
    except _ReponseOllamaInvalide as erreur:
        raise RuntimeError(
            "Ollama n'a pas produit de réponse JSON valide après une relance. "
            "Relisez la note puis réessayez."
        ) from erreur


def demander(note, catalogue):
    """Ask the configured local or hosted model to match a note to Bruno's products."""
    load_dotenv(ROOT / ".env")
    fournisseur = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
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
        "input_schema": _schema_devis(codes),
    }

    systeme = (
        "Tu aides à préparer un brouillon de devis de menuiserie. "
        "Tu n'inventes aucune référence, quantité, dimension ou information. "
        "Choisis uniquement les codes des produits fournis. "
        "Un même code produit ne doit apparaître qu'une seule fois dans les lignes : "
        "regroupe les quantités de ce produit. "
        "Utilise les quantités explicitement indiquées dans la note. Si elles se "
        "contredisent ou semblent répétées pour corriger, pose une question au lieu "
        "de les additionner. Si le produit ou sa répartition est incertain, pose "
        "une question au lieu de deviner. "
        "Si le produit est incertain ou une information manque, ajoute une "
        "question et ne devine pas. Si l'âge ou l'année de construction n'est pas "
        "mentionné, renvoie null pour l'âge du bâtiment. Ne calcule aucun prix ni taux de TVA. "
        "Réponds uniquement par l'objet JSON conforme au schéma fourni, sans texte "
        "ni balise Markdown."
    )
    message = (
        f"Note du commercial :\n{note}\n\n"
        "Produits disponibles :\n"
        f"{json.dumps(produits, ensure_ascii=False)}"
    )

    if fournisseur == "ollama":
        messages = [
            {"role": "system", "content": systeme},
            {"role": "user", "content": message},
        ]
        return _demander_json_ollama(messages, outil["input_schema"])
    if fournisseur != "anthropic":
        raise RuntimeError("LLM_PROVIDER doit être « ollama » ou « anthropic ».")

    client = anthropic.Anthropic(api_key=_environment("ANTHROPIC_API_KEY"))
    reponse = client.messages.create(
        model=_environment("ANTHROPIC_MODEL"),
        max_tokens=1200,
        system=systeme,
        tools=[outil],
        tool_choice={"type": "tool", "name": _DEMAND_TOOL},
        messages=[{"role": "user", "content": message}],
    )
    blocs = [
        bloc for bloc in reponse.content
        if bloc.type == "tool_use" and bloc.name == _DEMAND_TOOL
    ]
    if len(blocs) != 1:
        raise RuntimeError("Claude did not return the required structured result")
    return blocs[0].input


def lire_note_image(image):
    """Transcribe a photo of a note with the configured local vision model."""
    schema = {
        "type": "object",
        "properties": {"note": {"type": "string"}},
        "required": ["note"],
        "additionalProperties": False,
    }
    image_base64 = base64.b64encode(image).decode("ascii")
    contenu = _appeler_ollama(
        [
            {
                "role": "system",
                "content": (
                    "Tu transcris une note manuscrite de chantier en français. "
                    "Recopie fidèlement les mots, nombres, dimensions et abréviations. "
                    "N'ajoute rien et ne devine pas : marque [illisible] si nécessaire."
                ),
            },
            {
                "role": "user",
                "content": "Transcris le texte visible sur cette image.",
                "images": [image_base64],
            },
        ],
        schema=schema,
    )
    note = _json_ollama(contenu).get("note")
    if not isinstance(note, str) or not note.strip():
        raise ValueError("Aucun texte lisible n'a été trouvé sur la photo.")
    return note.strip()
