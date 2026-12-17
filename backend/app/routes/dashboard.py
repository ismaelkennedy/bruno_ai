"""Route du tableau de bord : GET /dashboard.

Les chiffres viennent des requêtes de backend/sql/dashboard.sql, lancées telles quelles.
"""
from fastapi import APIRouter

from backend.app.db import lire, requetes
from backend.app.schemas.dashboard import Dashboard

router = APIRouter(tags=["Tableau de bord"])

FICHIER = "dashboard.sql"

# Numéro de chaque requête dans dashboard.sql
TAUX_SIGNATURE, DEVIS_EN_COURS, CA_SIGNE, A_VERIFIER, CHANTIERS = 1, 2, 3, 4, 5


def construire_dashboard(resultats):
    """Assemble le tableau de bord à partir des lignes renvoyées par chaque requête."""
    taux = resultats[TAUX_SIGNATURE][0]
    en_cours = resultats[DEVIS_EN_COURS]
    chantiers = resultats[CHANTIERS]

    cette_semaine = bool(chantiers and chantiers[0]["cette_semaine"])
    semaine = chantiers[0]["semaine"] if chantiers else None

    limites = [
        "Le taux de signature ne compte que les devis signés ou refusés : "
        "les autres n'ont pas encore de réponse connue.",
        "Le chiffre d'affaires signé est rangé au mois du devis : "
        "la date de signature n'est pas connue.",
        "Le chiffre d'affaires encaissé n'est pas encore disponible : "
        "la requête sur la comptabilité reste à écrire.",
    ]
    if not cette_semaine and semaine is not None:
        limites.append(
            f"Aucun chantier n'est prévu cette semaine : la semaine {semaine} du planning est affichée.")

    return Dashboard(
        taux_signature={**taux, "taux": taux["taux_signature"]},
        devis_en_cours=en_cours,
        total_en_cours_ht=sum(ligne["total_ht"] for ligne in en_cours),
        ca_signe_par_mois=resultats[CA_SIGNE],
        devis_a_verifier=resultats[A_VERIFIER][0],
        chantiers_semaine={"cette_semaine": cette_semaine, "semaine": semaine, "chantiers": chantiers},
        limites=limites,
    )


@router.get("/dashboard", response_model=Dashboard, summary="Chiffres du tableau de bord")
def dashboard():
    """Devis en cours, taux de signature, chiffre d'affaires signé par mois,
    devis à vérifier et chantiers de la semaine."""
    resultats = {numero: lire(requete) for numero, requete in requetes(FICHIER).items()}
    return construire_dashboard(resultats)
