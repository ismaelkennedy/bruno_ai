"""Prépare un brouillon de devis (pré-devis) à partir de la note du commercial.

Ordre des étapes :
1. les regex (extraction.py) lisent les informations à forme fixe de la note : sûr et vérifiable ;
2. le modèle configuré rapproche la note des produits de Bruno ;
3. on compare les deux : un désaccord devient une question pour Bruno, jamais un choix au hasard ;
4. le graphe donne les majorations déclenchées par le chantier ; la pose est chiffrée
   avec les temps du référentiel, majorations comprises (chiffrage.py) ;
5. la TVA de chaque ligne est décidée par un arbre de décision (tva.py) avec les règles du graphe,
   puis les totaux HT, TVA par taux et TTC sont calculés.
"""
import json
import re
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from backend.app.agent import chiffrage, tva
from backend.app.agent.extraction import client as trouver_client
from backend.app.agent.extraction import extraire, materiau, type_ouvrage
from backend.app.rag.rag import demander, lire, lire_clients, lire_forfait_pose, lire_tarifs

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
           p.temps_pose_h AS temps_pose_h, p.taux_horaire_ht AS taux_horaire_ht,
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


def _normaliser_selections(selections, ouvrages, questions, recap=None):
    """Regroupe les doublons et reprend la quantité de la note si elle y est écrite une seule fois."""
    regroupees = {}
    doublons = set()
    for tarif, quantite in selections:
        code = tarif["produit"]
        if code in regroupees:
            regroupees[code][1] += quantite
            doublons.add(code)
        else:
            regroupees[code] = [tarif, quantite]

    recap_applique = set()
    codes_par_type = defaultdict(set)
    for code, (tarif, _) in regroupees.items():
        type_produit = type_ouvrage(tarif["designation"])
        if type_produit:
            codes_par_type[type_produit].add(code)

    # Le récapitulatif (« je répète : … ») fait foi : il corrige aussi un modèle qui a lu
    # deux fois les produits (une fois dans la note, une fois dans le récapitulatif)
    def appliquer_recap(code, quantite, extrait):
        if regroupees[code][1] != quantite:
            _ajouter_question(
                questions,
                f"{code} : {quantite} retenu(s) d'après le récapitulatif de la note "
                f"(« {extrait} ») ; le modèle en comptait {regroupees[code][1]}.",
            )
            regroupees[code][1] = quantite

    for type_produit, lu in (recap or {}).items():
        codes = codes_par_type.get(type_produit, set())
        if len(codes) == 1 and type(lu.get("quantite")) is int and lu.get("sure"):
            appliquer_recap(next(iter(codes)), lu["quantite"], lu["extraits"][0])
            recap_applique.add(type_produit)
            continue
        # « 4 fen pvc, 1 fen bois » : un produit par matériau, chacun prend sa quantité
        par_materiau = lu.get("par_materiau") or {}
        matieres = {code: materiau(regroupees[code][0]["designation"]) for code in codes}
        if len(codes) > 1 and len(set(matieres.values())) == len(codes) \
                and all(matiere in par_materiau for matiere in matieres.values()):
            for code, matiere in matieres.items():
                appliquer_recap(code, par_materiau[matiere],
                                f"{par_materiau[matiere]} {type_produit.replace('_', ' ')} {matiere}")
            recap_applique.add(type_produit)

    # Doublons non tranchés par le récapitulatif : Bruno doit le savoir
    for code in sorted(doublons):
        if type_ouvrage(regroupees[code][0]["designation"]) not in recap_applique:
            _ajouter_question(
                questions,
                f"Le modèle a répété le produit {code} : les lignes identiques ont été regroupées.",
            )

    for type_produit, ouvrage in ouvrages.items():
        if type_produit in recap_applique:
            continue
        quantite_note = ouvrage.get("quantite")
        codes = codes_par_type.get(type_produit, set())
        # Une quantité citée plusieurs fois (corrections, rappels) n'écrase jamais le modèle
        if type(quantite_note) is not int or not ouvrage.get("sure") or len(codes) != 1:
            continue

        code = next(iter(codes))
        quantite_modele = regroupees[code][1]
        if quantite_modele != quantite_note:
            regroupees[code][1] = quantite_note
            nom = type_produit.replace("_", " ")
            _ajouter_question(
                questions,
                f"Quantité de {nom} ajustée à {quantite_note} d'après la note "
                f"(le modèle proposait {quantite_modele}). Confirmer le produit choisi.",
            )

    return [(tarif, quantite) for tarif, quantite in regroupees.values()]


