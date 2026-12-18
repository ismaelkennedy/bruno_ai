"""Route du tableau de bord : GET /dashboard.

Les chiffres viennent des requêtes de src/backend/sql/dashboard.sql (Rim), lancées telles quelles,
et de src/backend/sql/api.sql pour les devis récents et le chiffre d'affaires facturé.
"""
from fastapi import APIRouter

from backend.app.db import lire, requetes
from backend.app.schemas.dashboard import Dashboard

router = APIRouter(tags=["Tableau de bord"])

# Numéro de chaque requête dans dashboard.sql
TAUX_SIGNATURE, DEVIS_EN_COURS, DEVIS_SIGNES, A_VERIFIER, CHANTIERS, DEVIS_EN_ATTENTE = 1, 2, 3, 4, 5, 6
# Numéro de chaque requête dans api.sql
DEVIS_RECENTS, VENTES_FACTUREES = 1, 2


def construire_dashboard(resultats, devis_recents, ventes_facturees=None):
    """Assemble le tableau de bord à partir des lignes renvoyées par chaque requête."""
    chantiers = resultats[CHANTIERS]
    cette_semaine = bool(chantiers and chantiers[0]["cette_semaine"])

    limites = [
        "Le taux de signature ne compte que les devis signés ou refusés : "
        "les autres n'ont pas encore de réponse connue.",
        "Les devis signés et en attente sont rangés au mois du devis ; la date de signature n'est pas connue.",
        "Les ventes facturées viennent du journal comptable 706, au mois de l'écriture ; cela ne prouve pas le paiement.",
        "Les encaissements réels ne sont pas suivis : les écritures bancaires ne sont pas assez fiables.",
    ]
    if chantiers and not cette_semaine:
        limites.append(
            "Aucun chantier n'est prévu cette semaine : "
            f"la semaine {chantiers[0]['semaine']} du planning est affichée.")

    return Dashboard(
        signature=resultats[TAUX_SIGNATURE][0],
        en_cours=resultats[DEVIS_EN_COURS],
        devis_signes_par_mois=resultats[DEVIS_SIGNES],
        devis_en_attente_par_mois=resultats[DEVIS_EN_ATTENTE],
        ventes_facturees_par_mois=ventes_facturees or [],
        a_verifier=resultats[A_VERIFIER][0],
        chantiers_semaine=chantiers,
        devis_recents=devis_recents,
        limites=limites,
    )


@router.get("/dashboard", response_model=Dashboard, summary="Chiffres du tableau de bord")
def dashboard():
    """Devis en cours, taux de signature, devis signés/en attente et ventes facturées,
    devis à vérifier, chantiers de la semaine et devis récents."""
    resultats = {numero: lire(requete) for numero, requete in requetes("dashboard.sql").items()}
    devis_recents = lire(requetes("api.sql")[DEVIS_RECENTS])
    ventes_facturees = lire(requetes("api.sql")[VENTES_FACTUREES])
    return construire_dashboard(resultats, devis_recents, ventes_facturees)
