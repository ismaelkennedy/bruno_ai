"""Dictée du commercial : Whisper sur la machine en local, Whisper de Groq en ligne.

On suit le même choix que pour le modèle de langage (rag.fournisseur) : en local, l'audio
ne sort pas du poste ; en ligne (Render gratuit), la mémoire manque pour faire tourner Whisper.
"""
import os
import re
from functools import cache
from pathlib import Path
from tempfile import NamedTemporaryFile

from backend.app.rag import rag


CONTEXTE_TRANSCRIPTION = (
    Path(__file__).with_name("transcription_prompt.txt")
    .read_text(encoding="utf-8")
    .strip()
)


@cache
def _charger_modele(nom):
    from faster_whisper import WhisperModel

    return WhisperModel(nom, device="cpu", compute_type="int8")


# Phrases que Whisper invente sur un silence en fin d'enregistrement (appris sur des sous-titres TV)
_INVENTIONS = re.compile(
    r"\s*(?:sous-titr\w*|merci d'avoir regard\w*|abonnez-vous|n'oubliez pas de vous abonner)[^.!?]*[.!?]?\s*$",
    re.IGNORECASE,
)


def _nettoyer(texte):
    texte = texte.strip()
    while (propre := _INVENTIONS.sub("", texte)) != texte:
        texte = propre.strip()
    return texte


def contexte(clients=()):
    """Vocabulaire donné à Whisper, suivi des noms des clients connus pour bien les écrire.

    Whisper ne garde que la fin de ce texte (environ 220 tokens) : les noms des clients
    sont donc à la fin, le vocabulaire général au début est le premier coupé.
    """
    noms = [nom for nom in clients if nom]
    if not noms:
        return CONTEXTE_TRANSCRIPTION
    return f"{CONTEXTE_TRANSCRIPTION}\nClients : {', '.join(noms)}."


def transcrire_audio(audio, suffix=".webm", clients=()):
    """Transcrit l'audio en français sur cette machine (Whisper) : l'audio ne part sur aucune API."""
    if not audio:
        raise ValueError("Le fichier audio est vide.")

    if rag.fournisseur() == "groq":
        texte = _nettoyer(rag.transcrire_groq(audio, suffix, contexte(clients)))
        if not texte:
            raise ValueError("Aucune parole n'a été détectée dans l'enregistrement.")
        return texte

    chemin = None
    try:
        with NamedTemporaryFile(suffix=suffix, delete=False) as fichier:
            fichier.write(audio)
            chemin = Path(fichier.name)

        modele = _charger_modele(os.getenv("WHISPER_MODEL", "small"))
        segments, _ = modele.transcribe(
            str(chemin),
            language="fr",
            vad_filter=True,
            initial_prompt=contexte(clients),
        )
        texte = _nettoyer(" ".join(segment.text.strip() for segment in segments if segment.text.strip()))
        if not texte:
            raise ValueError("Aucune parole n'a été détectée dans l'enregistrement.")
        return texte
    finally:
        if chemin is not None:
            chemin.unlink(missing_ok=True)
