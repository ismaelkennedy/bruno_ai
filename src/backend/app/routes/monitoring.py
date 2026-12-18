"""Contrôles en lecture seule de l'état des services et des données."""
import importlib.util
import json
import logging
import os
import time
import urllib.request
from datetime import datetime, timezone

import psycopg
from dotenv import load_dotenv
from fastapi import APIRouter
from neo4j.exceptions import Neo4jError

from backend.app import db
from backend.app.rag import rag

router = APIRouter(tags=["Diagnostic"])
logger = logging.getLogger(__name__)


def _controle(cle, nom, statut, detail, debut):
    return {
        "cle": cle,
        "nom": nom,
        "statut": statut,
        "detail": detail,
        "duree_ms": round((time.perf_counter() - debut) * 1000),
    }


def _controle_postgres():
    debut = time.perf_counter()
    try:
        db.lire("SELECT 1 AS ok")
    except (psycopg.Error, RuntimeError) as erreur:
        logger.exception("Échec du contrôle PostgreSQL")
        return _controle(
            "postgres",
            "PostgreSQL",
            "erreur",
            f"La base ne répond pas ({type(erreur).__name__}).",
            debut,
        )
    return _controle("postgres", "PostgreSQL", "ok", "La base répond.", debut)


def _lire_etat_tarifs():
    debut = time.perf_counter()
    requete = """
        SELECT COUNT(*) AS total,
               COUNT(*) FILTER (WHERE prix_vente_ht <= 0) AS prix_non_positifs,
               COUNT(*) FILTER (WHERE prix_approximatif) AS prix_approximatifs,
               COUNT(*) FILTER (WHERE a_verifier) AS a_verifier,
               COUNT(*) FILTER (
                   WHERE lien_referentiel = 'sans équivalent'
               ) AS sans_equivalent,
               COALESCE(
                   array_agg(DISTINCT ref_referentiel) FILTER (
                       WHERE ref_referentiel IS NOT NULL
                         AND btrim(ref_referentiel) <> ''
                         AND COALESCE(lien_referentiel, '') <> 'sans équivalent'
                   ),
                   ARRAY[]::text[]
               ) AS refs
        FROM tarifs_perso
    """
    try:
        lignes = db.lire(requete)
    except (psycopg.Error, RuntimeError) as erreur:
        logger.exception("Échec de la lecture des tarifs pour le diagnostic")
        return None, _controle(
            "tarifs",
            "Tarifs personnels",
            "erreur",
            f"Les tarifs ne peuvent pas être contrôlés ({type(erreur).__name__}).",
            debut,
        )

    if not lignes:
        return None, _controle(
            "tarifs", "Tarifs personnels", "erreur",
            "La requête n'a renvoyé aucune donnée.", debut,
        )
    return lignes[0], None


def _controle_neo4j():
    debut = time.perf_counter()
    try:
        produits = rag.lire(
            "OPTIONAL MATCH (p:Produit) RETURN collect(DISTINCT p.ref) AS refs"
        )
        lignes_regles = rag.lire("MATCH (r:Regle) RETURN count(r) AS total")
    except (Neo4jError, OSError, RuntimeError) as erreur:
        logger.exception("Échec du contrôle Neo4j")
        return (
            _controle(
                "neo4j",
                "Neo4j",
                "erreur",
                f"Le graphe ne répond pas ({type(erreur).__name__}).",
                debut,
            ),
            None,
        )

    refs_graphe = produits[0].get("refs", []) if produits else []
    references = {
        ref for ref in refs_graphe if isinstance(ref, str) and ref.strip()
    }
    nombre_regles = int(lignes_regles[0]["total"]) if lignes_regles else 0
    if not references or nombre_regles == 0:
        detail = (
            f"{len(references)} produit(s) avec référence et "
            f"{nombre_regles} règle(s) trouvés."
        )
        return _controle("neo4j", "Neo4j", "attention", detail, debut), references

    detail = (
        f"Le graphe répond : {len(references)} produit(s) référencé(s) "
        f"et {nombre_regles} règle(s)."
    )
    return _controle("neo4j", "Neo4j", "ok", detail, debut), references


