"""Assemblage du pré-devis : regex + modèle, questions pour Bruno, pose, TVA et totaux.

Le modèle, le graphe et la base sont remplacés par des faux : les tests sont rapides et gratuits."""
from decimal import Decimal
from unittest.mock import Mock

import pytest

from backend.app.agent import pre_devis as module_pre_devis
from backend.app.agent.pre_devis import pre_devis


@pytest.fixture(autouse=True)
def sans_forfait_en_base(monkeypatch):
    """Les tests ne lisent pas la base : pas de forfait, sauf si un test en donne un."""
    monkeypatch.setattr(module_pre_devis, "lire_forfait_pose", lambda: None)
    monkeypatch.setattr(module_pre_devis, "lire_clients", lambda: CLIENTS)


CLIENTS = [{"id": 6, "nom": "M. et Mme Gaudin"}, {"id": 11, "nom": "Mme Pasquier"},
           {"id": 12, "nom": "SCI Les Tilleuls"}]


def tarif(**overrides):
    resultat = {
        "produit": "BAIE-ALU-240",
        "designation": "Baie coulissante alu 240",
        "prix_vente_ht": Decimal("495.00"),
        "prix_approximatif": False,
        "fournisseur": "Fournisseur",
        "mise_a_jour": None,
        "a_verifier": False,
        "ref_referentiel": "KL-BAIE-ALU-02",
        "lien_referentiel": "même type",
    }
    resultat.update(overrides)
    return resultat


def demande(**overrides):
    resultat = {
        "age_batiment_annees": 48,
        "usage": "logement",
        "lignes": [{"produit": "BAIE-ALU-240", "quantite": 2}],
        "questions": [],
    }
    resultat.update(overrides)
    return resultat


def test_brouillon_utilise_le_tarif_de_bruno_et_ne_devine_pas_la_tva():
    resultat = pre_devis(
        "Maison ancienne, deux baies coulissantes alu 240.",
        demander_fn=Mock(return_value=demande()),
        tarifs_fn=lambda: [tarif()],
        lire_fn=Mock(return_value=[
            {
                "ref": "KL-BAIE-ALU-02",
                "categorie": "Baies coulissantes",
                "regles": [{"code": "TVA-TEST", "taux_tva": 10.0}],
            }
        ]),
    )

    ligne = resultat["lignes"][0]
    assert ligne["prix_unitaire_ht"] == 495.0
    assert ligne["total_ht"] == 990.0
    assert ligne["source_prix"] == "tarifs_perso"
    # Le graphe ne donne aucune règle de taux : la TVA n'est pas inventée
    assert ligne["tva"] is None
    assert ligne["total_ttc"] is None
    assert "âge du bâtiment inconnu" in ligne["tva_raison"].lower()
    assert ligne["regles_candidates"][0]["code"] == "TVA-TEST"
    assert any("TVA de BAIE-ALU-240" in question for question in resultat["questions"])
    assert resultat["totaux"]["total_ttc"] is None


def test_modele_recoit_la_note_originale_sans_faits_reformules():
    note = "Une fenêtre PVC à deux vantaux dans un appartement."
    notes_recues = []
    resultat_modele = demande(
        age_batiment_annees=None,
        lignes=[{"produit": "FEN-PVC-2V", "quantite": 1}],
    )
    tarif_fenetre = tarif(produit="FEN-PVC-2V", designation="Fenêtre PVC 2 vantaux")

    pre_devis(
        note,
        demander_fn=lambda texte, catalogue: notes_recues.append(texte) or resultat_modele,
        tarifs_fn=lambda: [tarif_fenetre],
        lire_fn=lambda *args, **kwargs: [],
    )

    assert notes_recues == [note]


def test_un_produit_non_cite_est_ecarte_et_demande_confirmation():
    resultat = pre_devis(
        "Une fenêtre PVC à deux vantaux.",
        demander_fn=Mock(return_value=demande(
            age_batiment_annees=None,
            lignes=[
                {"produit": "FEN-PVC-2V", "quantite": 1},
                {"produit": "PF-PVC", "quantite": 2},
            ],
        )),
        tarifs_fn=lambda: [
            tarif(produit="FEN-PVC-2V", designation="Fenêtre PVC 2 vantaux"),
            tarif(produit="PF-PVC", designation="Porte-fenêtre PVC"),
        ],
        lire_fn=lambda *args, **kwargs: [],
    )

    assert [ligne["ref"] for ligne in resultat["lignes"]] == ["FEN-PVC-2V"]
    assert any("n'est pas cité dans la note" in q for q in resultat["questions"])


