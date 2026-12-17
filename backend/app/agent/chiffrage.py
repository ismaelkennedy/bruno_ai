"""Chiffrage du pré-devis : pose, majorations en euros, TVA en euros et totaux.

Comme sur les devis de Bruno, la fourniture (ses tarifs) et la pose sont séparées.
La pose est estimée avec le référentiel, lu dans le graphe :
    temps de pose (h) x quantité x taux horaire (€/h)
puis majorée par les contraintes du chantier (+15 % étage sans ascenseur, +25 % dépose totale…).
Les pourcentages de majoration s'additionnent : 15 % + 10 % = +25 % sur le temps de pose.

La TVA d'une ligne s'applique à la fourniture et à sa pose : la pose suit le taux du produit posé.
Une valeur inconnue n'est jamais remplacée par zéro : le total reste vide, pas faux.
"""
from decimal import ROUND_HALF_UP, Decimal

CENTIME = Decimal("0.01")


def _euros(valeur):
    return Decimal(str(valeur)).quantize(CENTIME, ROUND_HALF_UP)


def _nombre(valeur):
    return f"{float(valeur):g}".replace(".", ",")


def majoration_totale(majorations):
    """Somme des pourcentages des majorations déclenchées (lues dans le graphe)."""
    return sum((Decimal(str(m.get("majoration_pose_pct") or 0)) for m in majorations), Decimal("0"))


def pose(quantite, produit, majoration_pct=Decimal("0")):
    """Pose d'une ligne, ou None si le référentiel ne donne pas le temps ou le taux horaire."""
    temps = (produit or {}).get("temps_pose_h")
    taux = (produit or {}).get("taux_horaire_ht")
    if temps is None or taux is None:
        return None
    heures = Decimal(str(temps)) * quantite
    base = _euros(heures * Decimal(str(taux)))
    supplement = _euros(base * majoration_pct / 100)
    return {
        "temps_unitaire_h": float(temps),
        "heures": float(heures),
        "taux_horaire_ht": float(taux),
        "base_ht": float(base),
        "majoration_pct": float(majoration_pct),
        "majoration_ht": float(supplement),
        "montant_ht": float(base + supplement),
        "source": f"référentiel {produit.get('ref')} : {_nombre(temps)} h x {_nombre(taux)} €/h",
    }


def chiffrer_pose(lignes, produits, majorations):
    """Ajoute la pose à chaque ligne et le montant en euros de chaque majoration."""
    pct = majoration_totale(majorations)
    for ligne, produit in zip(lignes, produits):
        ligne["pose"] = pose(ligne["quantite"], produit, pct)
        ligne["pose_ht"] = ligne["pose"]["montant_ht"] if ligne["pose"] else None
        ligne["total_ligne_ht"] = (
            float(_euros(ligne["total_ht"]) + _euros(ligne["pose_ht"]))
            if ligne["pose_ht"] is not None else None
        )

    # Si une pose est inconnue, le montant des majorations l'est aussi : jamais 0 € par défaut
    if not lignes or any(l["pose"] is None for l in lignes):
        return [{**m, "montant_ht": None} for m in majorations]
    bases = sum((_euros(l["pose"]["base_ht"]) for l in lignes), Decimal("0"))
    return [
        {**m, "montant_ht": float(_euros(bases * Decimal(str(m.get("majoration_pose_pct") or 0)) / 100))}
        for m in majorations
    ]


def montants_tva(ligne):
    """TVA et TTC de la ligne (fourniture + pose), si le taux et la pose sont connus."""
    if ligne["tva"] is None or ligne["total_ligne_ht"] is None:
        ligne["montant_tva"] = ligne["total_ttc"] = None
        return
    base = _euros(ligne["total_ligne_ht"])
    montant = _euros(base * Decimal(str(ligne["tva"])) / 100)
    ligne["montant_tva"] = float(montant)
    ligne["total_ttc"] = float(base + montant)


