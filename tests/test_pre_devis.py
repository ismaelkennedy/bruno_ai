from decimal import Decimal
from unittest.mock import Mock

import pytest

from backend.app.agent.pre_devis import pre_devis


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
    assert "introuvable dans le graphe" in ligne["tva_raison"]
    assert ligne["regles_candidates"][0]["code"] == "TVA-TEST"
    assert any("TVA de BAIE-ALU-240" in question for question in resultat["questions"])
    assert resultat["totaux"]["total_ttc"] is None


def test_produit_inconnu_est_signale_et_non_ajoute_au_devis():
    resultat = pre_devis(
        "Installer un produit inexistant.",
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


# ---------- Regex + Claude : les désaccords deviennent des questions ----------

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

    # Claude a reçu les informations sûres lues par les regex
    note_envoyee = claude.call_args.args[0]
    assert "Étage : 3." in note_envoyee and "Sans ascenseur." in note_envoyee
    # La majoration vient du graphe, avec son code de règle
    assert resultat["majorations"] == [MAJORATION_ACCES]
    assert resultat["chantier"]["contraintes"] == ["ETAGE_SANS_ASCENSEUR"]
    # Le désaccord sur la quantité est une question, pas un choix
    assert any("la note indique 4, le brouillon 3" in q for q in resultat["questions"])
    assert any("cintrée" in q for q in resultat["questions"])


def test_age_lu_dans_la_note_complete_claude():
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
                 "regles": [REGLE_VOLET]}]
    return []


def test_gaudin_tva_reduite_avec_totaux_et_attestation():
    resultat = pre_devis(
        "Mme Gaudin, maison de 1978. 3 VR élec.",
        demander_fn=Mock(return_value=demande(
            lignes=[{"produit": "VR-ELEC", "quantite": 3}])),
        tarifs_fn=lambda: [tarif(**VOLET)],
        lire_fn=graphe_tva,
    )
    ligne = resultat["lignes"][0]
    assert ligne["tva"] == 5.5 and ligne["source_tva"] == "RGE-VOLET-04"
    assert ligne["montant_tva"] == 81.68 and ligne["total_ttc"] == 1566.68
    assert "Delta R 0,25 respecte > 0,22" in ligne["tva_raison"]
    assert resultat["totaux"] == {
        "total_ht": 1485.0,
        "tva_par_taux": [{"taux": 5.5, "base_ht": 1485.0, "montant_tva": 81.68}],
        "total_tva": 81.68, "total_ttc": 1566.68, "tva_complete": True,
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
