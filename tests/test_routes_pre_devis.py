"""Routes du pré-devis et du référentiel, sans base, sans graphe et sans modèle d'IA (faux branchés)."""
import json
from copy import deepcopy
from datetime import datetime
from uuid import UUID

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.rag.referentiel import documents, repondre
from backend.app.routes import pre_devis as routes
from backend.app.routes import referentiel as routes_referentiel
from backend.app.schemas.pre_devis import LigneDecidee

ID = UUID("11111111-1111-1111-1111-111111111111")

LIGNE = {"ref": "VR-ELEC", "designation": "Volet roulant électrique", "quantite": 3,
         "prix_unitaire_ht": 495.0, "total_ht": 1485.0, "source_prix": "tarifs_perso",
         "prix_approximatif": True, "prix_a_verifier": False, "ref_referentiel": "VR-ELEC-SOMFY-09",
         "lien_referentiel": "même type", "regles_candidates": [], "tva": 5.5,
         "source_tva": "RGE-VOLET-04", "pose_ht": 330.0, "total_ligne_ht": 1815.0}
BROUILLON = {
    "statut": "brouillon", "client": {"id": 6, "nom": "M. et Mme Gaudin", "connu": True, "candidats": []},
    "age_batiment_annees": 48, "usage": "logement", "lignes": [LIGNE], "majorations": [],
    "totaux": {"total_ht": 1815.0, "total_ttc": 1914.83}, "pose_vs_forfait": None,
    "chantier": {}, "ouvrages_lus": {}, "questions": ["Confirmer le prix du produit VR-ELEC avant envoi."],
}


class FausseConnexion:
    """Remplace la base : garde les requêtes et rend la ligne demandée."""
    def __init__(self, ligne=None):
        self.ligne, self.requetes = ligne, []

    def execute(self, requete, parametres=None):
        self.requetes.append((" ".join(requete.split()), parametres))
        return self

    def fetchone(self):
        return self.ligne


@pytest.fixture
def client():
    return TestClient(app)  # sans « with » : la vraie base n'est pas ouverte


def test_post_pre_devis_enregistre_et_repond_au_format_du_front(client, monkeypatch):
    connexion = FausseConnexion({"id": ID})
    monkeypatch.setattr(routes, "calculer_pre_devis", lambda note: BROUILLON)
    monkeypatch.setattr(routes.db, "ecrire", lambda fonction: fonction(connexion))

    reponse = client.post("/pre-devis", json={"note": "Mme Gaudin, maison 1978, 3 VR élec"})

    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["id"] == str(ID) and corps["statut"] == "brouillon"
    assert corps["note"] == "Mme Gaudin, maison 1978, 3 VR élec"
    assert corps["client"] == "M. et Mme Gaudin"  # le front attend un nom
    assert corps["lignes"][0]["tva"] == 5.5 and corps["totaux"]["total_ttc"] == 1914.83
    # Le brouillon et sa ligne proposée sont enregistrés
    assert connexion.requetes[0][0].startswith("INSERT INTO pre_devis (")
    assert connexion.requetes[1][1][1:3] == ("proposée", 1)


def test_get_liste_pre_devis_retourne_les_statuts_et_totaux(client, monkeypatch):
    monkeypatch.setattr(
        routes.db,
        "lire",
        lambda requete, parametres=None: [{
            "id": str(ID),
            "client": "M. et Mme Gaudin",
            "statut": "brouillon",
            "cree_le": datetime(2026, 12, 17),
            "modifie_le": datetime(2026, 12, 17),
            "total_ht": 1815.0,
            "total_ttc": 1914.83,
        }],
    )

    reponse = client.get("/pre-devis?statut=brouillon")

    assert reponse.status_code == 200
    assert reponse.json()[0]["id"] == str(ID)
    assert reponse.json()[0]["statut"] == "brouillon"
    assert reponse.json()[0]["total_ht"] == 1815.0


def test_get_pre_devis_rouvre_le_brouillon_enregistre(client, monkeypatch):
    monkeypatch.setattr(
        routes.db,
        "lire",
        lambda requete, parametres=None: [{
            "statut": "brouillon",
            "brouillon": deepcopy(BROUILLON),
            "note": "Mme Gaudin, maison 1978, 3 VR élec",
        }],
    )

    reponse = client.get(f"/pre-devis/{ID}")

    assert reponse.status_code == 200
    assert reponse.json()["id"] == str(ID)
    assert reponse.json()["client"] == "M. et Mme Gaudin"
    assert reponse.json()["statut"] == "brouillon"
    assert reponse.json()["note"] == "Mme Gaudin, maison 1978, 3 VR élec"
    assert reponse.json()["lignes"][0]["pose_ht"] == 330.0


