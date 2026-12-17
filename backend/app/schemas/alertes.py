"""Format des alertes, envoyé au front.

Ce format est une proposition : il sera validé avec Kennedy (issue FE-04, contrat d'API).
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
