"""Prepare a quote draft from a commercial note.

Ordre des étapes :
1. les regex (extraction.py) lisent les informations à forme fixe de la note : sûr et vérifiable ;
2. Claude lit la note, avec ces informations sûres, et choisit les produits de Bruno ;
3. on compare les deux : un désaccord devient une question pour Bruno, jamais un choix au hasard ;
4. le graphe donne les majorations déclenchées par le chantier ;
5. la TVA de chaque ligne est décidée par un arbre de décision (tva.py) avec les règles du graphe.
"""
import json
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from backend.app.agent import tva
from backend.app.agent.extraction import extraire, faits_pour_claude, type_ouvrage
from backend.app.rag.rag import demander, lire, lire_tarifs

# Les majorations de pose déclenchées par les contraintes du chantier (étage sans ascenseur…)
_MAJORATIONS_QUERY = """
    MATCH (r:Regle)-[:SE_DECLENCHE_SI]->(c:ContrainteChantier)
    WHERE c.code IN $codes
    RETURN r.code AS code, c.code AS contrainte,
           r.majoration_pose_pct AS majoration_pose_pct,
           r.mention_devis AS mention_devis, r.source AS source
    ORDER BY r.code
"""

_REGLES_QUERY = """
    MATCH (p:Produit)-[:APPARTIENT_A]->(c:Categorie)
    WHERE p.ref IN $refs
    OPTIONAL MATCH (r:Regle)-[:S_APPLIQUE_A]->(c)
    RETURN p.ref AS ref, c.nom AS categorie,
           p.valeur_thermique AS valeur_thermique, p.mesure_thermique AS mesure_thermique,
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

# Les taux qui ne dépendent pas du produit : rénovation sans critère RGE (10 %), taux normal (20 %)
_CONTEXTES_TVA_QUERY = """
    MATCH (r:Regle)-[:S_APPLIQUE_DANS]->(c:ContexteTVA)
    RETURN c.code AS contexte, r.code AS code, r.taux_tva AS taux_tva,
           r.condition AS condition, r.mention_devis AS mention_devis, r.source AS source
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
    # 1. Les regex d'abord : ce qui s'écrit toujours de la même façon
    faits = extraire(note)

    # 2. Claude ensuite, avec les informations sûres pour ne pas les contredire
    note_pour_claude = note.strip()
    if lignes_sures := faits_pour_claude(faits):
        note_pour_claude += (
            "\n\nInformations relevées automatiquement dans la note (sûres) :\n- "
            + "\n- ".join(lignes_sures)
        )
    info = demander_fn(note_pour_claude, catalogue)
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
        total = (prix * quantite).quantize(Decimal("0.01"), ROUND_HALF_UP)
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
            "_produit_referentiel": lien_regles or None,
        })

    # 3. Comparer Claude et les regex
    age, usage = _comparer_age_et_usage(age, usage, faits, questions)
    _comparer_quantites(lignes, faits, questions)
    _questions_du_chantier(faits, questions)

    # 4. Les majorations de pose : les règles viennent du graphe, pas du code
    majorations = []
    if faits["contraintes"]:
        majorations = lire_fn(_MAJORATIONS_QUERY, codes=faits["contraintes"])

    if age is None:
        _ajouter_question(questions, "Quel âge a le bâtiment ?")
    if usage == "inconnu":
        _ajouter_question(questions, "Le chantier concerne-t-il un logement ou un local ?")

    # 5. La TVA : arbre de décision du code, taux et seuils du graphe
    _appliquer_tva(lignes, age, usage, faits, lire_fn, questions)

    return {
        "statut": "brouillon",
        "age_batiment_annees": age,
        "usage": usage,
        "lignes": lignes,
        "majorations": majorations,
        "totaux": tva.totaux(lignes),
        "chantier": {cle: valeur for cle, valeur in faits.items() if cle != "ouvrages"},
        "ouvrages_lus": faits["ouvrages"],
        "questions": questions,
    }