def pre_devis(
    note,
    *,
    demander_fn=None,
    lire_fn=None,
    tarifs_fn=None,
    forfait_fn=None,
    clients_fn=None,
    progression_fn=None,
):
    """Renvoie un brouillon prudent : les prix et la TVA incertains restent à vérifier par Bruno."""
    if not isinstance(note, str) or not note.strip():
        raise ValueError("La note du commercial est vide.")

    demander_fn = demander_fn or demander
    lire_fn = lire_fn or lire
    tarifs_fn = tarifs_fn or lire_tarifs
    forfait_fn = forfait_fn or lire_forfait_pose
    clients_fn = clients_fn or lire_clients

    if progression_fn:
        progression_fn("tarifs")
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
    if progression_fn:
        progression_fn("lecture_note")
    faits = extraire(note)
    client = trouver_client(note, clients_fn())

    # 2. Le modèle reçoit la note originale; les faits extraits servent au contrôle.
    if progression_fn:
        progression_fn("modele")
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
    questions_du_modele = set(questions)

    demandes = info.get("lignes")
    if not isinstance(demandes, list):
        raise ValueError("Les lignes proposées par le modèle sont invalides.")

    selections = []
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
        type_produit = type_ouvrage(tarif["designation"])
        if type_produit and type_produit not in faits["ouvrages"]:
            _ajouter_question(
                questions,
                f"Le modèle propose {tarif['designation']}, mais ce type d'ouvrage "
                "n'est pas cité dans la note. Confirmer son ajout.",
            )
            continue
        # Le matériau doit aussi être celui de la note : « fenêtre alu » refusée si la note
        # ne parle que de fenêtres PVC et bois (même si « alu » y figure pour la baie)
        cites = faits["materiaux_par_ouvrage"].get(type_produit, [])
        matiere = materiau(tarif["designation"])
        if matiere and cites and "non précisé" not in cites and matiere not in cites:
            _ajouter_question(
                questions,
                f"Le modèle propose {quantite} × {tarif['designation']}, mais la note ne cite "
                f"pas de {type_produit.replace('_', ' ')} en {matiere} (cités : {', '.join(cites)}). "
                "Ligne écartée : à vérifier.",
            )
            continue
        selections.append((tarif, quantite))

    selections = _normaliser_selections(selections, faits["ouvrages"], questions, faits.get("recapitulatif"))
    refs_referentiel = {
        tarif["ref_referentiel"]
        for tarif, _ in selections
        if isinstance(tarif.get("ref_referentiel"), str) and tarif["ref_referentiel"]
    }

    regles_par_ref = {}
    if progression_fn:
        progression_fn("referentiel")
    if refs_referentiel:
        lignes_regles = lire_fn(_REGLES_QUERY, refs=sorted(refs_referentiel))
        regles_par_ref = {
            ligne["ref"]: ligne
            for ligne in lignes_regles
            if isinstance(ligne, dict) and isinstance(ligne.get("ref"), str)
        }

    lignes = []
    produits_ref = []  # ce que le graphe sait du produit de référence de chaque ligne
    rapproches = []  # produits de Bruno rapprochés d'un produit de référence, sans être le même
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
            rapproches.append(f"{produit} ({type_lien or 'lien non précisé'})")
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
        produits_ref.append(lien_regles or None)

    if not lignes and not faits["ouvrages"]:
        raise ValueError(
            "Aucun produit du catalogue n'a été reconnu dans la note. Précisez les ouvrages "
            "(fenêtre, porte-fenêtre, baie, porte d'entrée, volet) ou ajoutez le produit à vos tarifs."
        )

    if rapproches:
        _ajouter_question(
            questions,
            "Produits rapprochés d'un produit du référentiel : " + ", ".join(rapproches)
            + ". Confirmer que les règles du produit de référence leur conviennent.",
        )

    # 3. Comparer le modèle et les regex
    age, usage = _comparer_age_et_usage(age, usage, faits, questions)
    _retirer_questions_deja_resolues(questions, questions_du_modele, faits)
    _comparer_quantites(lignes, faits, questions)
    _questions_du_chantier(faits, questions)

    # 4. La pose et ses majorations : temps, taux horaire et pourcentages viennent du graphe
    if progression_fn:
        progression_fn("pose")
    majorations = []
    if faits["contraintes"]:
        majorations = lire_fn(_MAJORATIONS_QUERY, codes=faits["contraintes"])
    majorations = chiffrage.chiffrer_pose(lignes, produits_ref, majorations)
    for ligne in lignes:
        if ligne["pose"] is None:
            _ajouter_question(
                questions,
                f"Pose de {ligne['ref']} : pas de temps de pose dans le référentiel. "
                "Combien d'heures prévoir ?",
            )
    # Le forfait habituel de Bruno (ses vrais devis) face au temps de pose estimé
    pose_vs_forfait = chiffrage.comparer_au_forfait(lignes, forfait_fn()) if lignes else None
    if pose_vs_forfait:
        _ajouter_question(questions, chiffrage.message_forfait(pose_vs_forfait))
    elif any(ligne["pose"] for ligne in lignes):
        _ajouter_question(
            questions,
            "Pose estimée avec les temps du référentiel : à ajuster si besoin.",
        )

    if client["candidats"] and client["nom"]:
        _ajouter_question(questions, f"Client « {client['nom']} » inconnu : s'agit-il de "
                                     + " ou de ".join(client["candidats"]) + " ?")
    elif client["candidats"]:
        _ajouter_question(questions, "Plusieurs clients possibles : "
                                     + ", ".join(client["candidats"]) + ". Lequel ?")
    elif client["nom"] and not client["connu"]:
        _ajouter_question(questions, f"Nouveau client « {client['nom']} » ? Confirmer son nom complet.")
    elif not client["nom"]:
        _ajouter_question(questions, "Pour quel client est ce devis ?")
    if age is None:
        _ajouter_question(questions, "Quel âge a le bâtiment ?")
    if usage == "inconnu":
        _ajouter_question(questions, "Le chantier concerne-t-il un logement ou un local ?")

    # 5. La TVA : arbre de décision du code, taux et seuils du graphe
    if progression_fn:
        progression_fn("tva")
    _appliquer_tva(lignes, produits_ref, age, usage, faits, lire_fn, questions)

    return {
        "statut": "brouillon",
        "client": client,
        "age_batiment_annees": age,
        "usage": usage,
        "lignes": lignes,
        "majorations": majorations,
        "totaux": chiffrage.totaux(lignes),
        "pose_vs_forfait": pose_vs_forfait,
        "chantier": {cle: valeur for cle, valeur in faits.items() if cle != "ouvrages"},
        "ouvrages_lus": faits["ouvrages"],
        "questions": questions,
    }


