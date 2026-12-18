"""Format des alertes, envoyé au front.

Deux formats : « Alertes » suit le contrat du front (GET /alertes) ; « ListeAlertes » est la liste
enrichie avec sévérité et message (GET /alertes/liste), gardée pour la suite.
"""
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel

TypeAlerte = Literal[
    # Les 4 types demandés par le guide
    "accord_expire",
    "devis_sans_reponse",
    "tva_sans_attestation",
    "heures_depassees",
    # Les autres anomalies trouvées dans les données
    "double_affectation",
    "prix_fournisseur",
    "compta_a_verifier",
]

Severite = Literal["haute", "moyenne", "basse"]


class Alerte(BaseModel):
    id: str  # identifiant stable, ex. « devis_sans_reponse:D2026-059 »
    type: TypeAlerte
    severite: Severite
    titre: str
    message: str
    lien: str | None  # l'élément concerné, quand il a un identifiant
    date: date | None  # la date qui compte pour cette alerte
    details: dict[str, Any]  # les chiffres bruts, pour l'affichage détaillé


class ListeAlertes(BaseModel):
    total: int
    par_type: dict[str, int]
    par_severite: dict[str, int]
    alertes: list[Alerte]


# ---------- Format du front (src/frontend/src/types/api.ts, type Alertes) ----------
# Une liste par requête de src/backend/sql/alertes.sql. Le front additionne la longueur des listes
# pour sa pastille : ce format ne doit contenir que ces 7 listes.


class AccordAlerte(BaseModel):
    fournisseur: str
    remise_pct: float
    date_fin: date
    jours_restants: int
    alerte: Literal["expiré", "expire bientôt"]


class DevisSansReponse(BaseModel):
    numero: str
    client: str
    montant_ht: float
    statut: str
    jours: int


class TvaSansAttestation(BaseModel):
    numero: str
    client: str
    total_ht: float
    montant_tva: float
    risque_tva: float


class HeuresDepassees(BaseModel):
    date_pose: date
    equipe: str
    client: str
    ouvrage: str
    heures_prevues: float
    heures_reelles: float
    heures_en_plus: float


class DoubleAffectation(BaseModel):
    date_pose: date
    equipe: str
    client: str
    ville: str
    heures_prevues: float


class HaussePrix(BaseModel):
    numero: str
    fournisseur: str
    designation: str
    quantite: int
    prix_prevu: float
    prix_paye: float
    hausse_pct: float


class ComptaAVerifier(BaseModel):
    journal: str
    anomalie: str
    nombre: int


class Alertes(BaseModel):
    accords: list[AccordAlerte]
    devis_sans_reponse: list[DevisSansReponse]
    tva_sans_attestation: list[TvaSansAttestation]
    heures_depassees: list[HeuresDepassees]
    doubles_affectations: list[DoubleAffectation]
    hausses_prix: list[HaussePrix]
    compta_a_verifier: list[ComptaAVerifier]
