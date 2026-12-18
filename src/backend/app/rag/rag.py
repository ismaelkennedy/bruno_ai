"""Connexions aux bases (PostgreSQL, Neo4j) et au modèle de langage.

Le modèle est choisi automatiquement (LLM_PROVIDER=auto, le défaut) :
- Ollama s'il répond sur la machine avec le modèle installé : en local, rien ne sort du poste ;
- sinon Groq (offre gratuite) si GROQ_API_KEY est renseignée : c'est le cas en ligne (Render),
  où Ollama ne peut pas tourner.
LLM_PROVIDER=ollama, groq ou anthropic force un choix.
"""
import base64
import json
import logging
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

# Racine du dépôt (où se trouve .env) : src/backend/app/rag/rag.py -> 4 dossiers plus haut
ROOT = Path(__file__).resolve().parents[4]
_DEMAND_TOOL = "extract_quote_request"
FOURNISSEURS = ("ollama", "groq", "anthropic")
GROQ_URL = "https://api.groq.com/openai/v1"
GROQ_MODELE = "openai/gpt-oss-120b"
GROQ_MODELE_VISION = "qwen/qwen3.8-27b"
GROQ_MODELE_AUDIO = "whisper-large-v3"
# Modèles de secours : chacun a son propre quota gratuit, utilisé quand le principal est épuisé
GROQ_SECOURS = {GROQ_MODELE: "openai/gpt-oss-20b", GROQ_MODELE_AUDIO: "whisper-large-v3-turbo"}
logger = logging.getLogger(__name__)


def _environment(name):
    load_dotenv(ROOT / ".env")
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} manque dans le fichier .env du projet")
    return value


def _ollama_disponible():
    """Ollama répond-il ici avec le modèle configuré ? Réponse en moins de 2 secondes."""
    modele = os.getenv("OLLAMA_MODEL")
    if not modele:
        return False
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    try:
        with urllib.request.urlopen(f"{base_url}/api/tags", timeout=2) as reponse:
            modeles = json.loads(reponse.read().decode("utf-8")).get("models", [])
    except (OSError, ValueError, AttributeError):
        return False
    return any(isinstance(m, dict) and modele in (m.get("name"), m.get("model")) for m in modeles)


def fournisseur():
    """Le modèle à utiliser : celui imposé par LLM_PROVIDER, sinon Ollama si possible, sinon Groq."""
    load_dotenv(ROOT / ".env")
    choix = (os.getenv("LLM_PROVIDER") or "auto").strip().lower()
    if choix in FOURNISSEURS:
        return choix
    if choix != "auto":
        raise RuntimeError("LLM_PROVIDER doit être « auto », « ollama », « groq » ou « anthropic ».")
    if _ollama_disponible():
        return "ollama"
    if os.getenv("GROQ_API_KEY"):
        return "groq"
    return "ollama"  # ni l'un ni l'autre : le message d'erreur d'Ollama dira quoi faire