def test_get_pre_devis_absent_retourne_404(client, monkeypatch):
    monkeypatch.setattr(routes.db, "lire", lambda requete, parametres=None: [])

    assert client.get(f"/pre-devis/{ID}").status_code == 404


def test_patch_enregistre_les_corrections_du_brouillon(client, monkeypatch):
    connexion = FausseConnexion({
        "statut": "brouillon",
        "brouillon": deepcopy(BROUILLON),
    })
    monkeypatch.setattr(routes.db, "ecrire", lambda fonction: fonction(connexion))

    reponse = client.patch(
        f"/pre-devis/{ID}",
        json={"lignes": [{
            "ref": "VR-ELEC",
            "designation": "Volet roulant électrique",
            "quantite": 4,
            "prix_unitaire_ht": 480,
            "tva": 10,
            "source_tva": "choix de Bruno",
        }]},
    )

    assert reponse.status_code == 200
    ligne = reponse.json()["lignes"][0]
    assert (ligne["quantite"], ligne["total_ht"], ligne["pose_ht"]) == (4, 1920, 440)
    assert reponse.json()["totaux"]["total_ht"] == 2360
    assert reponse.json()["totaux"]["total_ttc"] == 2596
    assert any("UPDATE pre_devis" in requete for requete, _ in connexion.requetes)


def test_patch_refuse_de_modifier_un_pre_devis_deja_decide(client, monkeypatch):
    connexion = FausseConnexion({
        "statut": "validé",
        "brouillon": deepcopy(BROUILLON),
    })
    monkeypatch.setattr(routes.db, "ecrire", lambda fonction: fonction(connexion))

    reponse = client.patch(
        f"/pre-devis/{ID}",
        json={"lignes": [{
            "ref": "VR-ELEC",
            "designation": "Volet roulant électrique",
            "quantite": 3,
            "prix_unitaire_ht": 495,
            "tva": 5.5,
            "source_tva": "RGE-VOLET-04",
        }]},
    )

    assert reponse.status_code == 409


def test_patch_accepte_une_ligne_manuelle(client, monkeypatch):
    connexion = FausseConnexion({
        "statut": "brouillon",
        "brouillon": deepcopy(BROUILLON),
        "note": "Mme Gaudin, maison 1978",
    })
    monkeypatch.setattr(routes.db, "ecrire", lambda fonction: fonction(connexion))

    reponse = client.patch(
        f"/pre-devis/{ID}",
        json={"lignes": [
            {
                "ref": "VR-ELEC",
                "designation": "Volet roulant électrique",
                "quantite": 3,
                "prix_unitaire_ht": 495,
                "tva": 5.5,
                "source_tva": "RGE-VOLET-04",
            },
            {
                "ref": "MANUEL-123",
                "designation": "Déplacement supplémentaire",
                "quantite": 1,
                "prix_unitaire_ht": 80,
                "tva": 20,
                "source_tva": "choix de Bruno",
            },
        ]},
    )

    assert reponse.status_code == 200
    ligne = reponse.json()["lignes"][1]
    assert ligne["ref"] == "MANUEL-123"
    assert ligne["designation"] == "Déplacement supplémentaire"
    assert ligne["source_prix"] == "saisie Bruno"
    assert ligne["prix_a_verifier"] is True
    assert ligne["pose_ht"] is None
    assert reponse.json()["note"] == "Mme Gaudin, maison 1978"


def test_post_pre_devis_flux_transmet_les_etapes_et_le_resultat(client, monkeypatch):
    connexion = FausseConnexion({"id": ID})

    def calculer(note, progression_fn=None):
        progression_fn("tarifs")
        progression_fn("modele")
        return BROUILLON

    monkeypatch.setattr(routes, "calculer_pre_devis", calculer)
    monkeypatch.setattr(routes.db, "ecrire", lambda fonction: fonction(connexion))

    reponse = client.post(
        "/pre-devis/progression",
        json={"note": "Note fictive"},
    )

    assert reponse.status_code == 200
    assert reponse.headers["content-type"].startswith("text/event-stream")
    evenements = [
        json.loads(ligne.removeprefix("data: "))
        for ligne in reponse.text.splitlines()
        if ligne.startswith("data: ")
    ]
    assert [e["etape"] for e in evenements if e["type"] == "etape"] == [
        "tarifs", "modele", "enregistrement",
    ]
    assert evenements[-1]["type"] == "resultat"
    assert evenements[-1]["pre_devis"]["id"] == str(ID)
    assert evenements[-1]["pre_devis"]["note"] == "Note fictive"