def _controle_tarifs(etat, references_graphe):
    debut = time.perf_counter()
    total = int(etat["total"])
    prix_non_positifs = int(etat["prix_non_positifs"])
    prix_approximatifs = int(etat["prix_approximatifs"])
    a_verifier = int(etat["a_verifier"])
    sans_equivalent = int(etat["sans_equivalent"])
    references = set(etat["refs"] or [])
    manquantes = (
        references - references_graphe
        if references_graphe is not None
        else set()
    )

    details = [
        f"{total} tarif(s)",
        f"{prix_approximatifs} prix approximatif(s)",
        f"{a_verifier} à vérifier",
        f"{sans_equivalent} sans équivalent déclaré",
    ]
    if prix_non_positifs:
        details.append(f"{prix_non_positifs} prix nul(s) ou négatif(s)")
    if references_graphe is not None:
        details.append(f"{len(manquantes)} référence(s) absente(s) de Neo4j")

    if total == 0:
        statut = "erreur"
        details.append("aucun tarif disponible pour préparer un devis")
    elif prix_non_positifs or prix_approximatifs or a_verifier or manquantes:
        statut = "attention"
    else:
        statut = "ok"

    return _controle(
        "tarifs",
        "Tarifs personnels",
        statut,
        "; ".join(details) + ".",
        debut,
    )


def _controle_ollama():
    debut = time.perf_counter()
    try:
        fournisseur = rag.fournisseur()
    except RuntimeError as erreur:
        return _controle("ollama", "Ollama", "erreur", str(erreur), debut)
    if fournisseur == "anthropic":
        return _controle(
            "ollama", "Ollama", "non_concerne",
            "Le pré-devis est configuré pour utiliser Anthropic, pas Ollama.",
            debut,
        )
    if fournisseur == "groq":
        return _controle(
            "ollama", "Ollama", "non_concerne",
            "Ollama ne tourne pas sur ce serveur : le modèle gratuit de Groq prend le relais "
            "(voir « Modèle en ligne »).",
            debut,
        )

    modele = os.getenv("OLLAMA_MODEL")
    if not modele:
        return _controle(
            "ollama", "Ollama", "erreur",
            "OLLAMA_MODEL n'est pas configuré.",
            debut,
        )
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    requete = urllib.request.Request(f"{base_url}/api/tags")
    try:
        with urllib.request.urlopen(requete, timeout=5) as reponse:
            resultat = json.loads(reponse.read().decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError) as erreur:
        logger.exception("Échec du contrôle Ollama")
        return _controle(
            "ollama", "Ollama", "erreur",
            f"Ollama ne répond pas ou a renvoyé une réponse illisible ({type(erreur).__name__}).",
            debut,
        )

    if not isinstance(resultat, dict) or not isinstance(resultat.get("models"), list):
        return _controle(
            "ollama", "Ollama", "erreur",
            "Ollama a renvoyé un format de réponse inattendu.",
            debut,
        )
    modeles = resultat["models"]
    noms = set()
    for item in modeles:
        if isinstance(item, dict):
            nom = item.get("name") or item.get("model")
            if isinstance(nom, str):
                noms.add(nom)
    if modele not in noms:
        return _controle(
            "ollama", "Ollama", "attention",
            f"Ollama répond, mais le modèle « {modele} » n'est pas installé. "
            "Le contrôle n'a lancé aucun téléchargement.",
            debut,
        )
    return _controle(
        "ollama", "Ollama", "ok",
        f"Ollama répond et le modèle « {modele} » est installé.",
        debut,
    )