def totaux(lignes):
    """Totaux du devis, avec la TVA ventilée par taux comme l'exige une facture.

    Tant qu'une ligne n'a pas de taux ou pas de pose, la TVA et le TTC restent vides.
    """
    fourniture = sum((_euros(l["total_ht"]) for l in lignes), Decimal("0"))
    pose_ht = sum((_euros(l["pose_ht"]) for l in lignes if l.get("pose_ht") is not None), Decimal("0"))
    pose_complete = all(l.get("pose_ht") is not None for l in lignes)
    tva_complete = all(l["tva"] is not None for l in lignes)
    complet = bool(lignes) and pose_complete and tva_complete

    bases = {}
    for ligne in lignes:
        if ligne["tva"] is not None:
            base = _euros(ligne["total_ht"]) + _euros(ligne.get("pose_ht") or 0)
            bases[ligne["tva"]] = bases.get(ligne["tva"], Decimal("0")) + base
    par_taux = [
        {"taux": taux, "base_ht": float(base), "montant_tva": float(_euros(base * Decimal(str(taux)) / 100))}
        for taux, base in sorted(bases.items())
    ]
    total_ht = fourniture + pose_ht
    total_tva = sum((Decimal(str(t["montant_tva"])) for t in par_taux), Decimal("0"))
    return {
        "fourniture_ht": float(fourniture),
        "pose_ht": float(pose_ht),
        "total_ht": float(total_ht),
        "tva_par_taux": par_taux,
        "total_tva": float(total_tva) if complet else None,
        "total_ttc": float(total_ht + total_tva) if complet else None,
        "pose_complete": pose_complete,
        "tva_complete": tva_complete,
    }


def comparer_au_forfait(lignes, forfait):
    """Compare la pose estimée au forfait habituel de Bruno, en heures et en euros.

    Le forfait est traduit en heures de travail avec le taux horaire moyen des lignes :
    Bruno voit si son forfait paie vraiment le temps du chantier.
    """
    poses = [l["pose"] for l in lignes if l.get("pose")]
    if not forfait or not poses:
        return None
    estimation = sum((_euros(p["montant_ht"]) for p in poses), Decimal("0"))
    heures = sum((Decimal(str(p["heures"])) * (1 + Decimal(str(p["majoration_pct"])) / 100)
                  for p in poses), Decimal("0"))
    taux_moyen = estimation / heures
    montant = _euros(forfait["montant_ht"])
    return {
        "forfait_ht": float(montant),
        "observe_sur": f"{forfait['devis']} devis sur {forfait['sur']}",
        "estimation_ht": float(estimation),
        "estimation_complete": len(poses) == len(lignes),
        "heures_estimees": float(heures.quantize(Decimal("0.1"), ROUND_HALF_UP)),
        "heures_payees_par_forfait": float((montant / taux_moyen).quantize(Decimal("0.1"), ROUND_HALF_UP)),
        "ecart_ht": float(estimation - montant),
    }


def message_forfait(comparaison):
    """La phrase pour Bruno : combien son forfait lui fait gagner ou perdre sur ce chantier."""
    c = comparaison
    debut = (f"Pose estimée {_texte_euros(c['estimation_ht'])} ({_nombre(c['heures_estimees'])} h"
             + ("" if c["estimation_complete"] else ", sans les produits sans temps de pose") + ")")
    forfait = (f"votre forfait habituel de {_texte_euros(c['forfait_ht'])} ({c['observe_sur']}) "
               f"paie {_nombre(c['heures_payees_par_forfait'])} h")
    if c["ecart_ht"] > 0:
        return (f"{debut} ; {forfait} : {_texte_euros(c['ecart_ht'])} de pose non payés "
                "si vous gardez le forfait. Quel montant retenir ?")
    if c["ecart_ht"] < 0:
        return (f"{debut} ; {forfait} : {_texte_euros(-c['ecart_ht'])} au-dessus de l'estimation. "
                "Quel montant retenir ?")
    return f"{debut} ; identique à votre forfait habituel."


def _texte_euros(valeur):
    return f"{valeur:,.2f} €".replace(",", " ").replace(".", ",").replace(",00 €", " €")
