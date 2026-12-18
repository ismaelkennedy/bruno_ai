"""Choix du modèle (Ollama, Groq, Anthropic), relais vers Groq, modèles de secours, photo et dictée.

Aucun vrai appel réseau : Ollama, Groq et Whisper sont remplacés par des faux."""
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
    monkeypatch.setenv("LLM_PROVIDER", "auto")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setattr(rag, "_ollama_disponible", lambda: False)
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


# --- Choix automatique : Ollama en local, Groq en ligne ---

@pytest.mark.parametrize("ollama_la, cle_groq, attendu", [
    (True, "cle", "ollama"),   # en local : Ollama d'abord, rien ne sort du poste
    (False, "cle", "groq"),    # en ligne (Render) : pas d'Ollama, Groq prend le relais
    (False, "", "ollama"),     # ni l'un ni l'autre : l'erreur d'Ollama dira quoi faire
])
def test_choix_automatique_du_modele(monkeypatch, ollama_la, cle_groq, attendu):
    monkeypatch.setenv("LLM_PROVIDER", "auto")
    monkeypatch.setenv("GROQ_API_KEY", cle_groq)
    monkeypatch.setattr(rag, "_ollama_disponible", lambda: ollama_la)
    assert rag.fournisseur() == attendu


def test_choix_force_et_choix_inconnu(monkeypatch):
    monkeypatch.setattr(rag, "_ollama_disponible", lambda: True)
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    assert rag.fournisseur() == "groq"
    monkeypatch.setenv("LLM_PROVIDER", "mistral")
    with pytest.raises(RuntimeError, match="auto"):
        rag.fournisseur()


def test_ollama_disponible_seulement_si_le_modele_est_installe(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5vl:7b")
    monkeypatch.setattr(rag.urllib.request, "urlopen",
                        lambda url, timeout: _ReponseHttp({"models": [{"name": "qwen2.5vl:7b"}]}))
    assert rag._ollama_disponible()
    monkeypatch.setattr(rag.urllib.request, "urlopen",
                        lambda url, timeout: _ReponseHttp({"models": [{"name": "autre:1b"}]}))
    assert not rag._ollama_disponible()

    def eteint(url, timeout):
        raise OSError("connexion refusée")

    monkeypatch.setattr(rag.urllib.request, "urlopen", eteint)
    assert not rag._ollama_disponible()


def _groq(monkeypatch, reponse):
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "cle-test")
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.delenv("GROQ_MODELE_VISION", raising=False)
    envoyees = []

    def urlopen(requete, timeout):
        envoyees.append(requete)
        return _ReponseHttp(reponse)

    monkeypatch.setattr(rag.urllib.request, "urlopen", urlopen)
    return envoyees


def test_pre_devis_en_ligne_passe_par_groq_avec_le_meme_schema(monkeypatch):
    resultat_modele = {"age_batiment_annees": None, "usage": "logement", "lignes": [], "questions": []}
    envoyees = _groq(monkeypatch, {"choices": [{"finish_reason": "stop",
                                                "message": {"content": json.dumps(resultat_modele)}}]})

    assert rag.demander("Note test.", [{"produit": "P1", "designation": "Produit"}]) == resultat_modele
    requete = envoyees[0]
    corps = json.loads(requete.data)
    assert requete.full_url == "https://api.groq.com/openai/v1/chat/completions"
    assert requete.get_header("Authorization") == "Bearer cle-test"
    assert requete.get_header("User-agent") == "bruno-ai/1.0"
    assert corps["model"] == rag.GROQ_MODELE
    assert corps["response_format"]["type"] == "json_schema"
    assert corps["response_format"]["json_schema"]["schema"]["properties"]["lignes"]["items"][
        "properties"]["produit"]["enum"] == ["P1"]
    assert corps["include_reasoning"] is False


def test_photo_en_ligne_envoyee_au_modele_de_vision_de_groq(monkeypatch):
    envoyees = _groq(monkeypatch, {"choices": [{"finish_reason": "stop",
                                                "message": {"content": '{"note": "2 fenêtres PVC"}'}}]})

    assert rag.lire_note_image(b"\x89PNG image") == "2 fenêtres PVC"
    corps = json.loads(envoyees[0].data)
    assert corps["model"] == rag.GROQ_MODELE_VISION
    image = corps["messages"][1]["content"][1]["image_url"]["url"]
    assert image.startswith("data:image/png;base64,")


def test_groq_limite_gratuite_atteinte_message_clair(monkeypatch):
    _groq(monkeypatch, {})

    def trop(requete, timeout):
        raise rag.urllib.error.HTTPError(requete.full_url, 429, "Too Many Requests", {}, None)

    monkeypatch.setattr(rag.urllib.request, "urlopen", trop)
    with pytest.raises(RuntimeError, match="Limite gratuite de Groq"):
        rag._appeler_groq([{"role": "user", "content": "note"}])


