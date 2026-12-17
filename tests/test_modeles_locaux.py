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
            assert options == {"language": "fr", "vad_filter": True}
            return iter([SimpleNamespace(text=" Bonjour "), SimpleNamespace(text=" Bruno.")]), None

    monkeypatch.setattr(transcription, "_charger_modele", lambda nom: FauxModele())

    assert transcription.transcrire_audio(audio) == "Bonjour Bruno."
    assert len(chemins) == 1
    assert not chemins[0].exists()


def test_transcrire_audio_vide_refusee():
    with pytest.raises(ValueError, match="vide"):
        transcription.transcrire_audio(b"")