def _appliquer_tva(lignes, produits, age, usage, faits, lire_fn, questions):
    """Donne à chaque ligne son taux, la règle source, ses montants et ce qui reste à vérifier."""
    if not lignes:
        return
    regles_contexte = {
        regle["contexte"]: regle
        for regle in lire_fn(_CONTEXTES_TVA_QUERY)
        if isinstance(regle, dict) and regle.get("contexte")
    }
    # Une note qui cite logements et local rend tout le chantier mixte
    usage_tva = "mixte" if faits.get("usage") == "mixte" else usage
    a_justifier = {}  # règle de TVA réduite -> (règle, produits dont la fiche doit le prouver)

    for ligne, produit in zip(lignes, produits):
        decision = tva.decider(
            age=age, usage=usage_tva, produit=produit,
            regles_contexte=regles_contexte, lien_referentiel=ligne["lien_referentiel"],
        )
        ligne.update(decision)
        chiffrage.montants_tva(ligne)
        regle_rge = tva.regle_rge(produit)
        if decision["tva"] is None:
            _ajouter_question(questions, f"TVA de {ligne['ref']} : {decision['tva_raison']}")
        elif regle_rge and decision["source_tva"] == regle_rge["code"]:
            # Taux réduit : une seule vérification par règle, pour tous les produits concernés
            a_justifier.setdefault(regle_rge["code"], (regle_rge, []))[1].append(ligne["ref"])
        else:
            for point in decision["tva_a_confirmer"]:
                _ajouter_question(questions, f"TVA de {ligne['ref']} : {point}")

    for code, (regle, refs) in a_justifier.items():
        _ajouter_question(
            questions,
            f"TVA {tva.en_texte(regle['taux_tva'])} % ({code}) pour {', '.join(refs)} : à justifier "
            f"par la fiche technique du produit posé. Condition : « {regle['condition']} ».",
        )

    if any(ligne["tva"] in (5.5, 10.0) for ligne in lignes):
        _ajouter_question(
            questions,
            "TVA réduite : le client doit signer l'attestation de TVA avant les travaux.",
        )


