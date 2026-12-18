"""Fiche détaillée en lecture seule des devis importés dans le suivi."""
from fastapi import APIRouter, HTTPException

from backend.app.db import lire
from backend.app.schemas.devis import DevisDetail, DevisResume

router = APIRouter(tags=["Devis"])


@router.get("/devis", response_model=list[DevisResume], summary="Liste tous les devis du suivi commercial")
def lister_devis():
    return lire(
        """SELECT d.numero, c.nom AS client, d.ville, d.objet, d.montant_ht, d.statut, d.date_devis
           FROM devis d
           JOIN clients c ON c.id = d.client_id
           ORDER BY d.date_devis DESC, d.numero DESC"""
    )


@router.get("/devis/{numero}", response_model=DevisDetail, summary="Détail d'un devis historique")
def lire_devis(numero: str):
    resultats = lire(
        """SELECT d.numero, d.numero_origine, d.client_id, c.nom AS client, d.date_devis,
                  d.annee_supposee, d.ville, d.objet, d.montant_ht, d.tva, d.statut,
                  d.statut_origine, d.statut_propose, d.relance, d.doublon_possible, d.remarque
           FROM devis d
           JOIN clients c ON c.id = d.client_id
           WHERE d.numero = %s""",
        (numero,),
    )
    if not resultats:
        raise HTTPException(404, "Devis introuvable dans le suivi historique.")

    devis = dict(resultats[0])
    client_id = devis.pop("client_id")
    sources = lire(
        """SELECT fichier, total_ht, tva, montant_tva, total_ttc, pose_ht, pose_a_verifier,
                  attestation_tva, numero_deja_dans_suivi
           FROM devis_pdf
           WHERE numero = %s AND client_id = %s
           ORDER BY fichier""",
        (numero, client_id),
    )
    for source in sources:
        source["lignes"] = lire(
            """SELECT ligne, designation, quantite, prix_unitaire_ht, total_ht
               FROM devis_pdf_lignes
               WHERE fichier = %s
               ORDER BY ligne""",
            (source["fichier"],),
        )
    devis["pdf_sources"] = sources
    return devis