def test_signale_les_etapes_reelles_du_calcul():
    etapes = []
    pre_devis(
        "Maison ancienne, deux baies coulissantes alu 240.",
        demander_fn=Mock(return_value=demande()),
        tarifs_fn=lambda: [tarif()],
        lire_fn=lambda *args, **kwargs: [],
        progression_fn=etapes.append,
    )

    assert etapes == [
        "tarifs",
        "lecture_note",
        "modele",
        "referentiel",
        "pose",
        "tva",
    ]


def test_produit_inconnu_est_signale_et_non_ajoute_au_devis():
    resultat = pre_devis(
        "Installer une fenêtre spéciale.",
        demander_fn=Mock(return_value=demande(
            lignes=[{"produit": "INCONNU", "quantite": 1}]
        )),
        tarifs_fn=lambda: [tarif()],
        lire_fn=Mock(side_effect=AssertionError(
            "Neo4j ne doit pas être interrogé sans référence validée"
        )),
    )

    assert resultat["lignes"] == []
    assert any("INCONNU" in question for question in resultat["questions"])


def test_prix_approximatif_demande_confirmation():
    resultat = pre_devis(
        "Installer une baie.",
        demander_fn=Mock(return_value=demande(lignes=[
            {"produit": "BAIE-ALU-240", "quantite": 1}
        ])),
        tarifs_fn=lambda: [tarif(prix_approximatif=True)],
        lire_fn=Mock(return_value=[]),
    )

    assert resultat["lignes"][0]["prix_approximatif"] is True
    assert any("Confirmer le prix" in question for question in resultat["questions"])


def test_note_vide_refusee():
    with pytest.raises(ValueError, match="vide"):
        pre_devis(" ")


def test_quantite_invalide_refusee():
    with pytest.raises(ValueError, match="Quantité invalide"):
        pre_devis(
            "Installer une baie.",
            demander_fn=Mock(return_value=demande(lignes=[
                {"produit": "BAIE-ALU-240", "quantite": 0}
            ])),
            tarifs_fn=lambda: [tarif()],
        )


# ---------- Regex + modèle : les désaccords deviennent des questions ----------

FENETRE = {"produit": "FEN-PVC-2V", "designation": "Fenêtre PVC 2 vantaux",
           "ref_referentiel": "PVC-FEN-CONF-04"}

MAJORATION_ACCES = {"code": "MAJ-CHNT-ACCES-08", "contrainte": "ETAGE_SANS_ASCENSEUR",
                    "majoration_pose_pct": 15.0, "mention_devis": "Supplément étage",
                    "source": "CGV FFB"}


def faux_graphe(requete, **parametres):
    """Répond comme Neo4j : majorations pour les contraintes, rien pour les règles de TVA."""
    if "SE_DECLENCHE_SI" in requete:
        assert parametres["codes"] == ["ETAGE_SANS_ASCENSEUR"]
        return [MAJORATION_ACCES]
    return []


def test_pasquier_majoration_du_graphe_et_quantite_contredite():
    claude = Mock(return_value=demande(
        age_batiment_annees=None,
        lignes=[{"produit": "FEN-PVC-2V", "quantite": 3}],  # la note dit 4
    ))
    resultat = pre_devis(
        "Pasquier - appart 3e étage SANS ascenseur !!\n4 fenêtres pvc 2v, dont 1 cintrée (?? demander kpro)",
        demander_fn=claude,
        tarifs_fn=lambda: [tarif(**FENETRE)],
        lire_fn=faux_graphe,
    )

    # Le modèle reçoit la note seule; les faits sûrs restent vérifiés après son choix.
    note_envoyee = claude.call_args.args[0]
    assert note_envoyee == (
        "Pasquier - appart 3e étage SANS ascenseur !!\n"
        "4 fenêtres pvc 2v, dont 1 cintrée (?? demander kpro)"
    )
    # La majoration vient du graphe, avec son code de règle
    assert resultat["majorations"] == [{**MAJORATION_ACCES, "montant_ht": None}]
    assert resultat["chantier"]["contraintes"] == ["ETAGE_SANS_ASCENSEUR"]
    # La quantité exacte de la note est reprise lorsque le produit est unique.
    assert resultat["lignes"][0]["quantite"] == 4
    assert any("Quantité de fenetre ajustée à 4" in q for q in resultat["questions"])
    assert any("cintrée" in q for q in resultat["questions"])


