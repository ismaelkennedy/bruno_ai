"""Prepare a quote draft from a commercial note."""
import json
from decimal import Decimal

from backend.app.rag.rag import demander, lire, lire_tarifs

_REGLES_QUERY = """
    MATCH (p:Produit)-[:APPARTIENT_A]->(c:Categorie)
    WHERE p.ref IN $refs
    OPTIONAL MATCH (r:Regle)-[:S_APPLIQUE_A]->(c)
    RETURN p.ref AS ref, c.nom AS categorie,
           collect(DISTINCT CASE WHEN r IS NULL THEN null ELSE {
               code: r.code,
               type_regle: r.type_regle,
               condition: r.condition,
               seuil_operateur: r.seuil_operateur,
               seuil_valeur: r.seuil_valeur,
               taux_tva: r.taux_tva,
               majoration_pose_pct: r.majoration_pose_pct,
               mention_devis: r.mention_devis,
               source: r.source
           } END) AS regles
"""


def _ajouter_question(questions, question):
    if question not in questions:
        questions.append(question)


def pre_devis(
    note,
    *,
    demander_fn=None,
    lire_fn=None,
    tarifs_fn=None,
):
    """Return a cautious draft; uncertain prices and VAT require human review."""
    if not isinstance(note, str) or not note.strip():
        raise ValueError("La note du commercial est vide.")

    demander_fn = demander_fn or demander
    lire_fn = lire_fn or lire
    tarifs_fn = tarifs_fn or lire_tarifs

    tarifs = tarifs_fn()
    if not tarifs:
        raise RuntimeError("La table tarifs_perso ne contient aucun tarif.")

    tarifs_par_produit = {}
    for tarif in tarifs:
        produit = tarif.get("produit")
        if not isinstance(produit, str) or not produit:
            raise ValueError("Un tarif n'a pas de code produit valide.")
        if produit in tarifs_par_produit:
            raise ValueError(f"Code produit en double dans tarifs_perso : {produit}")
        tarifs_par_produit[produit] = tarif

    catalogue = [
        {"produit": tarif["produit"], "designation": tarif["designation"]}
        for tarif in tarifs
    ]
    info = demander_fn(note.strip(), catalogue)
    if not isinstance(info, dict):
        raise ValueError("Le modèle n'a pas renvoyé un objet de devis structuré.")

    age = info.get("age_batiment_annees")
    if age is not None and (type(age) is not int or age < 0):
        raise ValueError("L'âge du bâtiment doit être un entier positif ou inconnu.")
    usage = info.get("usage")
    if usage not in {"logement", "local", "inconnu"}:
        raise ValueError("L'usage doit être logement, local ou inconnu.")
    questions = info.get("questions")
    if not isinstance(questions, list) or not all(
        isinstance(question, str) and question.strip() for question in questions
    ):
        raise ValueError("Les questions du modèle sont invalides.")
    questions = [question.strip() for question in questions]

    demandes = info.get("lignes")
    if not isinstance(demandes, list):
        raise ValueError("Les lignes proposées par le modèle sont invalides.")

    selections = []
    refs_referentiel = set()
    for demande in demandes:
        if not isinstance(demande, dict):
            raise ValueError("Une ligne proposée par le modèle est invalide.")
        produit = demande.get("produit")
        quantite = demande.get("quantite")
        if not isinstance(produit, str):
            raise ValueError("Une ligne n'a pas de code produit valide.")
        if type(quantite) is not int or quantite < 1:
            raise ValueError(f"Quantité invalide pour le produit {produit}.")

        tarif = tarifs_par_produit.get(produit)
        if tarif is None:
            _ajouter_question(
                questions,
                f"Produit non reconnu dans les tarifs personnels : {produit}.",
            )
            continue
        selections.append((tarif, quantite))
        ref = tarif.get("ref_referentiel")
        if isinstance(ref, str) and ref:
            refs_referentiel.add(ref)

    regles_par_ref = {}
    if refs_referentiel:
        lignes_regles = lire_fn(_REGLES_QUERY, refs=sorted(refs_referentiel))
        regles_par_ref = {
            ligne["ref"]: ligne
            for ligne in lignes_regles
            if isinstance(ligne, dict) and isinstance(ligne.get("ref"), str)
        }

    lignes = []
    for tarif, quantite in selections:
        produit = tarif["produit"]
        prix = Decimal(str(tarif["prix_vente_ht"]))
        total = (prix * quantite).quantize(Decimal("0.01"))
        ref = tarif.get("ref_referentiel")
        type_lien = tarif.get("lien_referentiel")
        lien_regles = regles_par_ref.get(ref, {}) if ref else {}
        regles_candidates = lien_regles.get("regles", [])
        if not isinstance(regles_candidates, list):
            regles_candidates = []

        if tarif.get("prix_approximatif") or tarif.get("a_verifier"):
            _ajouter_question(
                questions,
                f"Confirmer le prix du produit {produit} avant envoi.",
            )
        if not ref or type_lien == "sans équivalent":
            _ajouter_question(
                questions,
                f"Confirmer les règles applicables au produit {produit} : "
                "il n'a pas d'équivalent confirmé dans le référentiel.",
            )
        elif type_lien != "même produit":
            _ajouter_question(
                questions,
                f"Confirmer que les règles du produit de référence conviennent "
                f"à {produit} (lien : {type_lien or 'non précisé'}).",
            )
        _ajouter_question(
            questions,
            f"Confirmer la TVA applicable au produit {produit} et au chantier.",
        )

        lignes.append({
            "ref": produit,
            "designation": tarif["designation"],
            "quantite": quantite,
            "prix_unitaire_ht": float(prix),
            "total_ht": float(total),
            "source_prix": "tarifs_perso",
            "prix_approximatif": bool(tarif.get("prix_approximatif")),
            "prix_a_verifier": bool(tarif.get("a_verifier")),
            "ref_referentiel": ref,
            "lien_referentiel": type_lien,
            "regles_candidates": regles_candidates,
            "tva": None,
            "source_tva": None,
        })

    if age is None:
        _ajouter_question(questions, "Quel âge a le bâtiment ?")
    if usage == "inconnu":
        _ajouter_question(questions, "Le chantier concerne-t-il un logement ou un local ?")

    return {
        "statut": "brouillon",
        "age_batiment_annees": age,
        "usage": usage,
        "lignes": lignes,
        "questions": questions,
    }


if __name__ == "__main__":
    note = "Maison de 1978. Une baie coulissante alu 240."
    print(json.dumps(pre_devis(note), indent=2, ensure_ascii=False))
