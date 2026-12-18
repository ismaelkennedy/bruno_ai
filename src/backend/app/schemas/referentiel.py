"""Format des questions au référentiel, aligné sur src/frontend/src/types/api.ts (ReponseReferentiel)."""
from pydantic import BaseModel, Field


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


class Source(BaseModel):
    code: str
    extrait: str


class ReponseReferentiel(BaseModel):
    reponse: str
    sources: list[Source]