def _controle_whisper():
    debut = time.perf_counter()
    load_dotenv(db.RACINE / ".env")
    try:
        en_ligne = rag.fournisseur() == "groq"
    except RuntimeError:
        en_ligne = False
    if en_ligne:
        return _controle(
            "whisper", "Whisper (audio)", "ok",
            "Les dictées sont transcrites par Whisper chez Groq (version en ligne).",
            debut,
        )
    if importlib.util.find_spec("faster_whisper") is None:
        return _controle(
            "whisper", "Whisper (audio)", "erreur",
            "Le paquet faster-whisper n'est pas installé.",
            debut,
        )

    modele = os.getenv("WHISPER_MODEL", "small")
    depot = modele if "/" in modele else f"Systran/faster-whisper-{modele}"
    try:
        from huggingface_hub import try_to_load_from_cache

        chemin_modele = try_to_load_from_cache(depot, "model.bin")
    except (ImportError, OSError, ValueError) as erreur:
        logger.exception("Échec du contrôle du cache Whisper")
        return _controle(
            "whisper", "Whisper (audio)", "attention",
            f"Le moteur est installé, mais le cache du modèle ne peut pas être vérifié "
            f"({type(erreur).__name__}).",
            debut,
        )

    if not isinstance(chemin_modele, str):
        return _controle(
            "whisper", "Whisper (audio)", "attention",
            f"Le moteur est installé, mais le modèle « {modele} » n'est pas en cache. "
            "La première transcription devra le télécharger.",
            debut,
        )
    return _controle(
        "whisper", "Whisper (audio)", "ok",
        f"Le moteur et le modèle « {modele} » sont disponibles localement.",
        debut,
    )


def _controle_modele_en_ligne():
    """Le modèle hébergé : Groq (gratuit, en ligne), ou Anthropic s'il est imposé."""
    debut = time.perf_counter()
    load_dotenv(db.RACINE / ".env")
    try:
        fournisseur = rag.fournisseur()
    except RuntimeError as erreur:
        return _controle("modele_en_ligne", "Modèle en ligne", "erreur", str(erreur), debut)
    if fournisseur == "groq":
        return _controle_groq(debut)
    if fournisseur == "anthropic":
        if not os.getenv("ANTHROPIC_API_KEY") or not os.getenv("ANTHROPIC_MODEL"):
            return _controle(
                "modele_en_ligne", "Modèle en ligne (Anthropic)", "erreur",
                "LLM_PROVIDER=anthropic, mais la clé ou le modèle Anthropic n'est pas configuré.",
                debut,
            )
        return _controle(
            "modele_en_ligne", "Modèle en ligne (Anthropic)", "attention",
            "Les demandes partent vers l'API Anthropic (payante). "
            "La configuration est présente, mais ce contrôle ne teste ni la clé ni l'API.",
            debut,
        )
    # Ollama est utilisé : Groq n'est qu'un relais possible en mode automatique
    if (os.getenv("LLM_PROVIDER") or "auto").strip().lower() == "auto" and os.getenv("GROQ_API_KEY"):
        controle = _controle_groq(debut)
        if controle["statut"] == "ok":
            controle["statut"] = "non_concerne"
            controle["detail"] = ("Non utilisé : Ollama répond sur ce poste. La clé Groq est valide : "
                                  "Groq prendra le relais si Ollama s'arrête.")
        return controle
    return _controle(
        "modele_en_ligne", "Modèle en ligne (Groq)", "non_concerne",
        "Non utilisé : tout passe par Ollama sur ce poste, aucune demande ne sort de la machine.",
        debut,
    )


