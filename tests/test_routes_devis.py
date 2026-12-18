"""Fiche détaillée des devis historiques sans base réelle."""
from datetime import date

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.routes import devis as routes

client = TestClient(app)

DEVIS = {
    "numero": "D2026-006",
    "numero_origine": "006",
    "client_id": 14,
    "client": "Mme Nguyen",
    "date_devis": date(2026, 11, 30),
    "annee_supposee": False,
    "ville": "Angers",
    "objet": "Baie coulissante alu 240",
    "montant_ht": 16980.0,
    "tva": 20.0,
    "statut": "relancé",
    "statut_origine": "relancé",
    "statut_propose": None,
    "relance": True,
    "doublon_possible": False,
    "remarque": "Rappeler le client.",
}


def test_liste_tous_les_devis_du_suivi(monkeypatch):
    rows = [
        {
            "numero": "D2026-006",
            "client": "Mme Nguyen",
            "ville": "Angers",
            "objet": "Baie coulissante alu",
            "montant_ht": 16980.0,
            "statut": "relancé",
            "date_devis": date(2026, 11, 30),
        },
        {
            "numero": "D2026-001",
            "client": "Mme Pasquier",
            "ville": None,
            "objet": None,
            "montant_ht": 7920.0,
            "statut": "signé",
            "date_devis": date(2026, 11, 28),
        },
    ]
    monkeypatch.setattr(routes, "lire", lambda requete, parametres=None: rows)

    reponse = client.get("/devis")

    assert reponse.status_code == 200
    assert len(reponse.json()) == 2
    assert reponse.json()[0]["numero"] == "D2026-006"
    assert reponse.json()[1]["statut"] == "signé"


def test_detail_devis_retourne_toutes_les_donnees_et_les_lignes_pdf(monkeypatch):
    def lire(requete, parametres=None):
        if "FROM devis d" in requete:
            return [DEVIS]
        if "FROM devis_pdf\n" in requete:
            return [{
                "fichier": "D2026-006.pdf",
                "total_ht": 16980.0,
                "tva": 20.0,
                "montant_tva": 3396.0,
                "total_ttc": 20376.0,
                "pose_ht": 2200.0,
                "pose_a_verifier": False,
                "attestation_tva": "Non requise",
                "numero_deja_dans_suivi": True,
            }]
        if "FROM devis_pdf_lignes" in requete:
            return [{
                "ligne": 1,
                "designation": "Baie coulissante alu 240",
                "quantite": 2,
                "prix_unitaire_ht": 7390.0,
                "total_ht": 14780.0,
            }]
        raise AssertionError(f"Requête inattendue : {requete}")

    monkeypatch.setattr(routes, "lire", lire)

    reponse = client.get("/devis/D2026-006")

    assert reponse.status_code == 200
    assert reponse.json()["client"] == "Mme Nguyen"
    assert reponse.json()["statut"] == "relancé"
    assert reponse.json()["remarque"] == "Rappeler le client."
    assert reponse.json()["pdf_sources"][0]["fichier"] == "D2026-006.pdf"
    assert reponse.json()["pdf_sources"][0]["lignes"][0]["quantite"] == 2


def test_detail_devis_absent_retourne_404(monkeypatch):
    monkeypatch.setattr(routes, "lire", lambda requete, parametres=None: [])

    assert client.get("/devis/ABSENT").status_code == 404
