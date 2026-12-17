"""Pose, majorations en euros et totaux du pré-devis."""
from decimal import Decimal

from backend.app.agent.chiffrage import (
    chiffrer_pose, comparer_au_forfait, message_forfait, montants_tva, pose, totaux,
)

FENETRE = {"ref": "PVC-FEN-CONF-04", "temps_pose_h": 2.0, "taux_horaire_ht": 55.0}
DEPOSE = {"code": "MAJ-CHNT-DEPOSE-07", "majoration_pose_pct": 25.0}
ACCES = {"code": "MAJ-CHNT-ACCES-08", "majoration_pose_pct": 15.0}


def test_pose_temps_x_quantite_x_taux_horaire():
    p = pose(4, FENETRE)
    assert (p["heures"], p["base_ht"], p["montant_ht"]) == (8.0, 440.0, 440.0)
    assert p["source"] == "référentiel PVC-FEN-CONF-04 : 2 h x 55 €/h"


def test_majorations_additionnees_et_chiffrees():
    lignes = [{"quantite": 4, "total_ht": 2448.0}]
    majorations = chiffrer_pose(lignes, [FENETRE], [DEPOSE, ACCES])
    # 440 € + 40 % = 616 €
    assert lignes[0]["pose"]["majoration_pct"] == 40.0 and lignes[0]["pose_ht"] == 616.0
    assert [m["montant_ht"] for m in majorations] == [110.0, 66.0]
    assert lignes[0]["total_ligne_ht"] == 3064.0


def test_sans_temps_de_pose_la_pose_reste_inconnue():
    assert pose(2, None) is None
    assert pose(2, {"ref": "X", "temps_pose_h": None, "taux_horaire_ht": 55.0}) is None


def test_tva_sur_fourniture_et_pose():
    ligne = {"tva": 10.0, "total_ligne_ht": 1000.0}
    montants_tva(ligne)
    assert (ligne["montant_tva"], ligne["total_ttc"]) == (100.0, 1100.0)


def test_totaux_ventiles_par_taux():
    lignes = [{"total_ht": 1000.0, "pose_ht": 200.0, "tva": 5.5},
              {"total_ht": 300.0, "pose_ht": 100.0, "tva": 20.0}]
    t = totaux(lignes)
    assert t["tva_par_taux"] == [{"taux": 5.5, "base_ht": 1200.0, "montant_tva": 66.0},
                                 {"taux": 20.0, "base_ht": 400.0, "montant_tva": 80.0}]
    assert (t["fourniture_ht"], t["pose_ht"], t["total_ht"]) == (1300.0, 300.0, 1600.0)
    assert (t["total_tva"], t["total_ttc"]) == (146.0, 1746.0)


def test_totaux_incomplets_pas_de_ttc_faux():
    t = totaux([{"total_ht": 1000.0, "pose_ht": 200.0, "tva": 5.5},
                {"total_ht": 500.0, "pose_ht": None, "tva": 10.0}])
    assert t["total_ttc"] is None and t["pose_complete"] is False
    t = totaux([{"total_ht": 1000.0, "pose_ht": 200.0, "tva": None}])
    assert t["total_ttc"] is None and t["tva_complete"] is False


def test_majoration_inconnue_si_une_pose_est_inconnue():
    lignes = [{"quantite": 4, "total_ht": 2448.0}, {"quantite": 2, "total_ht": 760.0}]
    majorations = chiffrer_pose(lignes, [FENETRE, None], [ACCES])
    assert majorations[0]["montant_ht"] is None


FORFAIT = {"montant_ht": 780.0, "devis": 3, "sur": 4}


def test_forfait_trop_bas_pour_le_chantier():
    # 4 fenêtres au 3e sans ascenseur : 8 h + 15 % = 9,2 h = 506 € ; 10 fenêtres = 23 h = 1 265 €
    lignes = [{"quantite": 10, "total_ht": 6120.0}]
    chiffrer_pose(lignes, [FENETRE], [ACCES])
    c = comparer_au_forfait(lignes, FORFAIT)
    assert (c["heures_estimees"], c["estimation_ht"], c["heures_payees_par_forfait"]) == (23.0, 1265.0, 14.2)
    assert c["ecart_ht"] == 485.0
    assert "485 € de pose non payés" in message_forfait(c)


def test_pas_de_comparaison_sans_forfait_ni_pose():
    lignes = [{"quantite": 2, "total_ht": 760.0}]
    chiffrer_pose(lignes, [None], [])
    assert comparer_au_forfait(lignes, FORFAIT) is None
    assert comparer_au_forfait([{"pose": {"montant_ht": 1}}], None) is None