def _modele_utilise():
    """Le modèle d'IA réellement utilisé pour le pré-devis, le référentiel, la photo et la dictée."""
    load_dotenv(db.RACINE / ".env")
    choix = (os.getenv("LLM_PROVIDER") or "auto").strip().lower()
    mode_choix = "choisi automatiquement" if choix == "auto" else "imposé par LLM_PROVIDER"
    try:
        fournisseur = rag.fournisseur()
    except RuntimeError as erreur:
        return {"fournisseur": None, "nom": "Aucun", "detail": str(erreur), "local": True}
    if fournisseur == "ollama":
        return {
            "fournisseur": "ollama", "local": True,
            "nom": f"Ollama sur ce poste ({os.getenv('OLLAMA_MODEL') or 'modèle non configuré'})",
            "detail": f"Mode local, {mode_choix} : les notes, photos et dictées restent sur la machine. "
                      "Compter 10 à 30 secondes par pré-devis.",
        }
    if fournisseur == "groq":
        return {
            "fournisseur": "groq", "local": False,
            "nom": f"Groq, offre gratuite ({os.getenv('GROQ_MODEL') or rag.GROQ_MODELE})",
            "detail": f"Mode en ligne, {mode_choix} : les notes, photos et dictées sont envoyées à Groq. "
                      "Limite gratuite : environ 100 pré-devis par jour et 3 par minute.",
        }
    return {
        "fournisseur": "anthropic", "local": False,
        "nom": f"Anthropic ({os.getenv('ANTHROPIC_MODEL') or 'modèle non configuré'})",
        "detail": f"Mode en ligne payant, {mode_choix} : les notes sont envoyées à Anthropic.",
    }


def _controle_groq(debut):
    """Vérifie la clé Groq en listant ses modèles : gratuit, ne génère rien."""
    requete = urllib.request.Request(
        f"{rag.GROQ_URL}/models",
        headers={"Authorization": f"Bearer {os.getenv('GROQ_API_KEY', '')}", "User-Agent": "bruno-ai/1.0"},
    )
    try:
        with urllib.request.urlopen(requete, timeout=10) as reponse:
            modeles = {m.get("id") for m in json.loads(reponse.read().decode("utf-8")).get("data", [])}
    except (OSError, ValueError, AttributeError) as erreur:
        logger.exception("Échec du contrôle Groq")
        return _controle(
            "modele_en_ligne", "Modèle en ligne (Groq)", "erreur",
            f"Groq ne répond pas ou refuse la clé GROQ_API_KEY ({type(erreur).__name__}).",
            debut,
        )
    attendus = [os.getenv("GROQ_MODEL") or rag.GROQ_MODELE,
                os.getenv("GROQ_MODELE_VISION") or rag.GROQ_MODELE_VISION,
                os.getenv("GROQ_MODELE_AUDIO") or rag.GROQ_MODELE_AUDIO]
    absents = [m for m in attendus if m not in modeles]
    if absents:
        return _controle(
            "modele_en_ligne", "Modèle en ligne (Groq)", "attention",
            f"La clé Groq marche, mais ces modèles ne sont pas disponibles : {', '.join(absents)}.",
            debut,
        )
    return _controle(
        "modele_en_ligne", "Modèle en ligne (Groq)", "ok",
        "Pré-devis, référentiel, photo et dictée passent par l'offre gratuite de Groq "
        f"({', '.join(attendus)}).",
        debut,
    )


@router.get("/monitoring", summary="Contrôle les services et les données")
def monitoring():
    """Vérifie les connexions et les données sans générer ni enregistrer de devis."""
    controle_postgres = _controle_postgres()
    etat_tarifs, erreur_tarifs = _lire_etat_tarifs()
    controle_neo4j, references_graphe = _controle_neo4j()
    controles = [
        controle_postgres,
        controle_neo4j,
        erreur_tarifs or _controle_tarifs(etat_tarifs, references_graphe),
        _controle_ollama(),
        _controle_whisper(),
        _controle_modele_en_ligne(),
    ]
    statuts = {controle["statut"] for controle in controles}
    statut_global = (
        "erreur" if "erreur" in statuts
        else "attention" if "attention" in statuts
        else "ok"
    )
    return {
        "controle_le": datetime.now(timezone.utc).isoformat(),
        "statut_global": statut_global,
        "modele": _modele_utilise(),
        "controles": controles,
    }
