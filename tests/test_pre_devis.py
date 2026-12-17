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
