"""Réglages communs à tous les tests (chargé automatiquement par pytest)."""
import pytest


@pytest.fixture(autouse=True)
def modele_local_par_defaut(monkeypatch):
    """Les tests ne contactent jamais Groq ni Anthropic par hasard (clé dans .env, Ollama éteint) :
    chaque test qui veut un autre modèle le demande lui-même."""
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
