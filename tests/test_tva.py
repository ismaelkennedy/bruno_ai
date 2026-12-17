"""Arbre de décision de la TVA, avec les vraies règles du référentiel."""
from backend.app.agent.tva import decider, totaux

RGE_FEN = {"code": "RGE-FEN-01", "type_regle": "tva", "seuil_operateur": "<=", "seuil_valeur": 1.3,
           "taux_tva": 5.5, "condition": "logement > 2 ans avec Uw <= 1.30 W/m²K et Sw >= 0.3"}
RGE_VOLET = {"code": "RGE-VOLET-04", "type_regle": "tva", "seuil_operateur": ">", "seuil_valeur": 0.22,
             "taux_tva": 5.5, "condition": "Delta R > 0.22 m²K/W"}
CONTEXTES = {
    "RENOVATION_SANS_CRITERE_RGE": {"code": "TVA-RENO-STD-05", "taux_tva": 10.0},
    "NEUF_LOCAL_PROFESSIONNEL_AGENCEMENT": {"code": "TVA-NEUF-AGENC-06", "taux_tva": 20.0},
}


def produit(ref, categorie, valeur, mesure, regles):
    return {"ref": ref, "categorie": categorie, "valeur_thermique": valeur,
            "mesure_thermique": mesure, "regles": regles}


FENETRE_PVC = produit("PVC-FEN-CONF-04", "Fenêtres PVC", 1.15, "Uw", [RGE_FEN])
VOLET_SOLAIRE = produit("VR-SOLAIRE-BUB-08", "Volets Roulants", 0.22, "Delta R", [RGE_VOLET])
DRESSING = produit("AGENC-DRESSING-10", "Agencement sur mesure", None, None, [])


def tva(age=48, usage="logement", prod=FENETRE_PVC, contextes=CONTEXTES, lien="même type"):
    return decider(age=age, usage=usage, produit=prod, regles_contexte=contextes,
                   lien_referentiel=lien)


def test_logement_ancien_et_produit_performant_taux_reduit():
    d = tva()
    assert (d["tva"], d["source_tva"]) == (5.5, "RGE-FEN-01")
    assert "Uw 1,15 respecte ≤ 1,3" in d["tva_raison"]
    # même type seulement : la fiche du produit posé doit le confirmer, et le Sw n'est pas connu
    assert "produit de référence PVC-FEN-CONF-04" in d["tva_a_confirmer"][0]
    assert "Sw >= 0.3" in d["tva_a_confirmer"][1]


def test_meme_produit_rien_a_verifier_sur_la_performance():
    d = tva(lien="même produit")
    assert len(d["tva_a_confirmer"]) == 1 and "RGE-FEN-01" in d["tva_a_confirmer"][0]


def test_seuil_strict_non_atteint_taux_intermediaire():
    d = tva(prod=VOLET_SOLAIRE)  # 0,22 n'est pas > 0,22
    assert (d["tva"], d["source_tva"]) == (10.0, "TVA-RENO-STD-05")
    assert "ne respecte pas" in d["tva_raison"]


def test_sans_preuve_de_performance_jamais_5_5():
    d = tva(prod=None, lien="sans équivalent")
    assert d["tva"] == 10.0
    assert "5,5 %" in d["tva_a_confirmer"][0]


def test_taux_normal_local_agencement_logement_recent():
    assert tva(usage="local")["tva"] == 20.0
    assert tva(prod=DRESSING)["tva"] == 20.0
    assert tva(age=1)["tva"] == 20.0


def test_cas_douteux_sans_taux():
    assert tva(age=None)["tva"] is None
    assert tva(age=2)["tva"] is None
    assert tva(usage="inconnu")["tva"] is None


def test_chantier_mixte_donne_les_deux_possibilites():
    d = tva(usage="mixte")
    assert d["tva"] is None
    assert "5,5 % (RGE-FEN-01)" in d["tva_raison"] and "20 %" in d["tva_raison"]


def test_regle_absente_du_graphe_pas_de_taux_invente():
    d = tva(usage="local", contextes={})
    assert d["tva"] is None and "introuvable" in d["tva_raison"]


def test_totaux_ventiles_par_taux():
    lignes = [{"total_ht": 1000.0, "tva": 5.5}, {"total_ht": 200.0, "tva": 20.0},
              {"total_ht": 300.0, "tva": 5.5}]
    t = totaux(lignes)
    assert t["tva_par_taux"] == [{"taux": 5.5, "base_ht": 1300.0, "montant_tva": 71.5},
                                 {"taux": 20.0, "base_ht": 200.0, "montant_tva": 40.0}]
    assert (t["total_ht"], t["total_tva"], t["total_ttc"]) == (1500.0, 111.5, 1611.5)


def test_totaux_incomplets_pas_de_ttc_faux():
    t = totaux([{"total_ht": 1000.0, "tva": 5.5}, {"total_ht": 500.0, "tva": None}])
    assert t["total_ttc"] is None and t["tva_complete"] is False
