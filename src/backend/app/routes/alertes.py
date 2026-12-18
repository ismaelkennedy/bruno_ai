"""Routes des alertes.

Les anomalies viennent des requêtes de src/backend/sql/alertes.sql (Rim), lancées telles quelles.
- GET /alertes : une liste par requête, au format attendu par l'écran Alertes du front.
- GET /alertes/liste : toutes les alertes dans une seule liste, avec type, sévérité et message,
  et les doubles affectations regroupées par jour et par personne. Gardée pour la suite.

Règles de sévérité (GET /alertes/liste) : ce sont nos choix, à faire valider par l'équipe.
- Accord fournisseur : haute s'il est expiré, moyenne s'il expire bientôt.
- Devis sans réponse : haute à partir de 5 000 € HT, moyenne en dessous.
- TVA à 5,5 % sans attestation : toujours haute (risque en cas de contrôle).
- Heures dépassées : haute à partir de 50 % en plus, moyenne à partir de 20 %, basse en dessous.
- Même personne sur deux chantiers le même jour : moyenne.
- Prix fournisseur au-dessus de la liste de Bruno : moyenne.
- Comptabilité à vérifier : basse (c'est le comptable qui tranche).
"""
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter

from backend.app.db import lire, requetes
from backend.app.schemas.alertes import Alertes, ListeAlertes

router = APIRouter(tags=["Alertes"])

FICHIER = "alertes.sql"

# Numéro de chaque requête dans alertes.sql
ACCORDS, DEVIS, TVA, HEURES, DOUBLE, PRIX, COMPTA = 1, 2, 3, 4, 5, 6, 7

SEUIL_DEVIS_IMPORTANT = 5000
ORDRE_SEVERITE = {"haute": 0, "moyenne": 1, "basse": 2}


def en_nombres(valeur):
    """Remplace les Decimal de la base par des nombres simples, pour que le JSON reste lisible."""
    if isinstance(valeur, Decimal):
        return float(valeur)
    if isinstance(valeur, dict):
        return {cle: en_nombres(v) for cle, v in valeur.items()}
    if isinstance(valeur, list):
        return [en_nombres(v) for v in valeur]
    return valeur


def euros(montant):
    """1234.5 -> « 1 234,50 € »"""
    return f"{float(montant):,.2f} €".replace(",", " ").replace(".", ",")


def nombre(valeur):
    """6.0 -> « 6 » ; 2.5 -> « 2,5 »"""
    return f"{float(valeur):g}".replace(".", ",")


def alertes_accords(lignes):
    for l in lignes:
        expire = l["alerte"] == "expiré"
        jours = l["jours_restants"]
        message = (f"Accord expiré depuis {-jours} jours (le {l['date_fin']:%d/%m/%Y}) : "
                   "les achats chez ce fournisseur se font hors accord."
                   if expire else
                   f"La remise de {nombre(l['remise_pct'])} % prend fin dans {jours} jours "
                   f"(le {l['date_fin']:%d/%m/%Y}) : à renégocier.")
        yield {
            "id": f"accord_expire:{l['fournisseur']}",
            "type": "accord_expire",
            "severite": "haute" if expire else "moyenne",
            "titre": f"Accord {l['fournisseur']} {'expiré' if expire else 'bientôt expiré'}",
            "message": message,
            "lien": None,
            "date": l["date_fin"],
            "details": l,
        }


def alertes_devis(lignes, aujourd_hui):
    for l in lignes:
        yield {
            "id": f"devis_sans_reponse:{l['numero']}",
            "type": "devis_sans_reponse",
            "severite": "haute" if l["montant_ht"] >= SEUIL_DEVIS_IMPORTANT else "moyenne",
            "titre": f"Devis {l['numero']} sans réponse",
            "message": f"{l['client']} · {euros(l['montant_ht'])} HT · {l['statut']} · "
                       f"devis daté d'il y a {l['jours']} jours.",
            "lien": f"/devis/{l['numero']}",
            "date": aujourd_hui - timedelta(days=l["jours"]),
            "details": l,
        }


def alertes_tva(lignes):
    for l in lignes:
        yield {
            "id": f"tva_sans_attestation:{l['numero']}:{l['client']}",
            "type": "tva_sans_attestation",
            "severite": "haute",
            "titre": f"TVA 5,5 % sans attestation · devis {l['numero']}",
            "message": f"{l['client']} · {euros(l['total_ht'])} HT. Sans attestation signée, "
                       f"{euros(l['risque_tva'])} de TVA en plus seraient dus au taux de 20 %.",
            # Le numéro existe parfois deux fois (suivi et PDF) : pas de lien direct
            "lien": None,
            "date": None,
            "details": l,
        }


