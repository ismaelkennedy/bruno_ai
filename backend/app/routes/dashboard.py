"""Route du tableau de bord : GET /dashboard.

Les chiffres viennent des requêtes de backend/sql/dashboard.sql (Rim), lancées telles quelles,
et de backend/sql/api.sql pour les devis récents et le chiffre d'affaires facturé.
"""
from fastapi import APIRouter

from backend.app.db import lire, requetes
from backend.app.schemas.dashboard import Dashboard

router = APIRouter(tags=["Tableau de bord"])

# Numéro de chaque requête dans dashboard.sql
TAUX_SIGNATURE, DEVIS_EN_COURS, CA_SIGNE, A_VERIFIER, CHANTIERS = 1, 2, 3, 4, 5
# Numéro de chaque requête dans api.sql
DEVIS_RECENTS, CA_FACTURE = 1, 2


def construire_dashboard(resultats, devis_recents, ca_facture=None):
    """Assemble le tableau de bord à partir des lignes renvoyées par chaque requête."""
    chantiers = resultats[CHANTIERS]
    cette_semaine = bool(chantiers and chantiers[0]["cette_semaine"])

    limites = [
        "Le taux de signature ne compte que les devis signés ou refusés : "
        "les autres n'ont pas encore de réponse connue.",
        "Le chiffre d'affaires signé est rangé au mois du devis : "
        "la date de signature n'est pas connue.",
        "Le chiffre d'affaires « encaissé » est celui des factures de vente de la comptabilité (HT) : "
        "les virements bancaires ne sont pas fiables (sens ou montant à vérifier sur beaucoup d'entre eux).",
    ]
    if chantiers and not cette_semaine:
        limites.append(
            "Aucun chantier n'est prévu cette semaine : "
            f"la semaine {chantiers[0]['semaine']} du planning est affichée.")

    return Dashboard(
        signature=resultats[TAUX_SIGNATURE][0],
        en_cours=resultats[DEVIS_EN_COURS],
        ca_signe_par_mois=resultats[CA_SIGNE],
        ca_encaisse_par_mois=ca_facture,
        a_verifier=resultats[A_VERIFIER][0],
        chantiers_semaine=chantiers,
        devis_recents=devis_recents,
        limites=limites,
    )


@router.get("/dashboard", response_model=Dashboard, summary="Chiffres du tableau de bord")
def dashboard():
    """Devis en cours, taux de signature, chiffre d'affaires signé par mois,
    devis à vérifier, chantiers de la semaine et devis récents."""
    resultats = {numero: lire(requete) for numero, requete in requetes("dashboard.sql").items()}
    devis_recents = lire(requetes("api.sql")[DEVIS_RECENTS])
    ca_facture = lire(requetes("api.sql")[CA_FACTURE])
    return construire_dashboard(resultats, devis_recents, ca_facture)
