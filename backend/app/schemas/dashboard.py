"""Format du tableau de bord, envoyé au front.

Il suit le contrat du front (frontend/src/types/api.ts, type Dashboard) : les noms de champs
doivent rester identiques des deux côtés.
"""
from datetime import date

from pydantic import BaseModel


class Signature(BaseModel):
    signes: int
    refuses: int
    reponses: int  # devis signés ou refusés : les seuls dont on connaît la réponse
    total_devis: int
    taux_signature: float | None  # en %, calculé sur les réponses ; vide s'il n'y a aucune réponse


class EnCours(BaseModel):
    statut: str
    nombre: int
    total_ht: float


class CaMois(BaseModel):
    mois: str  # « 2026-03 »
    nombre: int
    total_ht: float


class CaEncaisseMois(BaseModel):
    mois: str
    total_ht: float


class AVerifier(BaseModel):
    doublons_a_confirmer: int
    statuts_inconnus: int
    tva_inconnues: int
    devis_a_verifier: int  # un devis avec plusieurs problèmes est compté une fois


class Chantier(BaseModel):
    semaine: int
    date_pose: date
    jour: str
    equipe: str
    client: str
    ville: str
    ouvrage: str
    heures_prevues: float
    double_affectation: bool
    cette_semaine: bool  # faux : le planning n'a rien cette semaine, on montre une autre semaine


class DevisRecent(BaseModel):
    numero: str
    client: str
    ville: str | None
    objet: str | None
    montant_ht: float
    statut: str
    date_devis: date


class Dashboard(BaseModel):
    signature: Signature
    en_cours: list[EnCours]
    ca_signe_par_mois: list[CaMois]
    ca_encaisse_par_mois: list[CaEncaisseMois] | None = None  # factures de vente (compta), voir limites
    a_verifier: AVerifier
    chantiers_semaine: list[Chantier]
    devis_recents: list[DevisRecent]
    limites: list[str]  # ce que les chiffres ne disent pas (en plus du contrat, ignoré par le front)