def test_post_pre_devis_note_vide_refusee(client):
    assert client.post("/pre-devis", json={"note": ""}).status_code == 422


def test_photo_est_transcrite_par_le_modele_local(client, monkeypatch):
    monkeypatch.setattr(routes, "lire_note_image", lambda image: "Deux fenêtres PVC.")

    reponse = client.post(
        "/pre-devis/lire-photo",
        files={"image": ("note.jpg", b"image-test", "image/jpeg")},
    )

    assert reponse.status_code == 200
    assert reponse.json() == {"note": "Deux fenêtres PVC."}


def test_photo_refuse_un_format_non_pris_en_charge(client):
    reponse = client.post(
        "/pre-devis/lire-photo",
        files={"image": ("note.gif", b"image-test", "image/gif")},
    )

    assert reponse.status_code == 415


def test_audio_est_transcrit_localement(client, monkeypatch):
    recus = []
    monkeypatch.setattr(routes, "lire_clients", lambda: [{"id": 1, "nom": "Mme Pasquier"}])
    monkeypatch.setattr(
        routes, "transcrire_audio_local",
        lambda audio, suffixe, clients: recus.append(clients) or "Deux fenêtres PVC.",
    )

    reponse = client.post(
        "/pre-devis/transcrire-audio",
        files={"audio": ("note.webm", b"audio-test", "audio/webm")},
    )

    assert reponse.status_code == 200
    assert reponse.json() == {"note": "Deux fenêtres PVC."}
    assert recus == [["Mme Pasquier"]]  # les noms des clients aident Whisper


def test_audio_transcrit_meme_sans_base(client, monkeypatch):
    def base_coupee():
        raise OSError("base injoignable")

    monkeypatch.setattr(routes, "lire_clients", base_coupee)
    monkeypatch.setattr(routes, "transcrire_audio_local", lambda audio, suffixe, clients: "Ok.")
    reponse = client.post(
        "/pre-devis/transcrire-audio",
        files={"audio": ("note.webm", b"audio-test", "audio/webm")},
    )
    assert reponse.json() == {"note": "Ok."}


def test_post_pre_devis_cle_claude_absente_message_clair(client, monkeypatch):
    def sans_cle(note):
        raise RuntimeError("ANTHROPIC_API_KEY manque dans le fichier .env du projet")
    monkeypatch.setattr(routes, "calculer_pre_devis", sans_cle)
    reponse = client.post("/pre-devis", json={"note": "3 VR"})
    assert reponse.status_code == 503 and "ANTHROPIC_API_KEY" in reponse.json()["detail"]


def ligne_bruno(**champs):
    return LigneDecidee(**{**LIGNE, **champs})


def test_validation_recalcule_montants_et_pose_si_quantite_changee():
    lignes, totaux, avertissements = routes.valider_lignes(
        [ligne_bruno(quantite=4, prix_unitaire_ht=480.0)], [LIGNE])
    # 4 x 480 = 1 920 € ; pose 330 € pour 3 -> 440 € pour 4 ; TVA 5,5 % sur 2 360 €
    assert (lignes[0]["total_ht"], lignes[0]["pose_ht"]) == (1920.0, 440.0)
    assert (totaux["total_ht"], totaux["total_tva"], totaux["total_ttc"]) == (2360.0, 129.8, 2489.8)
    assert avertissements == []


def test_validation_refusee_sans_tva():
    with pytest.raises(HTTPException) as erreur:
        routes.valider_lignes([ligne_bruno(tva=None)], [LIGNE])
    assert erreur.value.status_code == 422 and "VR-ELEC" in erreur.value.detail


def test_validation_ligne_ajoutee_sans_pose_signalee():
    lignes, totaux, avertissements = routes.valider_lignes(
        [ligne_bruno(ref="VB-BOIS", designation="Volet battant bois", quantite=2,
                     prix_unitaire_ht=380.0, tva=10.0)], [LIGNE])
    assert lignes[0]["pose_ht"] is None and lignes[0]["source_tva"] == "RGE-VOLET-04"
    assert totaux["total_ttc"] == 836.0
    assert "Pose de VB-BOIS non chiffrée" in avertissements[0]


