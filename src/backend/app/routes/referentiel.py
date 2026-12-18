"""Route du référentiel : POST /referentiel/question.

Le modèle répond avec les seuls documents du graphe ; les sources sont les vrais textes du graphe.
"""
import anthropic
from fastapi import APIRouter, HTTPException

from backend.app.rag.referentiel import repondre
from backend.app.schemas.referentiel import Question, ReponseReferentiel

router = APIRouter(tags=["Référentiel"])


@router.post("/referentiel/question", response_model=ReponseReferentiel,
             summary="Question sur le référentiel (TVA, règles, produits, accords)")
def poser_question(demande: Question):
    try:
        return repondre(demande.question)
    except ValueError as erreur:
        raise HTTPException(422, str(erreur)) from erreur
    except anthropic.APIError as erreur:
        raise HTTPException(502, "Le modèle n'a pas répondu : réessayez dans un instant.") from erreur
    except RuntimeError as erreur:
        raise HTTPException(503, str(erreur)) from erreur