def _comparer_age_et_usage(age, usage, faits, questions):
    """L'âge et l'usage lus par les regex sont sûrs : ils complètent ou contredisent le modèle."""
    age_lu = faits.get("age_batiment_annees")
    if age_lu is not None:
        # Un modèle qui renvoie l'année (1965) au lieu de l'âge n'est pas un vrai désaccord
        if age is not None and age != age_lu and age != faits.get("annee_construction"):
            _ajouter_question(
                questions,
                f"Âge du bâtiment : la note indique {faits['annee_construction']} "
                f"({age_lu} ans), le brouillon {age} ans. Lequel est juste ?",
            )
        age = age_lu
    else:
        age = None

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
            f"Le modèle indique {usage}, mais la note indique {usage_lu}. "
            f"Le brouillon retient {usage_lu} : confirmer avant validation.",
        )
        usage = usage_lu
    return age, usage


_QUESTION_AGE = re.compile(r"\b(?:âge|age|année|annee)\b", re.IGNORECASE)
_QUESTION_QUANTITE = re.compile(r"quantit|combien|\bnombre\b", re.IGNORECASE)
_QUESTION_USAGE = re.compile(r"\busage\b|logement ou (?:un )?local", re.IGNORECASE)


def _retirer_questions_deja_resolues(questions, questions_du_modele, faits):
    """Le modèle redemande parfois l'âge, l'usage ou une quantité que la note donne déjà :
    inutile pour Bruno. Seules les questions du modèle sont retirées, jamais celles du code."""
    recap_sur = {t for t, lu in faits.get("recapitulatif", {}).items() if lu.get("sure")}

    def deja_resolue(q):
        # L'âge et l'usage sont lus, comparés et demandés par le code : jamais deux fois la même question
        return (_QUESTION_AGE.search(q) or _QUESTION_USAGE.search(q)
                or (_QUESTION_QUANTITE.search(q) and type_ouvrage(q) in recap_sur))

    questions[:] = [q for q in questions if q not in questions_du_modele or not deja_resolue(q)]