def test_doublons_regroupes_et_quantite_reprise_de_la_note():
    resultat = pre_devis(
        "Client TEST. Maison construite en 1980, logement. "
        "Remplacer 2 fenêtres PVC de 120 x 135 cm chacune, pose comprise.",
        demander_fn=Mock(return_value=demande(lignes=[
            {"produit": "FEN-PVC-2V", "quantite": 2},
            {"produit": "FEN-PVC-2V", "quantite": 2},
        ])),
        tarifs_fn=lambda: [tarif(**FENETRE)],
        lire_fn=faux_graphe,
    )

    assert len(resultat["lignes"]) == 1
    assert resultat["lignes"][0]["quantite"] == 2
    assert resultat["lignes"][0]["total_ht"] == 990.0
    assert any("lignes identiques ont été regroupées" in q for q in resultat["questions"])
    assert any("Quantité de fenetre ajustée à 2" in q for q in resultat["questions"])
    assert not any("la note indique 2, le brouillon 4" in q for q in resultat["questions"])


def test_quantite_incoherente_reste_a_confirmer_si_plusieurs_produits_possibles():
    resultat = pre_devis(
        "Maison construite en 1980. Remplacer 2 fenêtres PVC.",
        demander_fn=Mock(return_value=demande(lignes=[
            {"produit": "FEN-PVC-2V", "quantite": 2},
            {"produit": "FEN-PVC-1V", "quantite": 2},
        ])),
        tarifs_fn=lambda: [
            tarif(**FENETRE),
            tarif(produit="FEN-PVC-1V", designation="Fenêtre PVC 1 vantail"),
        ],
        lire_fn=faux_graphe,
    )

    assert [ligne["quantite"] for ligne in resultat["lignes"]] == [2, 2]
    assert any("la note indique 2, le brouillon 4" in q for q in resultat["questions"])


def test_age_lu_dans_la_note_complete_le_modele():
    resultat = pre_devis(
        "Maison de 1978. Une baie coulissante alu 240.",
        demander_fn=Mock(return_value=demande(
            age_batiment_annees=None, lignes=[{"produit": "BAIE-ALU-240", "quantite": 1}])),
        tarifs_fn=lambda: [tarif()],
        lire_fn=Mock(return_value=[]),
    )
    assert resultat["age_batiment_annees"] >= 48
    assert not any("Quel âge" in q for q in resultat["questions"])
    assert resultat["majorations"] == []


def test_age_absent_de_la_note_ne_peut_pas_etre_invente_par_le_modele():
    resultat = pre_devis(
        "Appartement. Une baie coulissante alu 240.",
        demander_fn=Mock(return_value=demande(
            age_batiment_annees=0,
            lignes=[{"produit": "BAIE-ALU-240", "quantite": 1}],
        )),
        tarifs_fn=lambda: [tarif()],
        lire_fn=lambda *args, **kwargs: [],
    )

    assert resultat["age_batiment_annees"] is None


def test_tilleuls_tva_mixte_et_ouvrage_oublie():
    resultat = pre_devis(
        "SCI Tilleuls : 6 logements, 12 fen alu 1v + 6 PE\nlocal commercial au RDC",
        demander_fn=Mock(return_value=demande(
            lignes=[{"produit": "FEN-PVC-2V", "quantite": 12}])),  # les 6 PE sont oubliées
        tarifs_fn=lambda: [tarif(**FENETRE)],
        lire_fn=Mock(return_value=[]),
    )
    assert any("TVA mixte" in q for q in resultat["questions"])
    assert any("porte entree" in q and "absent du brouillon" in q for q in resultat["questions"])
    assert resultat["chantier"]["usage"] == "mixte"


