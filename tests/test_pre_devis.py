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
    assert ligne["tva"] is None
    assert ligne["regles_candidates"][0]["code"] == "TVA-TEST"
    assert any("Confirmer la TVA" in question for question in resultat["questions"])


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