def lire(requete, **parametres):
    """Lance une requête de lecture sur Neo4j et renvoie les lignes sous forme de dictionnaires.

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
    """Lit les prix de Bruno dans PostgreSQL (ses tarifs, pas les prix de référence du catalogue)."""
    database_url = os.getenv("DATABASE_URL") or os.getenv("NEON_DATABASE_URL")
    if not database_url:
        load_dotenv(ROOT / ".env")
        database_url = os.getenv("DATABASE_URL") or os.getenv("NEON_DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL manque dans le fichier .env du projet")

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
    """Appelle Ollama sur cette machine : aucun texte ni fichier ne part sur une API en ligne."""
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
        # Avec un relais Groq possible, on n'attend pas 3 minutes un Ollama trop lent
        with urllib.request.urlopen(requete, timeout=60 if _relais_groq_possible() else 180) as reponse:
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


def _messages_groq(messages):
    """Format Ollama (images à part) vers le format OpenAI de Groq (images dans le contenu)."""
    convertis = []
    for message in messages:
        images = message.get("images")
        if not images:
            convertis.append({"role": message["role"], "content": message["content"]})
            continue
        parties = [{"type": "text", "text": message["content"]}]
        for image in images:
            # Le début du base64 trahit le format : iVBOR = PNG, UklGR = WEBP, sinon JPEG
            type_mime = ("image/png" if image.startswith("iVBOR")
                         else "image/webp" if image.startswith("UklGR") else "image/jpeg")
            parties.append({"type": "image_url", "image_url": {"url": f"data:{type_mime};base64,{image}"}})
        convertis.append({"role": message["role"], "content": parties})
    return convertis


class _LimiteGroq(RuntimeError):
    """Le quota gratuit du modèle Groq demandé est épuisé (HTTP 429)."""


def _relais_groq_possible():
    """En mode automatique, Groq peut remplacer un Ollama en panne si une clé est renseignée."""
    load_dotenv(ROOT / ".env")
    return (os.getenv("LLM_PROVIDER") or "auto").strip().lower() == "auto" and bool(os.getenv("GROQ_API_KEY"))


def _avec_secours(appel, modele):
    """Appelle Groq avec le modèle demandé ; si son quota est épuisé, avec son modèle de secours."""
    try:
        return appel(modele)
    except _LimiteGroq:
        secours = GROQ_SECOURS.get(modele)
        if not secours:
            raise
        logger.warning("Quota Groq épuisé pour %s : bascule sur %s", modele, secours)
        try:
            return appel(secours)
        except _LimiteGroq as erreur:
            raise _LimiteGroq(
                "Limite gratuite de Groq atteinte sur les deux modèles : réessayez dans une minute "
                "(ou demain si le quota du jour est épuisé)."
            ) from erreur


def _requete_groq(chemin, donnees, type_contenu):
    """Envoie une requête à l'API Groq et renvoie la réponse JSON, avec des erreurs lisibles."""
    requete = urllib.request.Request(
        f"{GROQ_URL}/{chemin}",
        data=donnees,
        headers={
            "Authorization": f"Bearer {_environment('GROQ_API_KEY')}",
            "Content-Type": type_contenu,
            "User-Agent": "bruno-ai/1.0",  # l'agent Python par défaut est refusé par certains pare-feu
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(requete, timeout=120) as reponse:
            return json.loads(reponse.read().decode("utf-8"))
    except urllib.error.HTTPError as erreur:
        try:
            detail = json.loads(erreur.read() or b"{}").get("error", {})
        except ValueError:
            detail = {}
        if detail.get("code") == "json_validate_failed":
            raise _ReponseOllamaInvalide("Groq n'a pas produit le JSON attendu.") from erreur
        if erreur.code == 401:
            message = "La clé GROQ_API_KEY est refusée par Groq : vérifiez-la."
        elif erreur.code == 429:
            raise _LimiteGroq("Limite gratuite de Groq atteinte : réessayez dans une minute.") from erreur
        else:
            message = f"Groq a répondu avec l'erreur HTTP {erreur.code} : {detail.get('message', '')}".strip()
        raise RuntimeError(message) from erreur
    except (urllib.error.URLError, TimeoutError) as erreur:
        raise RuntimeError("Groq ne répond pas. Vérifiez la connexion internet du serveur.") from erreur
    except (UnicodeDecodeError, json.JSONDecodeError) as erreur:
        raise RuntimeError("Groq a renvoyé une réponse illisible.") from erreur


def _appeler_groq(messages, schema=None):
    """Même demande qu'à Ollama, envoyée au modèle hébergé gratuit de Groq (version en ligne)."""
    load_dotenv(ROOT / ".env")
    vision = any(message.get("images") for message in messages)
    modele = (os.getenv("GROQ_MODELE_VISION") or GROQ_MODELE_VISION) if vision \
        else (os.getenv("GROQ_MODEL") or GROQ_MODELE)
    return _avec_secours(lambda m: _appeler_groq_modele(messages, schema, m, vision), modele)


def _appeler_groq_modele(messages, schema, modele, vision):
    demande = {
        "model": modele,
        "messages": _messages_groq(messages),
        "temperature": 0,
        "max_completion_tokens": 2048,
    }
    if modele.startswith("openai/gpt-oss"):
        # gpt-oss réfléchit avant de répondre : peu suffit pour lire une note, et on ne garde que la réponse
        demande |= {"reasoning_effort": "low", "include_reasoning": False}
    if schema is not None:
        demande["response_format"] = (
            {"type": "json_object"} if vision
            else {"type": "json_schema", "json_schema": {"name": "reponse", "schema": schema}}
        )
    resultat = _requete_groq(
        "chat/completions", json.dumps(demande, ensure_ascii=False).encode("utf-8"), "application/json"
    )
    try:
        choix = resultat["choices"][0]
        contenu = choix["message"]["content"]
    except (KeyError, IndexError, TypeError) as erreur:
        raise RuntimeError("Groq n'a pas renvoyé de texte.") from erreur
    if choix.get("finish_reason") == "length":
        raise RuntimeError(f"La réponse du modèle {modele} a été coupée (trop longue) : relancez.")
    if not isinstance(contenu, str):
        raise RuntimeError("Groq n'a pas renvoyé de texte.")
    return contenu


def transcrire_groq(audio, suffix, prompt):
    """Dictée transcrite par Whisper chez Groq : la version en ligne n'a pas la mémoire pour Whisper."""
    load_dotenv(ROOT / ".env")
    modele = os.getenv("GROQ_MODELE_AUDIO") or GROQ_MODELE_AUDIO
    return _avec_secours(lambda m: _transcrire_groq_modele(audio, suffix, prompt, m), modele)


def _transcrire_groq_modele(audio, suffix, prompt, modele):
    frontiere = f"bruno{os.urandom(8).hex()}"
    champs = {
        "model": modele,
        "language": "fr",
        "temperature": "0",
        "response_format": "json",
        "prompt": prompt,
    }
    corps = b"".join(
        f'--{frontiere}\r\nContent-Disposition: form-data; name="{nom}"\r\n\r\n{valeur}\r\n'.encode()
        for nom, valeur in champs.items()
    )
    corps += (
        f'--{frontiere}\r\nContent-Disposition: form-data; name="file"; filename="note{suffix}"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode() + audio + f"\r\n--{frontiere}--\r\n".encode()
    resultat = _requete_groq(
        "audio/transcriptions", corps, f"multipart/form-data; boundary={frontiere}"
    )
    return (resultat.get("text") or "").strip()


def _appeler_modele(messages, schema=None):
    """Ollama en local, Groq en ligne : voir fournisseur().

    Si Ollama répond au départ mais échoue en cours de route (trop lent, réponse coupée,
    modèle qui réfléchit sans répondre), Groq refait la même demande en mode automatique.
    """
    if fournisseur() == "groq":
        return _appeler_groq(messages, schema)
    try:
        return _appeler_ollama(messages, schema)
    except RuntimeError as erreur:
        if not _relais_groq_possible():
            raise
        logger.warning("Ollama a échoué (%s) : Groq prend le relais", erreur)
        return _appeler_groq(messages, schema)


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
    """Demande un objet JSON au modèle choisi (Ollama ou Groq), avec une relance si besoin."""
    try:
        return _json_ollama(_appeler_modele(messages, schema=schema))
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
        return _json_ollama(_appeler_modele(messages_relance, schema=schema))
    except _ReponseOllamaInvalide as erreur:
        raise RuntimeError(
            "Le modèle n'a pas produit de réponse JSON valide après une relance. "
            "Relisez la note puis réessayez."
        ) from erreur


def demander(note, catalogue):
    """Demande au modèle configuré (local ou en ligne) de rapprocher la note des produits de Bruno."""
    load_dotenv(ROOT / ".env")
    choix = fournisseur()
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
        "Chaque ouvrage cité dans la note doit quand même avoir sa ligne : en cas de doute, "
        "retiens la quantité la plus probable (celle du récapitulatif « je répète » s'il "
        "existe, sinon la dernière correction) et pose la question. Ne laisse jamais de côté "
        "un ouvrage cité. Ne pose pas de question sur ce que la note dit déjà clairement. "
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

    if choix in ("ollama", "groq"):
        messages = [
            {"role": "system", "content": systeme},
            {"role": "user", "content": message},
        ]
        return _demander_json_ollama(messages, outil["input_schema"])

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
        raise RuntimeError("Anthropic n'a pas renvoyé le résultat structuré attendu.")
    return blocs[0].input


def lire_note_image(image):
    """Transcrit la photo d'une note : modèle de vision d'Ollama en local, de Groq en ligne."""
    schema = {
        "type": "object",
        "properties": {"note": {"type": "string"}},
        "required": ["note"],
        "additionalProperties": False,
    }
    image_base64 = base64.b64encode(image).decode("ascii")
    contenu = _appeler_modele(
        [
            {
                "role": "system",
                "content": (
                    "Réponds par un objet JSON {\"note\": \"...\"}. "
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