# ---------- TVA décidée avec les vraies règles du graphe ----------

REGLE_VOLET = {"code": "RGE-VOLET-04", "type_regle": "tva", "seuil_operateur": ">",
               "seuil_valeur": 0.22, "taux_tva": 5.5,
               "condition": "Volets isolants avec Delta R > 0.22 m²K/W",
               "mention_devis": "Volets isolants - TVA 5,5%", "source": "CGI Annexe 4"}
CONTEXTES = [
    {"contexte": "RENOVATION_SANS_CRITERE_RGE", "code": "TVA-RENO-STD-05", "taux_tva": 10.0,
     "mention_devis": "TVA 10%", "source": "CGI Art. 279-0 bis"},
    {"contexte": "NEUF_LOCAL_PROFESSIONNEL_AGENCEMENT", "code": "TVA-NEUF-AGENC-06",
     "taux_tva": 20.0, "mention_devis": "TVA 20%", "source": "CGI Art. 256"},
]
VOLET = {"produit": "VR-ELEC", "designation": "Volet roulant électrique",
         "prix_vente_ht": Decimal("495.00"), "ref_referentiel": "VR-ELEC-SOMFY-09"}


def graphe_tva(requete, **parametres):
    if "ContexteTVA" in requete:
        return CONTEXTES
    if "APPARTIENT_A" in requete:
        return [{"ref": "VR-ELEC-SOMFY-09", "categorie": "Volets Roulants",
                 "valeur_thermique": 0.25, "mesure_thermique": "Delta R",
                 "temps_pose_h": 2.0, "taux_horaire_ht": 55.0,
                 "regles": [REGLE_VOLET]}]
    return []


def test_gaudin_pose_tva_reduite_totaux_et_attestation():
    resultat = pre_devis(
        "Mme Gaudin, maison de 1978. 3 VR élec.",
        demander_fn=Mock(return_value=demande(
            lignes=[{"produit": "VR-ELEC", "quantite": 3}])),
        tarifs_fn=lambda: [tarif(**VOLET)],
        lire_fn=graphe_tva,
    )
    ligne = resultat["lignes"][0]
    assert ligne["tva"] == 5.5 and ligne["source_tva"] == "RGE-VOLET-04"
    # Pose : 3 volets x 2 h x 55 €/h = 330 €, sans majoration
    assert ligne["pose_ht"] == 330.0 and ligne["total_ligne_ht"] == 1815.0
    # TVA 5,5 % sur fourniture + pose : 1815 x 5,5 % = 99,83 €
    assert ligne["montant_tva"] == 99.83 and ligne["total_ttc"] == 1914.83
    assert "Delta R 0,25 respecte > 0,22" in ligne["tva_raison"]
    assert resultat["totaux"] == {
        "fourniture_ht": 1485.0, "pose_ht": 330.0, "total_ht": 1815.0,
        "tva_par_taux": [{"taux": 5.5, "base_ht": 1815.0, "montant_tva": 99.83}],
        "total_tva": 99.83, "total_ttc": 1914.83,
        "pose_complete": True, "tva_complete": True,
    }
    # La performance vient du produit de référence : Bruno doit le vérifier
    assert any("fiche technique" in q for q in resultat["questions"])
    assert any("attestation" in q for q in resultat["questions"])


def test_local_commercial_au_taux_normal():
    resultat = pre_devis(
        "Local commercial, 3 VR élec.",
        demander_fn=Mock(return_value=demande(
            usage="local", lignes=[{"produit": "VR-ELEC", "quantite": 3}])),
        tarifs_fn=lambda: [tarif(**VOLET)],
        lire_fn=graphe_tva,
    )
    assert resultat["lignes"][0]["tva"] == 20.0
    assert resultat["lignes"][0]["source_tva"] == "TVA-NEUF-AGENC-06"
    assert not any("attestation" in q for q in resultat["questions"])


