"""Formats de la fiche en lecture seule d'un devis historique."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class LigneDevisPDF(BaseModel):
    ligne: int
    designation: str
    quantite: int
    prix_unitaire_ht: float
    total_ht: float


class SourceDevisPDF(BaseModel):
    fichier: str
    total_ht: float
    tva: float
    montant_tva: float
    total_ttc: float
    pose_ht: float | None
    pose_a_verifier: bool
    attestation_tva: str
    numero_deja_dans_suivi: bool
    lignes: list[LigneDevisPDF] = Field(default_factory=list)


StatutDevis = Literal[
    "à compléter",
    "prêt à générer",
    "envoyé",
    "relancé",
    "signé",
    "refusé",
    "inconnu",
]


class DevisResume(BaseModel):
    numero: str
    client: str
    ville: str | None
    objet: str | None
    montant_ht: float
    statut: StatutDevis
    date_devis: date


class DevisDetail(BaseModel):
    numero: str
    numero_origine: str
    client: str
    date_devis: date
    annee_supposee: bool
    ville: str | None
    objet: str | None
    montant_ht: float
    tva: float | None
    statut: StatutDevis
    statut_origine: str | None
    statut_propose: str | None
    relance: bool
    doublon_possible: bool
    remarque: str | None
    pdf_sources: list[SourceDevisPDF] = Field(default_factory=list)