def alertes_heures(lignes):
    for l in lignes:
        part = l["heures_en_plus"] / l["heures_prevues"]
        severite = "haute" if part >= 0.5 else "moyenne" if part >= 0.2 else "basse"
        yield {
            "id": f"heures_depassees:{l['date_pose']}:{l['equipe']}:{l['client']}:{l['ouvrage']}",
            "type": "heures_depassees",
            "severite": severite,
            "titre": f"Pose plus longue que prévu · {l['client']}",
            "message": f"{l['ouvrage']} ({l['equipe']}) : {nombre(l['heures_reelles'])} h "
                       f"au lieu de {nombre(l['heures_prevues'])} h, "
                       f"soit {nombre(l['heures_en_plus'])} h en plus.",
            "lien": None,
            "date": l["date_pose"],
            "details": l,
        }


def alertes_double(lignes):
    # Une alerte par jour et par personne. L'équipe « Kevin + Théo » compte pour Kevin et pour Théo.
    # Comme dans src/pipeline/planning.py, l'intérim est ignoré : il peut s'agir de plusieurs personnes.
    poses_par_personne = defaultdict(list)
    for l in lignes:
        for personne in l["equipe"].split(" + "):
            personne = personne.strip()
            if personne and personne != "intérim":
                poses_par_personne[(l["date_pose"], personne)].append(l)
    for (jour, personne), poses in poses_par_personne.items():
        if len(poses) < 2:
            continue  # cette personne n'a qu'un chantier ce jour-là : c'est un coéquipier qui est en double
        chantiers = ", ".join(f"{p['client']} à {p['ville']} (équipe {p['equipe']})" for p in poses)
        yield {
            "id": f"double_affectation:{jour}:{personne}",
            "type": "double_affectation",
            "severite": "moyenne",
            "titre": f"{personne} prévu sur {len(poses)} chantiers le {jour:%d/%m/%Y}",
            "message": f"Chantiers : {chantiers}.",
            "lien": None,
            "date": jour,
            "details": {"personne": personne, "date_pose": jour, "poses": poses},
        }


def alertes_prix(lignes):
    for l in lignes:
        yield {
            "id": f"prix_fournisseur:{l['numero']}:{l['designation']}",
            "type": "prix_fournisseur",
            "severite": "moyenne",
            "titre": f"Prix d'achat en hausse · {l['fournisseur']}",
            "message": f"{l['designation']} payé {euros(l['prix_paye'])} au lieu de "
                       f"{euros(l['prix_prevu'])} (+{nombre(l['hausse_pct'])} %), "
                       f"facture {l['numero']}.",
            "lien": None,
            "date": None,
            "details": l,
        }


def alertes_compta(lignes):
    for l in lignes:
        yield {
            "id": f"compta_a_verifier:{l['journal']}:{l['anomalie']}",
            "type": "compta_a_verifier",
            "severite": "basse",
            "titre": f"Comptabilité ({l['journal']}) à vérifier",
            "message": f"{l['nombre']} écritures : {l['anomalie']}. À voir avec le comptable.",
            "lien": None,
            "date": None,
            "details": l,
        }


def construire_alertes(resultats, aujourd_hui):
    """Assemble toutes les alertes, les plus graves et les plus récentes d'abord."""
    alertes = [
        *alertes_accords(resultats[ACCORDS]),
        *alertes_devis(resultats[DEVIS], aujourd_hui),
        *alertes_tva(resultats[TVA]),
        *alertes_heures(resultats[HEURES]),
        *alertes_double(resultats[DOUBLE]),
        *alertes_prix(resultats[PRIX]),
        *alertes_compta(resultats[COMPTA]),
    ]
    for alerte in alertes:
        alerte["details"] = en_nombres(alerte["details"])
    # Tri stable : par sévérité, puis la date la plus récente d'abord, les alertes sans date à la fin
    alertes.sort(key=lambda a: a["date"] or date.min, reverse=True)
    alertes.sort(key=lambda a: ORDRE_SEVERITE[a["severite"]])
    return ListeAlertes(
        total=len(alertes),
        par_type=dict(Counter(a["type"] for a in alertes)),
        par_severite=dict(Counter(a["severite"] for a in alertes)),
        alertes=alertes,
    )


def construire_alertes_front(resultats):
    """Les lignes de chaque requête, rangées sous les noms attendus par le front."""
    return Alertes(
        accords=resultats[ACCORDS],
        devis_sans_reponse=resultats[DEVIS],
        tva_sans_attestation=resultats[TVA],
        heures_depassees=resultats[HEURES],
        doubles_affectations=resultats[DOUBLE],
        hausses_prix=resultats[PRIX],
        compta_a_verifier=resultats[COMPTA],
    )


def lire_alertes():
    return {numero: lire(requete) for numero, requete in requetes(FICHIER).items()}


@router.get("/alertes", response_model=Alertes, summary="Les alertes de Bruno, une liste par type")
def alertes():
    """Accords qui expirent, devis sans réponse, TVA réduite sans attestation,
    poses qui dépassent leurs heures, doubles affectations, hausses de prix, compta à vérifier."""
    return construire_alertes_front(lire_alertes())


@router.get("/alertes/liste", response_model=ListeAlertes,
            summary="Toutes les alertes dans une seule liste, avec sévérité et message")
def alertes_liste():
    """Même contenu que /alertes, mis en forme : type, sévérité, titre, message, date."""
    return construire_alertes(lire_alertes(), date.today())