def test_usage_extrait_de_la_note_prevale_sur_le_modele():
    resultat = pre_devis(
        "Appartement, 3 VR élec.",
        demander_fn=Mock(return_value=demande(
            usage="local", lignes=[{"produit": "VR-ELEC", "quantite": 3}])),
        tarifs_fn=lambda: [tarif(**VOLET)],
        lire_fn=graphe_tva,
    )

    assert resultat["usage"] == "logement"
    assert resultat["lignes"][0]["tva"] != 20.0
    assert any("Le brouillon retient logement" in q for q in resultat["questions"])


def test_majoration_etage_chiffree_en_euros():
    def graphe(requete, **parametres):
        if "SE_DECLENCHE_SI" in requete:
            return [MAJORATION_ACCES]
        return graphe_tva(requete, **parametres)

    resultat = pre_devis(
        "Appart 3e étage sans ascenseur, maison de 1978. 3 VR élec.",
        demander_fn=Mock(return_value=demande(lignes=[{"produit": "VR-ELEC", "quantite": 3}])),
        tarifs_fn=lambda: [tarif(**VOLET)],
        lire_fn=graphe,
    )
    pose = resultat["lignes"][0]["pose"]
    # 330 € de pose + 15 % (étage sans ascenseur) = 379,50 €
    assert (pose["base_ht"], pose["majoration_pct"], pose["montant_ht"]) == (330.0, 15.0, 379.5)
    assert resultat["majorations"][0]["montant_ht"] == 49.5


def test_produit_sans_temps_de_pose_pas_de_total_faux():
    resultat = pre_devis(
        "Maison de 1978. 2 volets battants bois.",
        demander_fn=Mock(return_value=demande(lignes=[{"produit": "VB-BOIS", "quantite": 2}])),
        tarifs_fn=lambda: [tarif(produit="VB-BOIS", designation="Volet battant bois",
                                 prix_vente_ht=Decimal("380.00"), ref_referentiel=None,
                                 lien_referentiel="sans équivalent")],
        lire_fn=graphe_tva,
    )
    ligne = resultat["lignes"][0]
    assert ligne["pose_ht"] is None and ligne["tva"] == 10.0 and ligne["total_ttc"] is None
    assert resultat["totaux"]["total_ttc"] is None and resultat["totaux"]["pose_complete"] is False
    assert any("Combien d'heures" in q for q in resultat["questions"])


def test_affichage_lisible_du_pre_devis(capsys):
    from backend.app.agent.pre_devis import afficher
    afficher(pre_devis(
        "Mme Gaudin, maison de 1978. 3 VR élec.",
        demander_fn=Mock(return_value=demande(lignes=[{"produit": "VR-ELEC", "quantite": 3}])),
        tarifs_fn=lambda: [tarif(**VOLET)],
        lire_fn=graphe_tva,
    ))
    sortie = capsys.readouterr().out
    assert "TOTAL TTC : 1 914,83 €" in sortie


def test_forfait_de_bruno_compare_a_la_pose_estimee():
    resultat = pre_devis(
        "Maison de 1978. 3 VR élec.",
        demander_fn=Mock(return_value=demande(lignes=[{"produit": "VR-ELEC", "quantite": 3}])),
        tarifs_fn=lambda: [tarif(**VOLET)],
        lire_fn=graphe_tva,
        forfait_fn=lambda: {"montant_ht": 780.0, "devis": 3, "sur": 4},
    )
    # 6 h de pose = 330 € ; le forfait de 780 € paie 14,2 h : 450 € au-dessus
    assert resultat["pose_vs_forfait"]["heures_payees_par_forfait"] == 14.2
    assert resultat["pose_vs_forfait"]["ecart_ht"] == -450.0
    assert any("450 € au-dessus de l'estimation" in q for q in resultat["questions"])


def test_client_reconnu_dans_la_base():
    resultat = pre_devis(
        "Mme Gaudin, maison de 1978. 3 VR élec.",
        demander_fn=Mock(return_value=demande(lignes=[{"produit": "VR-ELEC", "quantite": 3}])),
        tarifs_fn=lambda: [tarif(**VOLET)],
        lire_fn=graphe_tva,
    )
    assert resultat["client"] == {"id": 6, "nom": "M. et Mme Gaudin", "connu": True, "candidats": []}
    assert not any("Nouveau client" in q or "quel client" in q.casefold() for q in resultat["questions"])