def test_dictee_en_ligne_transcrite_par_groq(monkeypatch):
    envoyees = _groq(monkeypatch, {"text": " Trois fenêtres PVC. "})
    monkeypatch.setattr(transcription, "_charger_modele", lambda nom: pytest.fail("Whisper local en ligne"))

    assert transcription.transcrire_audio(b"audio", ".webm", ["Mme Pasquier"]) == "Trois fenêtres PVC."
    requete = envoyees[0]
    assert requete.full_url == "https://api.groq.com/openai/v1/audio/transcriptions"
    assert b'name="model"\r\n\r\nwhisper-large-v3\r\n' in requete.data
    assert b"Clients : Mme Pasquier." in requete.data.replace(b"\r\n", b"\n")
    assert b'filename="note.webm"' in requete.data


def test_phrases_inventees_par_whisper_retirees():
    assert transcription._nettoyer("Trois fenêtres PVC. Sous-titrage Société Radio-Canada") == "Trois fenêtres PVC."
    assert transcription._nettoyer("Une baie. Merci d'avoir regardé !") == "Une baie."
    assert transcription._nettoyer("Sous-titrage ST' 501") == ""
    assert transcription._nettoyer("Trois volets roulants.") == "Trois volets roulants."


# --- Dégradation gracieuse : Ollama qui plante, quota Groq épuisé ---

def _ollama_qui_plante(monkeypatch, provider="auto", cle="cle-test"):
    monkeypatch.setenv("LLM_PROVIDER", provider)
    monkeypatch.setenv("GROQ_API_KEY", cle)
    monkeypatch.setattr(rag, "_ollama_disponible", lambda: True)

    def plante(messages, schema=None):
        raise RuntimeError("La réponse du modèle qwen2.5vl:7b a été coupée (trop longue) : relancez.")

    monkeypatch.setattr(rag, "_appeler_ollama", plante)


def test_ollama_qui_plante_en_cours_de_route_groq_prend_le_relais(monkeypatch):
    _ollama_qui_plante(monkeypatch)
    monkeypatch.setattr(rag, "_appeler_groq", lambda messages, schema=None: '{"ok": true}')
    assert rag._appeler_modele([{"role": "user", "content": "note"}]) == '{"ok": true}'


@pytest.mark.parametrize("provider, cle", [("ollama", "cle-test"), ("auto", "")])
def test_pas_de_relais_si_ollama_impose_ou_sans_cle_groq(monkeypatch, provider, cle):
    _ollama_qui_plante(monkeypatch, provider, cle)
    monkeypatch.setattr(rag, "_appeler_groq", lambda *a, **k: pytest.fail("Groq ne doit pas être appelé"))
    with pytest.raises(RuntimeError, match="coupée"):
        rag._appeler_modele([{"role": "user", "content": "note"}])


def _groq_avec_quotas(monkeypatch, epuises):
    """Simule Groq : renvoie 429 pour les modèles dont le quota est épuisé."""
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "cle-test")
    for variable in ("GROQ_MODEL", "GROQ_MODELE_VISION", "GROQ_MODELE_AUDIO"):
        monkeypatch.delenv(variable, raising=False)
    modeles = []

    def urlopen(requete, timeout):
        if b"multipart" in requete.get_header("Content-type").encode():
            modele = requete.data.split(b'name="model"\r\n\r\n')[1].split(b"\r\n")[0].decode()
        else:
            modele = json.loads(requete.data)["model"]
        modeles.append(modele)
        if modele in epuises:
            raise rag.urllib.error.HTTPError(requete.full_url, 429, "Too Many Requests", {}, None)
        if "audio" in requete.full_url:
            return _ReponseHttp({"text": "Trois fenêtres."})
        return _ReponseHttp({"choices": [{"finish_reason": "stop", "message": {"content": '{"note": "ok"}'}}]})

    monkeypatch.setattr(rag.urllib.request, "urlopen", urlopen)
    return modeles


def test_quota_groq_epuise_bascule_sur_le_modele_de_secours(monkeypatch):
    modeles = _groq_avec_quotas(monkeypatch, {rag.GROQ_MODELE})
    assert rag._appeler_groq([{"role": "user", "content": "note"}]) == '{"note": "ok"}'
    assert modeles == [rag.GROQ_MODELE, "openai/gpt-oss-20b"]


def test_deux_quotas_epuises_message_clair(monkeypatch):
    _groq_avec_quotas(monkeypatch, {rag.GROQ_MODELE, "openai/gpt-oss-20b"})
    with pytest.raises(RuntimeError, match="sur les deux modèles"):
        rag._appeler_groq([{"role": "user", "content": "note"}])


def test_dictee_quota_epuise_bascule_sur_whisper_turbo(monkeypatch):
    modeles = _groq_avec_quotas(monkeypatch, {rag.GROQ_MODELE_AUDIO})
    assert rag.transcrire_groq(b"audio", ".webm", "contexte") == "Trois fenêtres."
    assert modeles == [rag.GROQ_MODELE_AUDIO, "whisper-large-v3-turbo"]


def test_photo_sans_modele_de_secours_message_clair(monkeypatch):
    _groq_avec_quotas(monkeypatch, {rag.GROQ_MODELE_VISION})
    with pytest.raises(RuntimeError, match="Limite gratuite de Groq"):
        rag.lire_note_image(b"\x89PNG image")