def _comparer_quantites(lignes, faits, questions):
    """Chaque quantité écrite dans la note doit se retrouver dans le brouillon."""
    au_brouillon = defaultdict(int)
    for ligne in lignes:
        if type_ := type_ouvrage(ligne["designation"]):
            au_brouillon[type_] += ligne["quantite"]

    for type_, lu in faits["ouvrages"].items():
        nom = type_.replace("_", " ")
        recap = faits.get("recapitulatif", {}).get(type_)
        if recap and recap.get("sure") and recap["quantite"] == au_brouillon.get(type_):
            continue  # le récapitulatif de la note a tranché
        if recap and recap.get("par_materiau") \
                and sum(recap["par_materiau"].values()) == au_brouillon.get(type_):
            continue  # « 4 fen pvc, 1 fen bois » : tranché matériau par matériau
        if type_ not in au_brouillon:
            _ajouter_question(
                questions,
                f"La note cite : {nom} (« {lu['extraits'][0]} »), absent du brouillon. À ajouter ?",
            )
        elif len(lu.get("nombres", [])) > 1:
            passages = ", ".join(f"« {e} »" for e in lu["extraits"][:4])
            _ajouter_question(
                questions,
                f"La note donne plusieurs quantités de {nom} ({passages}) : "
                f"le brouillon en retient {au_brouillon[type_]}. Confirmer.",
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


def _euros(valeur):
    if valeur is None:
        return "à compléter"
    return f"{valeur:,.2f} €".replace(",", " ").replace(".", ",")


def afficher(brouillon):
    """Le pré-devis en clair, comme Bruno le relirait."""
    t = brouillon["totaux"]
    print(f"Bâtiment : {brouillon['age_batiment_annees'] or '?'} ans, usage : {brouillon['usage']}")
    print("\nLignes :")
    for l in brouillon["lignes"]:
        tva_ligne = f"{l['tva']:g} % ({l['source_tva']})" if l["tva"] is not None else "TVA à confirmer"
        print(f"  {l['quantite']:>3} x {l['designation']:<32} fourniture {_euros(l['total_ht']):>13}"
              f"  pose {_euros(l['pose_ht']):>13}  {tva_ligne}")
    for m in brouillon["majorations"]:
        print(f"  Majoration {m['code']} : +{m['majoration_pose_pct']:g} % de pose = {_euros(m['montant_ht'])}")
    print(f"\nFourniture HT {_euros(t['fourniture_ht'])} | Pose HT {_euros(t['pose_ht'])} "
          f"| Total HT {_euros(t['total_ht'])}")
    for v in t["tva_par_taux"]:
        print(f"TVA {v['taux']:g} % sur {_euros(v['base_ht'])} : {_euros(v['montant_tva'])}")
    print(f"TOTAL TTC : {_euros(t['total_ttc'])}")
    print(f"\nQuestions pour Bruno ({len(brouillon['questions'])}) :")
    for q in brouillon["questions"]:
        print(f"  - {q}")


if __name__ == "__main__":
    # Essai réel : uv run python -m backend.app.agent.pre_devis data/05-Notes-de-chantier/<note>.txt
    # Chaque note = un appel au modèle configuré (Ollama, Groq ou Anthropic). Ajouter --json pour la sortie brute.
    import sys
    import time
    from pathlib import Path

    fichiers = [a for a in sys.argv[1:] if a != "--json"]
    if not fichiers:
        sys.exit("Donner au moins un fichier de note.")
    for fichier in fichiers:
        print(f"\n===== {Path(fichier).name}")
        debut = time.perf_counter()
        brouillon = pre_devis(Path(fichier).read_text(encoding="utf-8"))
        if "--json" in sys.argv:
            print(json.dumps(brouillon, indent=2, ensure_ascii=False))
        else:
            afficher(brouillon)
        print(f"\n(pré-devis prêt en {time.perf_counter() - debut:.1f} s)")
