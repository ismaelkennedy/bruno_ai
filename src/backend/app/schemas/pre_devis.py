"""Formats du pré-devis, alignés sur src/frontend/src/types/api.ts (PreDevis, LignePreDevis)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TauxTva = Literal[5.5, 10.0, 20.0]
Statut = Literal["brouillon", "validé", "rejeté"]


class DemandePreDevis(BaseModel):
    note: str = Field(min_length=1, max_length=10_000, description="La note du commercial")


class LignePreDevis(BaseModel):
    model_config = ConfigDict(extra="allow")

    ref: str = Field(min_length=1)
    designation: str = Field(min_length=1)
    quantite: int
    prix_unitaire_ht: float
    total_ht: float
    pose_ht: float | None = None
    source_prix: str
    prix_approximatif: bool
    prix_a_verifier: bool
    ref_referentiel: str | None
    lien_referentiel: str | None
    regles_candidates: list[dict]
    tva: TauxTva | None  # None = à confirmer par Bruno
    source_tva: str | None  # code de la règle, ex. « RGE-BAIE-02 »


class PreDevis(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    note: str | None = None
    client: str | None
    statut: Statut
    age_batiment_annees: int | None
    usage: Literal["logement", "local", "inconnu"]
    lignes: list[LignePreDevis]
    questions: list[str]


class LigneDecidee(BaseModel):
    """Une ligne telle que Bruno l'a relue : il peut changer la quantité, le prix et la TVA."""
    model_config = ConfigDict(extra="ignore")

    ref: str = Field(min_length=1)
    designation: str = Field(min_length=1)
    quantite: int = Field(ge=1)
    prix_unitaire_ht: float = Field(ge=0)
    tva: TauxTva | None
    source_tva: str | None = None


class EnregistrerBrouillon(BaseModel):
    lignes: list[LigneDecidee] = Field(min_length=1)


class Decision(BaseModel):
    decision: Literal["valider", "rejeter"]
    lignes: list[LigneDecidee] = []


class ResultatDecision(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    statut: Statut


class PreDevisResume(BaseModel):
    id: str
    client: str | None
    statut: Statut
    cree_le: datetime
    modifie_le: datetime
    total_ht: float | None
    total_ttc: float | None