def test_quantites_contradictoires_dans_la_note_n_ecrasent_pas_le_modele():
    # Mémo vocal : 4 fenêtres ; « sur les quatre fenêtres, non pardon sur trois » parle des volets
    note = ("chez madame pasquier appart au troisième étage sans ascenseur, elle veut changer "
            "quatre fenêtres en PVC deux vantaux, et les volets roulants électriques sur les "
            "quatre fenêtres, non pardon sur trois fenêtres, l'immeuble il date de 1965")
    resultat = pre_devis(
        note,
        demander_fn=Mock(return_value=demande(
            age_batiment_annees=1965,  # le modèle confond l'année et l'âge
            lignes=[{"produit": "FEN-PVC-2V", "quantite": 4}, {"produit": "VR-ELEC", "quantite": 3}])),
        tarifs_fn=lambda: [tarif(**FENETRE), tarif(**VOLET)],
        lire_fn=graphe_tva,
    )
    quantites = {l["ref"]: l["quantite"] for l in resultat["lignes"]}
    assert quantites == {"FEN-PVC-2V": 4, "VR-ELEC": 3}  # pas 11 fenêtres
    assert not any("ajustée" in q for q in resultat["questions"])
    assert not any("plusieurs quantités de fenetre" in q for q in resultat["questions"])
    assert not any("1965 ans" in q for q in resultat["questions"])
    assert resultat["age_batiment_annees"] >= 61


FENETRE_ALU = {"produit": "FEN-ALU-1V", "designation": "Fenêtre alu 1 vantail",
               "prix_vente_ht": Decimal("540.00"), "ref_referentiel": None,
               "lien_referentiel": "sans équivalent"}


def test_mauvais_materiau_propose_par_le_modele_ecarte():
    # Note Hamon : fenêtres en PVC et en bois ; « alu » n'est cité que pour la baie
    resultat = pre_devis(
        "M. Hamon, maison de 1985. salon : 1 baie alu 240\n"
        "séjour : 2 fenetres PVC 2 vantaux\nchambres : 2 fenêtres pvc 2v",
        demander_fn=Mock(return_value=demande(lignes=[
            {"produit": "FEN-ALU-1V", "quantite": 4}, {"produit": "FEN-PVC-2V", "quantite": 1}])),
        tarifs_fn=lambda: [tarif(**FENETRE), tarif(**FENETRE_ALU)],
        lire_fn=graphe_tva,
    )
    assert [l["ref"] for l in resultat["lignes"]] == ["FEN-PVC-2V"]
    assert any("4 × Fenêtre alu 1 vantail" in q and "Ligne écartée" in q for q in resultat["questions"])


def test_materiau_non_precise_ne_bloque_pas():
    resultat = pre_devis(
        "Maison de 1985. 2 fenêtres 1 vantail",
        demander_fn=Mock(return_value=demande(lignes=[{"produit": "FEN-ALU-1V", "quantite": 2}])),
        tarifs_fn=lambda: [tarif(**FENETRE_ALU)],
        lire_fn=graphe_tva,
    )
    assert [l["ref"] for l in resultat["lignes"]] == ["FEN-ALU-1V"]


