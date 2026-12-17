"""Taux de TVA d'une ligne de pré-devis : un arbre de décision, pas l'IA.

Les taux, les seuils de performance et les textes de loi viennent du graphe
(règles du référentiel). Ce module applique seulement l'ordre de décision :

1. agencement sur mesure ou local professionnel  -> taux normal (20 %)
2. usage ou âge du bâtiment inconnu              -> pas de taux, on demande à Bruno
3. logement de moins de 2 ans                    -> taux normal (20 %)
4. logement de plus de 2 ans :
   - produit qui atteint le seuil RGE du graphe  -> taux réduit (5,5 %)
   - sinon, ou performance inconnue              -> taux intermédiaire (10 %)

Principe : jamais de 5,5 % sans preuve de performance. Sans preuve, on reste à 10 %,
le taux qui vaut pour tous les travaux d'amélioration d'un logement de plus de 2 ans.
"""
import operator
from decimal import ROUND_HALF_UP, Decimal

RENOVATION = "RENOVATION_SANS_CRITERE_RGE"
TAUX_NORMAL = "NEUF_LOCAL_PROFESSIONNEL_AGENCEMENT"
AGENCEMENT = "Agencement sur mesure"

_COMPARER = {"<=": operator.le, "<": operator.lt, ">=": operator.ge, ">": operator.gt}
_SYMBOLE = {"<=": "≤", "<": "<", ">=": "≥", ">": ">"}


def _nombre(valeur):
    """1.4 -> « 1,4 » ; 5.5 -> « 5,5 » ; 20.0 -> « 20 »."""
    return f"{float(valeur):g}".replace(".", ",")


def _resultat(regle, raison, a_confirmer=(), attendue=True):
    if regle is None and attendue:
        # La règle n'est pas dans le graphe : on n'invente pas le taux
        raison += " Règle introuvable dans le graphe : taux non appliqué."
    return {
        "tva": float(regle["taux_tva"]) if regle else None,
        "source_tva": regle["code"] if regle else None,
        "mention_tva": regle.get("mention_devis") if regle else None,
        "base_legale_tva": regle.get("source") if regle else None,
        "tva_raison": raison,
        "tva_a_confirmer": list(a_confirmer),
    }


def _regle_rge(produit):
    """La règle de TVA réduite de la catégorie : celle qui porte un seuil de performance."""
    for regle in (produit or {}).get("regles") or []:
        if regle and regle.get("type_regle") == "tva" and regle.get("seuil_operateur") in _COMPARER:
            return regle
    return None


def decider(*, age, usage, produit, regles_contexte, lien_referentiel=None):
    """Taux de TVA d'une ligne.

    age : âge du bâtiment en années (ou None) ;
    usage : logement, local, mixte ou inconnu ;
    produit : ce que le graphe sait du produit de référence
              (categorie, valeur_thermique, mesure_thermique, regles), ou None ;
    regles_contexte : {code du contexte TVA: règle} lu dans le graphe ;
    lien_referentiel : lien entre le produit de Bruno et le produit de référence.
    """
    normal = regles_contexte.get(TAUX_NORMAL)
    renovation = regles_contexte.get(RENOVATION)
    categorie = (produit or {}).get("categorie")

    if categorie == AGENCEMENT:
        return _resultat(normal, "Agencement sur mesure : taux normal.")
    if usage == "local":
        return _resultat(normal, "Local professionnel : taux normal.")
    if usage == "mixte":
        logement = decider(age=age, usage="logement", produit=produit,
                           regles_contexte=regles_contexte, lien_referentiel=lien_referentiel)
        si_logement = (f"{_nombre(logement['tva'])} % ({logement['source_tva']})"
                       if logement["tva"] is not None else "à déterminer")
        si_local = f"{_nombre(normal['taux_tva'])} %" if normal else "taux normal"
        return _resultat(None, f"Chantier mixte : {si_logement} si la ligne concerne "
                               f"les logements, {si_local} si elle concerne le local.",
                        attendue=False)
    if usage not in {"logement"}:
        return _resultat(None, "Usage du chantier inconnu (logement ou local ?).", attendue=False)
    if age is None:
        return _resultat(None, "Âge du bâtiment inconnu : moins ou plus de 2 ans ?", attendue=False)
    if age < 2:
        return _resultat(normal, f"Logement de {age} an(s) : moins de 2 ans, taux normal.")
    if age == 2:
        return _resultat(None, "Logement d'environ 2 ans : vérifier la date exacte "
                               "d'achèvement (moins de 2 ans = 20 %, plus = taux réduit).",
                         attendue=False)

    # Logement de plus de 2 ans : la performance du produit décide entre 5,5 % et 10 %
    debut = f"Logement de {age} ans"
    rge = _regle_rge(produit)
    valeur = (produit or {}).get("valeur_thermique")
    if rge is None or valeur is None:
        return _resultat(
            renovation,
            f"{debut} ; aucune performance isolante connue pour ce produit : taux intermédiaire.",
            ["Si la fiche technique du produit prouve sa performance (critères RGE), "
             "la TVA peut passer à 5,5 %."],
        )

    mesure = produit.get("mesure_thermique") or "performance"
    operateur, seuil = rge["seuil_operateur"], rge["seuil_valeur"]
    comparaison = f"{mesure} {_nombre(valeur)} {{}} {_SYMBOLE[operateur]} {_nombre(seuil)}"
    if not _COMPARER[operateur](float(valeur), float(seuil)):
        return _resultat(
            renovation,
            f"{debut} ; {comparaison.format('ne respecte pas')} "
            f"(seuil {rge['code']}) : taux intermédiaire.",
        )

    a_confirmer = [f"Vérifier toutes les conditions de {rge['code']} : « {rge['condition']} »."]
    if lien_referentiel != "même produit":
        a_confirmer.insert(0, f"La performance ({mesure} {_nombre(valeur)}) est celle du produit "
                              f"de référence {produit.get('ref')} ({lien_referentiel or 'lien non précisé'}) : "
                              "vérifier la fiche technique du produit posé.")
    return _resultat(
        rge, f"{debut} ; {comparaison.format('respecte')} (seuil {rge['code']}) : taux réduit.",
        a_confirmer,
    )


def totaux(lignes):
    """Totaux du devis, avec la TVA ventilée par taux comme l'exige une facture.

    Tant qu'une ligne n'a pas de taux, la TVA et le TTC restent inconnus : pas de total faux.
    """
    centime = Decimal("0.01")
    total_ht = sum((Decimal(str(ligne["total_ht"])) for ligne in lignes), Decimal("0"))
    bases = {}
    for ligne in lignes:
        if ligne["tva"] is not None:
            bases.setdefault(ligne["tva"], Decimal("0"))
            bases[ligne["tva"]] += Decimal(str(ligne["total_ht"]))

    par_taux = [
        {"taux": taux, "base_ht": float(base.quantize(centime, ROUND_HALF_UP)),
         "montant_tva": float((base * Decimal(str(taux)) / 100).quantize(centime, ROUND_HALF_UP))}
        for taux, base in sorted(bases.items())
    ]
    complet = bool(lignes) and all(ligne["tva"] is not None for ligne in lignes)
    total_tva = sum((Decimal(str(t["montant_tva"])) for t in par_taux), Decimal("0"))
    return {
        "total_ht": float(total_ht.quantize(centime, ROUND_HALF_UP)),
        "tva_par_taux": par_taux,
        "total_tva": float(total_tva) if complet else None,
        "total_ttc": float((total_ht + total_tva).quantize(centime, ROUND_HALF_UP)) if complet else None,
        "tva_complete": complet,
    }
