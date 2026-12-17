"""Format des données du tableau de bord, envoyé au front.

Ce format est une proposition : il sera validé avec Kennedy (issue FE-04, contrat d'API).
"""
from datetime import date

from pydantic import BaseModel


class TauxSignature(BaseModel):
    signes: int
    refuses: int
    reponses: int  # devis signés ou refusés : les seuls dont on connaît la réponse
    total_devis: int
    taux: float | None  # en %, calculé sur les réponses ; vide s'il n'y a aucune réponse


class DevisEnCours(BaseModel):
    statut: str
    nombre: int
    total_ht: float


class CaMois(BaseModel):
    mois: str  # « 2026-03 »
    nombre: int
    total_ht: float


class DevisAVerifier(BaseModel):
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


class ChantiersSemaine(BaseModel):
    cette_semaine: bool  # faux : le planning n'a rien cette semaine, on montre une autre semaine
    semaine: int | None  # numéro de la semaine affichée, à montrer quand cette_semaine est faux
    chantiers: list[Chantier]


class Dashboard(BaseModel):
    taux_signature: TauxSignature
    devis_en_cours: list[DevisEnCours]
    total_en_cours_ht: float
    ca_signe_par_mois: list[CaMois]
    devis_a_verifier: DevisAVerifier
    chantiers_semaine: ChantiersSemaine
    limites: list[str]  # ce que les chiffres ne disent pas, à afficher ou à garder pour le README
