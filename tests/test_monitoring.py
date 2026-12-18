"""Tests de l'endpoint de diagnostic sans accès aux vrais services."""
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.routes import monitoring


def _controle(cle, statut="ok"):
    return {
        "cle": cle,
        "nom": cle,
        "statut": statut,
        "detail": "test",
        "duree_ms": 1,
    }


def test_monitoring_renvoie_les_controles_sans_lancer_de_devis(monkeypatch):
    etat_tarifs = {
        "total": 2,
        "prix_non_positifs": 0,
        "prix_approximatifs": 0,
        "a_verifier": 0,
        "sans_equivalent": 0,
        "refs": ["P-1"],
    }
    monkeypatch.setattr(monitoring, "_controle_postgres", lambda: _controle("postgres"))
    monkeypatch.setattr(monitoring, "_lire_etat_tarifs", lambda: (etat_tarifs, None))
    monkeypatch.setattr(
        monitoring, "_controle_neo4j", lambda: (_controle("neo4j"), {"P-1"})
    )
    monkeypatch.setattr(monitoring, "_controle_ollama", lambda: _controle("ollama"))
    monkeypatch.setattr(monitoring, "_controle_whisper", lambda: _controle("whisper"))
    monkeypatch.setattr(
        monitoring, "_controle_modele_en_ligne", lambda: _controle("modele_en_ligne", "attention")
    )

    reponse = TestClient(app).get("/monitoring")

    assert reponse.status_code == 200
    rapport = reponse.json()
    assert rapport["statut_global"] == "attention"
    assert {controle["cle"] for controle in rapport["controles"]} == {
        "postgres", "neo4j", "tarifs", "ollama", "whisper", "modele_en_ligne",
    }
    assert rapport["controles"][2]["statut"] == "ok"


def test_tarifs_signale_les_prix_a_verifier_et_references_absentes():
    resultat = monitoring._controle_tarifs(
        {
            "total": 3,
            "prix_non_positifs": 0,
            "prix_approximatifs": 1,
            "a_verifier": 1,
            "sans_equivalent": 1,
            "refs": ["P-1", "P-2"],
        },
        {"P-1"},
    )

    assert resultat["statut"] == "attention"
    assert "1 référence(s) absente(s) de Neo4j" in resultat["detail"]
    assert "1 sans équivalent déclaré" in resultat["detail"]


def test_tarifs_absents_signalent_une_erreur():
    resultat = monitoring._controle_tarifs(
        {
            "total": 0,
            "prix_non_positifs": 0,
            "prix_approximatifs": 0,
            "a_verifier": 0,
            "sans_equivalent": 0,
            "refs": [],
        },
        set(),
    )

    assert resultat["statut"] == "erreur"
    assert "aucun tarif disponible" in resultat["detail"]


def test_neo4j_compte_les_produits_et_les_regles(monkeypatch):
    def lire(requete):
        if "Produit" in requete:
            return [{"refs": ["P-1", None, " "]}]
        return [{"total": 4}]

    monkeypatch.setattr(monitoring.rag, "lire", lire)

    controle, references = monitoring._controle_neo4j()

    assert controle["statut"] == "ok"
    assert references == {"P-1"}
    assert "4 règle(s)" in controle["detail"]



def test_le_rapport_dit_quel_modele_est_utilise_et_si_les_donnees_sortent(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "auto")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5vl:7b")
    monkeypatch.setattr(monitoring.rag, "_ollama_disponible", lambda: True)
    local = monitoring._modele_utilise()
    assert local["fournisseur"] == "ollama" and local["local"] is True
    assert "choisi automatiquement" in local["detail"]

    monkeypatch.setenv("GROQ_API_KEY", "cle-test")
    monkeypatch.setattr(monitoring.rag, "_ollama_disponible", lambda: False)
    en_ligne = monitoring._modele_utilise()
    assert en_ligne["fournisseur"] == "groq" and en_ligne["local"] is False
    assert "100 pré-devis par jour" in en_ligne["detail"]


def test_groq_non_utilise_en_local_sans_cle(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    controle = monitoring._controle_modele_en_ligne()
    assert controle["cle"] == "modele_en_ligne" and controle["statut"] == "non_concerne"