def test_recapitulatif_fait_foi_quand_le_modele_lit_deux_fois():
    # Transcription réelle de Whisper : correction « 4… 3 fenêtres » puis récapitulatif
    note = ("Visite chez Mme Pasquier, appartement 3ème étage sans ascenseur, immeuble 1975. "
            "Changer 4 fenêtres PVC, 2 vantaux, 3 fenêtres, seulement la salle de bain, on la garde. "
            "Il y a aussi porte-fenêtres PVC pour le balcon, volet roulant électrique sur 3 fenêtres. "
            "Fini en mars de préférence, je répète 3 fenêtres PVC, 1 porte-fenêtre, 3 volets roulants.")
    porte_fenetre = {"produit": "PF-PVC", "designation": "Porte-fenêtre PVC",
                     "prix_vente_ht": Decimal("890.00"), "ref_referentiel": "PVC-PORTE-FEN-05"}
    # Le modèle a lu les produits deux fois (note + récapitulatif), et redemande l'âge
    resultat = pre_devis(
        note,
        demander_fn=Mock(return_value=demande(
            age_batiment_annees=None,
            questions=["Quelle est l'année de construction de l'immeuble ?", "Quel est l'usage de l'immeuble ?",
                       "Quelle est la quantité de fenêtres PVC à changer ?",
                       "Il y a-t-il une erreur dans le nombre de fenêtres PVC à remplacer ?"],
            lignes=[{"produit": "FEN-PVC-2V", "quantite": 4}, {"produit": "PF-PVC", "quantite": 1},
                    {"produit": "VR-ELEC", "quantite": 3}, {"produit": "FEN-PVC-2V", "quantite": 3},
                    {"produit": "PF-PVC", "quantite": 1}, {"produit": "VR-ELEC", "quantite": 3}])),
        tarifs_fn=lambda: [tarif(**FENETRE), tarif(**porte_fenetre), tarif(**VOLET)],
        lire_fn=graphe_tva,
    )
    quantites = {l["ref"]: l["quantite"] for l in resultat["lignes"]}
    assert quantites == {"FEN-PVC-2V": 3, "PF-PVC": 1, "VR-ELEC": 3}  # pas 7, 2 et 6
    assert any("d'après le récapitulatif" in q and "en comptait 7" in q for q in resultat["questions"])
    assert not any("plusieurs quantités de fenetre" in q for q in resultat["questions"])
    assert not any("a répété le produit" in q for q in resultat["questions"])
    assert not any("année de construction" in q or "usage de l'immeuble" in q for q in resultat["questions"])
    assert not any("quantité de fenêtres PVC" in q or "nombre de fenêtres" in q for q in resultat["questions"])
    assert resultat["age_batiment_annees"] >= 51


def test_recapitulatif_par_materiau_quand_deux_produits_du_meme_type():
    # Le modèle a mal compté les fenêtres PVC ; le récapitulatif donne 4 PVC et 1 bois
    note = ("séjour : 2 fenetres PVC 2 vantaux\ncuisine : 1 fenêtre bois 2 vantaux\n"
            "chambres : 3 fenêtres pvc 2v aussi, non en fait 2\n"
            "je répète : 4 fen pvc, 1 fen bois")
    bois = {"produit": "FEN-BOIS-2V", "designation": "Fenêtre bois 2 vantaux",
            "prix_vente_ht": Decimal("700.00"), "ref_referentiel": "BOIS-FEN-01"}
    resultat = pre_devis(
        note,
        demander_fn=Mock(return_value=demande(lignes=[{"produit": "FEN-PVC-2V", "quantite": 1},
                                                      {"produit": "FEN-BOIS-2V", "quantite": 1}])),
        tarifs_fn=lambda: [tarif(**FENETRE), tarif(**bois)],
        lire_fn=graphe_tva,
    )
    quantites = {l["ref"]: l["quantite"] for l in resultat["lignes"]}
    assert quantites == {"FEN-PVC-2V": 4, "FEN-BOIS-2V": 1}
    assert any("FEN-PVC-2V : 4 retenu(s)" in q for q in resultat["questions"])


def test_note_sans_aucun_ouvrage_refusee_avec_un_message_clair():
    with pytest.raises(ValueError, match="Aucun produit du catalogue"):
        pre_devis(
            "Rappeler M. Drouet lundi pour fixer un rendez-vous.",
            demander_fn=Mock(return_value=demande(lignes=[])),
            tarifs_fn=lambda: [tarif()],
            lire_fn=graphe_tva,
        )


def test_questions_du_modele_sur_l_age_et_l_usage_jamais_en_double():
    resultat = pre_devis(
        "Installer une baie.",
        demander_fn=Mock(return_value=demande(
            age_batiment_annees=None, usage="inconnu",
            questions=["Quel est l'âge du bâtiment en années ?", "Quel est l'usage du bâtiment ?"],
            lignes=[{"produit": "BAIE-ALU-240", "quantite": 1}])),
        tarifs_fn=lambda: [tarif()],
        lire_fn=graphe_tva,
    )
    questions = resultat["questions"]
    assert "Quel âge a le bâtiment ?" in questions  # la question du code reste
    assert not any("en années" in q or "usage du bâtiment ?" in q for q in questions)
