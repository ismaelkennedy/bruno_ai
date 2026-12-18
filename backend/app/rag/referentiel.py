"""Questions au référentiel : « quelle TVA pour une baie alu ? », « quel temps de pose pour… ».

1. Le référentiel est lu dans le graphe : règles, produits, accords fournisseurs.
   Chaque élément devient un court document avec son code (RGE-BAIE-02, KL-BAIE-ALU-02…).
2. Le modèle répond uniquement à partir de ces documents et donne les codes qu'il a utilisés.
   Comme pour le pré-devis, LLM_PROVIDER choisit le modèle : Ollama en local par défaut
   (rien ne sort de la machine), Anthropic seulement si LLM_PROVIDER=anthropic.
3. Les sources sont construites par le code à partir des documents du graphe :
   un code inconnu est écarté, un extrait ne peut pas être inventé.

Le référentiel est petit (une trentaine d'éléments) : il est envoyé en entier.
S'il grossit, il faudra d'abord sélectionner les documents proches de la question.
"""
import os

import anthropic
from dotenv import load_dotenv

from backend.app.rag.rag import ROOT, _demander_json_ollama, _environment, lire

_OUTIL = "repondre_avec_le_referentiel"

_REGLES = """
    MATCH (r:Regle)
    OPTIONAL MATCH (r)-[]->(x) WHERE x:Categorie OR x:ContexteTVA OR x:ContrainteChantier
    RETURN r.code AS code, r.type_regle AS type_regle, r.condition AS condition,
           r.taux_tva AS taux_tva, r.majoration_pose_pct AS majoration_pose_pct,
           r.mention_devis AS mention_devis, r.source AS source,
           collect(DISTINCT coalesce(x.nom, x.code)) AS cibles
    ORDER BY code
"""
_PRODUITS = """
    MATCH (p:Produit)-[:APPARTIENT_A]->(c:Categorie)
    OPTIONAL MATCH (p)-[:FOURNI_PAR]->(f:Fournisseur)
    RETURN p.ref AS code, p.nom AS nom, c.nom AS categorie, f.nom AS fournisseur,
           p.dimensions AS dimensions, p.prix_vente_ht AS prix_vente_ht,
           p.mesure_thermique AS mesure, p.valeur_thermique AS valeur,
           p.temps_pose_h AS temps_pose_h, p.taux_horaire_ht AS taux_horaire_ht, p.source AS source
    ORDER BY code
"""
_ACCORDS = """
    MATCH (f:Fournisseur)-[:A_UN_ACCORD]->(a:Accord)
    RETURN f.nom AS fournisseur, a.remise_pct AS remise_pct, a.date_fin AS date_fin,
           a.actif AS actif, a.note AS note
    ORDER BY fournisseur
"""


def _nombre(valeur):
    return f"{float(valeur):g}".replace(".", ",") if valeur is not None else "?"


def documents(lire_fn=lire):
    """Le référentiel du graphe sous forme de documents {code: texte}."""
    docs = {}
    for r in lire_fn(_REGLES):
        if r["type_regle"] == "majoration":
            effet = f"majoration de pose +{_nombre(r['majoration_pose_pct'])} %"
        else:
            effet = f"TVA {_nombre(r['taux_tva'])} %"
        cibles = ", ".join(c for c in r["cibles"] if c)
        docs[r["code"]] = (f"Règle {r['code']} ({effet}) : {r['condition']}. "
                           + (f"S'applique à : {cibles}. " if cibles else "")
                           + f"Mention devis : {r['mention_devis']}. Source : {r['source']}.")
    for p in lire_fn(_PRODUITS):
        performance = f"{p['mesure']} {_nombre(p['valeur'])}" if p["mesure"] else "sans performance thermique"
        docs[p["code"]] = (f"Produit {p['code']} : {p['nom']} ({p['categorie']}, {p['fournisseur']}, "
                           f"{p['dimensions']}). Prix catalogue {_nombre(p['prix_vente_ht'])} € HT, "
                           f"{performance}, pose {_nombre(p['temps_pose_h'])} h à "
                           f"{_nombre(p['taux_horaire_ht'])} €/h. Source : {p['source']}.")
    for a in lire_fn(_ACCORDS):
        code = f"ACCORD-{a['fournisseur']}"
        docs[code] = (f"Accord avec {a['fournisseur']} : remise {_nombre(a['remise_pct'])} %, "
                      f"jusqu'au {a['date_fin']}, {'actif' if a['actif'] else 'inactif'}."
                      + (f" ({a['note']})" if a.get("note") else ""))
    return docs


_SYSTEME = (
    "Tu réponds aux questions d'un menuisier sur son référentiel (TVA, règles, produits, "
    "temps de pose, accords fournisseurs). Tu utilises uniquement les documents fournis "
    "et tu donnes les codes des documents utilisés. Si les documents ne permettent pas "
    "de répondre, dis-le clairement et ne donne aucun chiffre. Réponds en français, "
    "en 2 à 4 phrases."
)


def _schema(docs):
    return {
        "type": "object",
        "properties": {
            "reponse": {"type": "string"},
            "codes": {"type": "array", "items": {"type": "string", "enum": sorted(docs)}},
        },
        "required": ["reponse", "codes"],
        "additionalProperties": False,
    }


def demander_modele(question, docs):
    """Le modèle configuré répond avec les seuls documents fournis et renvoie les codes utilisés."""
    load_dotenv(ROOT / ".env")
    fournisseur = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
    texte_docs = "\n".join(f"[{code}] {texte}" for code, texte in docs.items())
    message = f"Documents du référentiel :\n{texte_docs}\n\nQuestion : {question}"

    if fournisseur == "ollama":
        return _demander_json_ollama(
            [{"role": "system", "content": _SYSTEME + " Réponds uniquement par l'objet JSON demandé."},
             {"role": "user", "content": message}],
            _schema(docs),
        )
    if fournisseur != "anthropic":
        raise RuntimeError("LLM_PROVIDER doit être « ollama » ou « anthropic ».")

    client = anthropic.Anthropic(api_key=_environment("ANTHROPIC_API_KEY"))
    reponse = client.messages.create(
        model=_environment("ANTHROPIC_MODEL"),
        max_tokens=800,
        system=_SYSTEME,
        tools=[{"name": _OUTIL, "description": "Répondre avec les seuls documents du référentiel.",
                "input_schema": _schema(docs)}],
        tool_choice={"type": "tool", "name": _OUTIL},
        messages=[{"role": "user", "content": message}],
    )
    for bloc in reponse.content:
        if getattr(bloc, "type", None) == "tool_use" and bloc.name == _OUTIL:
            return bloc.input
    raise ValueError("Le modèle n'a pas renvoyé de réponse structurée.")


def repondre(question, *, lire_fn=lire, modele_fn=demander_modele):
    """Réponse et sources vérifiables : chaque source est un vrai document du graphe."""
    question = (question or "").strip()
    if not question:
        raise ValueError("La question est vide.")
    docs = documents(lire_fn)
    if not docs:
        raise RuntimeError("Le référentiel du graphe est vide.")
    resultat = modele_fn(question, docs)
    codes = [code for code in dict.fromkeys(resultat.get("codes") or []) if code in docs]
    return {
        "reponse": str(resultat.get("reponse", "")).strip(),
        "sources": [{"code": code, "extrait": docs[code]} for code in codes],
    }