def test_decision_valider_puis_impossible_de_redecider(client, monkeypatch):
    connexion = FausseConnexion({"statut": "brouillon", "brouillon": BROUILLON})
    monkeypatch.setattr(routes.db, "ecrire", lambda fonction: fonction(connexion))
    corps = {"decision": "valider", "lignes": [LIGNE]}

    reponse = client.post(f"/pre-devis/{ID}/decision", json=corps)
    assert reponse.status_code == 200
    assert reponse.json()["statut"] == "validé" and reponse.json()["totaux"]["total_ttc"] == 1914.83
    assert any(r[0].startswith("UPDATE pre_devis SET statut = 'validé'") for r in connexion.requetes)

    connexion.ligne = {"statut": "validé", "brouillon": BROUILLON}
    assert client.post(f"/pre-devis/{ID}/decision", json=corps).status_code == 409


def test_decision_rejeter_et_pre_devis_inconnu(client, monkeypatch):
    connexion = FausseConnexion({"statut": "brouillon", "brouillon": BROUILLON})
    monkeypatch.setattr(routes.db, "ecrire", lambda fonction: fonction(connexion))
    reponse = client.post(f"/pre-devis/{ID}/decision", json={"decision": "rejeter", "lignes": []})
    assert reponse.json() == {"id": str(ID), "statut": "rejeté"}

    connexion.ligne = None
    assert client.post(f"/pre-devis/{ID}/decision", json={"decision": "rejeter"}).status_code == 404


# ---------- Référentiel ----------

def faux_graphe(requete, **parametres):
    if "MATCH (r:Regle)" in requete:
        return [{"code": "RGE-BAIE-02", "type_regle": "tva", "condition": "baies Uw <= 1.40",
                 "taux_tva": 5.5, "majoration_pose_pct": 0.0, "mention_devis": "TVA 5,5%",
                 "source": "CGI", "cibles": ["Baies Vitrées"]}]
    if "MATCH (p:Produit)" in requete:
        return [{"code": "KL-BAIE-ALU-02", "nom": "Baie coulissante", "categorie": "Baies Vitrées",
                 "fournisseur": "K-Line", "dimensions": "215 x 210 cm", "prix_vente_ht": 1470.0,
                 "mesure": "Uw", "valeur": 1.4, "temps_pose_h": 4.5, "taux_horaire_ht": 55.0,
                 "source": "Tarif K-Line"}]
    return [{"fournisseur": "K-Line", "remise_pct": 8.0, "date_fin": "2026-12-31", "actif": True,
             "note": None}]


def test_documents_du_referentiel():
    docs = documents(faux_graphe)
    assert set(docs) == {"RGE-BAIE-02", "KL-BAIE-ALU-02", "ACCORD-K-Line"}
    assert docs["RGE-BAIE-02"].startswith("Règle RGE-BAIE-02 (TVA 5,5 %)")
    assert "Uw 1,4, pose 4,5 h à 55 €/h" in docs["KL-BAIE-ALU-02"]


def test_reponse_sources_vraies_seulement():
    claude = lambda question, docs: {"reponse": "TVA 5,5 % si Uw ≤ 1,4.",
                                     "codes": ["RGE-BAIE-02", "INVENTE-99", "RGE-BAIE-02"]}
    resultat = repondre("TVA d'une baie alu ?", lire_fn=faux_graphe, modele_fn=claude)
    # Le code inventé est écarté, le doublon aussi ; l'extrait vient du graphe, pas de Claude
    assert [s["code"] for s in resultat["sources"]] == ["RGE-BAIE-02"]
    assert resultat["sources"][0]["extrait"].startswith("Règle RGE-BAIE-02")


def test_route_referentiel(client, monkeypatch):
    monkeypatch.setattr(routes_referentiel, "repondre",
                        lambda q: {"reponse": "ok", "sources": [{"code": "RGE-BAIE-02", "extrait": "…"}]})
    reponse = client.post("/referentiel/question", json={"question": "TVA baie ?"})
    assert reponse.status_code == 200 and reponse.json()["sources"][0]["code"] == "RGE-BAIE-02"
    assert client.post("/referentiel/question", json={"question": ""}).status_code == 422


def test_referentiel_utilise_ollama_sans_cle_anthropic(monkeypatch):
    import json as _json
    from backend.app.rag import rag, referentiel
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5vl:7b")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    appels = []
    monkeypatch.setattr(rag, "_appeler_ollama", lambda messages, schema=None: (
        appels.append(schema) or _json.dumps({"reponse": "TVA 5,5 %.", "codes": ["RGE-BAIE-02"]})))

    resultat = referentiel.repondre("TVA d'une baie alu ?", lire_fn=faux_graphe)

    assert resultat["sources"][0]["code"] == "RGE-BAIE-02"
    assert "RGE-BAIE-02" in appels[0]["properties"]["codes"]["items"]["enum"]