def _appliquer_tva(lignes, age, usage, faits, lire_fn, questions):
    """Donne à chaque ligne son taux, la règle source et ce qui reste à vérifier."""
    produits = [ligne.pop("_produit_referentiel") for ligne in lignes]
    if not lignes:
        return
    regles_contexte = {
        regle["contexte"]: regle
        for regle in lire_fn(_CONTEXTES_TVA_QUERY)
        if isinstance(regle, dict) and regle.get("contexte")
    }
    # Une note qui cite logements et local rend tout le chantier mixte
    usage_tva = "mixte" if faits.get("usage") == "mixte" else usage

    for ligne, produit in zip(lignes, produits):
        decision = tva.decider(
            age=age, usage=usage_tva, produit=produit,
            regles_contexte=regles_contexte, lien_referentiel=ligne["lien_referentiel"],
        )
        ligne.update(decision)
        if decision["tva"] is None:
            ligne["montant_tva"] = ligne["total_ttc"] = None
            _ajouter_question(questions, f"TVA de {ligne['ref']} : {decision['tva_raison']}")
        else:
            montant = (Decimal(str(ligne["total_ht"])) * Decimal(str(decision["tva"])) / 100
                       ).quantize(Decimal("0.01"), ROUND_HALF_UP)
            ligne["montant_tva"] = float(montant)
            ligne["total_ttc"] = float(Decimal(str(ligne["total_ht"])) + montant)
        for point in decision["tva_a_confirmer"]:
            _ajouter_question(questions, f"TVA de {ligne['ref']} : {point}")

    if any(ligne["tva"] in (5.5, 10.0) for ligne in lignes):
        _ajouter_question(
            questions,
            "TVA réduite : le client doit signer l'attestation de TVA avant les travaux.",
        )


def _comparer_age_et_usage(age, usage, faits, questions):
    """L'âge et l'usage lus par les regex sont sûrs : ils complètent ou contredisent Claude."""
    age_lu = faits.get("age_batiment_annees")
    if age_lu is not None:
        if age is not None and age != age_lu:
            _ajouter_question(
                questions,
                f"Âge du bâtiment : la note indique {faits['annee_construction']} "
                f"({age_lu} ans), le brouillon {age} ans. Lequel est juste ?",
            )
        age = age_lu

    usage_lu = faits.get("usage")
    if usage_lu == "mixte":
        _ajouter_question(
            questions,
            "La note cite des logements et un local : TVA mixte. "
            "Quelles lignes concernent le local (TVA à 20 %) ?",
        )
    elif usage_lu and usage == "inconnu":
        usage = usage_lu
    elif usage_lu and usage != usage_lu:
        _ajouter_question(
            questions,
            f"Usage : la note parle de {usage_lu}, le brouillon de {usage}. Lequel est juste ?",
        )
    return age, usage


def _comparer_quantites(lignes, faits, questions):
    """Chaque quantité écrite dans la note doit se retrouver dans le brouillon."""
    au_brouillon = defaultdict(int)
    for ligne in lignes:
        if type_ := type_ouvrage(ligne["designation"]):
            au_brouillon[type_] += ligne["quantite"]

    for type_, lu in faits["ouvrages"].items():
        nom = type_.replace("_", " ")
        if type_ not in au_brouillon:
            _ajouter_question(
                questions,
                f"La note cite : {nom} (« {lu['extraits'][0]} »), absent du brouillon. À ajouter ?",
            )
        elif lu["quantite"] is not None and lu["quantite"] != au_brouillon[type_]:
            _ajouter_question(
                questions,
                f"Quantité de {nom} : la note indique {lu['quantite']}, "
                f"le brouillon {au_brouillon[type_]}. Laquelle est juste ?",
            )


def _questions_du_chantier(faits, questions):
    """Ce que la note dit du chantier et qui demande une décision de Bruno."""
    if faits.get("depose") == "mentionnée":
        _ajouter_question(
            questions,
            "La note parle de dépose : dépose totale de l'ancien dormant (+25 % de pose) "
            "ou pose en rénovation ?",
        )
    if faits.get("etage", 0) >= 2 and "ascenseur" not in faits:
        _ajouter_question(
            questions,
            f"Chantier au {faits['etage']}e étage : y a-t-il un ascenseur ? (sinon +15 % de pose)",
        )
    if faits.get("acces_difficile"):
        _ajouter_question(
            questions,
            f"Accès difficile noté (« {faits['extraits']['acces_difficile']} ») : "
            "prévoir du personnel ou du matériel en plus ?",
        )
    for doute in faits.get("doutes_dans_la_note", []):
        _ajouter_question(questions, f"Point laissé en suspens dans la note : « {doute} »")


if __name__ == "__main__":
    note = "Maison de 1978. Une baie coulissante alu 240."
    print(json.dumps(pre_devis(note), indent=2, ensure_ascii=False))
