"""Local speech-to-text for commercial voice notes."""
import os
from functools import cache
from pathlib import Path
from tempfile import NamedTemporaryFile


CONTEXTE_TRANSCRIPTION = (
    Path(__file__).with_name("transcription_prompt.txt")
    .read_text(encoding="utf-8")
    .strip()
)


@cache
def _charger_modele(nom):
    from faster_whisper import WhisperModel

    return WhisperModel(nom, device="cpu", compute_type="int8")


def transcrire_audio(audio, suffix=".webm"):
    """Transcribe French audio locally; the audio is not sent to a hosted API."""
    if not audio:
        raise ValueError("Le fichier audio est vide.")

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
            initial_prompt=CONTEXTE_TRANSCRIPTION,
        )
        texte = " ".join(segment.text.strip() for segment in segments if segment.text.strip())
        if not texte:
            raise ValueError("Aucune parole n'a été détectée dans l'enregistrement.")
        return texte
    finally:
        if chemin is not None:
            chemin.unlink(missing_ok=True)
