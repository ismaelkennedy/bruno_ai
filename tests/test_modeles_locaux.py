import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.app.rag import rag, transcription


def test_demander_utilise_ollama_sans_cle_anthropic(monkeypatch):
    resultat_modele = {
        "age_batiment_annees": 20,
        "usage": "logement",
        "lignes": [{"produit": "FEN-PVC-2V", "quantite": 2}],
        "questions": [],
    }
    appels = []
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3-vl:4b")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(
        rag,
        "_appeler_ollama",
        lambda messages, schema=None: (
            appels.append((messages, schema)) or json.dumps(resultat_modele)
        ),
    )

    resultat = rag.demander(
        "Deux fenêtres dans un logement.",
        [{"produit": "FEN-PVC-2V", "designation": "Fenêtre PVC 2 vantaux"}],
    )

    assert resultat == resultat_modele
    assert appels[0][1]["properties"]["lignes"]["items"]["properties"]["produit"]["enum"] == [
        "FEN-PVC-2V"
    ]


def test_ollama_est_le_choix_par_defaut_pour_eviter_un_appel_facture(monkeypatch):
    resultat_modele = {
        "age_batiment_annees": None,
        "usage": "inconnu",
        "lignes": [],
        "questions": [],
    }
    appels = []
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3-vl:4b")
    monkeypatch.setattr(
        rag,
        "_appeler_ollama",
        lambda messages, schema=None: (
            appels.append(messages) or json.dumps(resultat_modele)
        ),
    )

    assert rag.demander("Note test.", [{"produit": "P1", "designation": "Produit"}]) == resultat_modele
    assert len(appels) == 1


def test_demander_relance_ollama_si_la_reponse_n_est_pas_du_json(monkeypatch):
    resultat_modele = {
        "age_batiment_annees": None,
        "usage": "inconnu",
        "lignes": [],
        "questions": ["Confirmer les produits demandés."],
    }
    appels = []
    reponses = iter(["Voici le résultat.", json.dumps(resultat_modele)])
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3-vl:4b")
    monkeypatch.setattr(
        rag,
        "_appeler_ollama",
        lambda messages, schema=None: (
            appels.append((messages, schema)) or next(reponses)
        ),
    )

    resultat = rag.demander("Note test.", [{"produit": "P1", "designation": "Produit"}])

    assert resultat == resultat_modele
    assert len(appels) == 2
    assert appels[0][1] == appels[1][1]
    assert "objet JSON" in appels[1][0][0]["content"]


def test_demander_signale_si_la_relance_ollama_reste_invalide(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3-vl:4b")
    monkeypatch.setattr(rag, "_appeler_ollama", lambda messages, schema=None: "toujours invalide")

    with pytest.raises(RuntimeError, match="après une relance"):
        rag.demander("Note test.", [{"produit": "P1", "designation": "Produit"}])


def test_appel_ollama_desactive_le_mode_reflexion(monkeypatch):
    corps = {}

    class FauxReponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self):
            return b'{"message":{"content":"{}"}}'

    def ouvrir_requete(requete, timeout):
        corps.update(json.loads(requete.data))
        return FauxReponse()

    monkeypatch.setenv("OLLAMA_MODEL", "qwen3-vl:4b")
    monkeypatch.setattr(rag.urllib.request, "urlopen", ouvrir_requete)

    assert rag._appeler_ollama([], schema={}) == "{}"
    assert corps["think"] is False
    assert corps["format"] == {}
    assert corps["options"]["num_ctx"] == 8192


def test_lire_note_image_transmet_image_au_modele_local(monkeypatch):
    appels = []
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3-vl:4b")
    monkeypatch.setattr(
        rag,
        "_appeler_ollama",
        lambda messages, schema=None: (
            appels.append((messages, schema)) or json.dumps({"note": "2 fenêtres PVC"})
        ),
    )

    assert rag.lire_note_image(b"image-bytes") == "2 fenêtres PVC"
    assert appels[0][0][1]["images"] == ["aW1hZ2UtYnl0ZXM="]


def test_transcrire_audio_localement_et_supprime_le_fichier_temporaire(monkeypatch):
    audio = b"audio-test"
    chemins = []

    class FauxModele:
        def transcribe(self, chemin, **options):
            chemins.append(Path(chemin))
            assert Path(chemin).read_bytes() == audio
            assert options == {
                "language": "fr",
                "vad_filter": True,
                "initial_prompt": transcription.CONTEXTE_TRANSCRIPTION,
            }
            return iter([SimpleNamespace(text=" Bonjour "), SimpleNamespace(text=" Bruno.")]), None

    monkeypatch.setattr(transcription, "_charger_modele", lambda nom: FauxModele())

    assert "dépose totale" in transcription.CONTEXTE_TRANSCRIPTION
    assert transcription.transcrire_audio(audio) == "Bonjour Bruno."
    assert len(chemins) == 1
    assert not chemins[0].exists()


def test_transcrire_audio_vide_refusee():
    with pytest.raises(ValueError, match="vide"):
        transcription.transcrire_audio(b"")


class _ReponseHttp:
    def __init__(self, corps):
        self.corps = json.dumps(corps).encode("utf-8")

    def read(self):
        return self.corps

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_modele_qui_reflechit_au_lieu_de_repondre_message_clair(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3-vl:4b")
    monkeypatch.setattr(rag.urllib.request, "urlopen", lambda requete, timeout: _ReponseHttp({
        "message": {"role": "assistant", "content": "", "thinking": "<think>Okay, let's tackle"},
        "done_reason": "length"}))
    with pytest.raises(RuntimeError, match="réfléchir au lieu de répondre"):
        rag._appeler_ollama([{"role": "user", "content": "note"}])


def test_reponse_coupee_message_clair_et_longueur_limitee(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5vl:7b")
    envoye = {}
    def urlopen(requete, timeout):
        envoye.update(json.loads(requete.data))
        return _ReponseHttp({"message": {"content": '{"age_'}, "done_reason": "length"})
    monkeypatch.setattr(rag.urllib.request, "urlopen", urlopen)
    with pytest.raises(RuntimeError, match="a été coupée"):
        rag._appeler_ollama([{"role": "user", "content": "note"}])
    assert envoye["options"]["num_predict"] == 2048


def test_noms_des_clients_donnes_a_whisper_a_la_fin_du_contexte():
    texte = transcription.contexte(["Mme Pasquier", "M. Hamon"])
    assert texte.startswith(transcription.CONTEXTE_TRANSCRIPTION)
    assert texte.endswith("Clients : Mme Pasquier, M. Hamon.")
    assert transcription.contexte([]) == transcription.CONTEXTE_TRANSCRIPTION
