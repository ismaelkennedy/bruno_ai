"""Routes du pré-devis.

POST /pre-devis                 : la note du commercial -> un pré-devis chiffré, enregistré en brouillon
POST /pre-devis/{id}/decision   : Bruno valide (avec ses corrections) ou rejette

Rien n'est envoyé au client : l'outil prépare, Bruno décide.
Les lignes proposées et les lignes validées sont gardées côte à côte (table pre_devis_lignes).
"""
import asyncio
import json
import logging
from decimal import ROUND_HALF_UP, Decimal
from functools import partial
from uuid import UUID

import anthropic
import psycopg
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from psycopg.types.json import Jsonb

from backend.app import db
from backend.app.agent import chiffrage
from backend.app.agent.pre_devis import pre_devis as calculer_pre_devis
from backend.app.rag.rag import lire_clients, lire_note_image
from backend.app.rag.transcription import transcrire_audio as transcrire_audio_local
from backend.app.schemas.pre_devis import (
    DemandePreDevis,
    Decision,
    EnregistrerBrouillon,
    PreDevis,
    PreDevisResume,
    ResultatDecision,
    Statut,
)

router = APIRouter(tags=["Pré-devis"])
logger = logging.getLogger(__name__)

CENTIME = Decimal("0.01")
TAILLE_MAX_PHOTO = 10 * 1024 * 1024
TAILLE_MAX_AUDIO = 25 * 1024 * 1024
FORMATS_PHOTO = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
FORMATS_AUDIO = {
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/mpeg": ".mp3",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/aac": ".aac",
    "audio/flac": ".flac",
}
_json = partial(Jsonb, dumps=partial(json.dumps, ensure_ascii=False, default=str))


def _lire_televersement(fichier, formats, taille_max, nom):
    type_contenu = (fichier.content_type or "").split(";", 1)[0].strip().lower()
    suffixe = formats.get(type_contenu)
    if suffixe is None:
        raise HTTPException(415, f"Format de {nom} non pris en charge.")
    contenu = fichier.file.read(taille_max + 1)
    if len(contenu) > taille_max:
        raise HTTPException(413, f"Le fichier {nom} est trop volumineux.")
    if not contenu:
        raise HTTPException(422, f"Le fichier {nom} est vide.")
    return contenu, suffixe


def _euros(valeur):
    return Decimal(str(valeur)).quantize(CENTIME, ROUND_HALF_UP)


def en_reponse(identifiant, brouillon, statut="brouillon", note=None):
    """Le brouillon au format du front : le client devient un simple nom (détail à part)."""
    client = brouillon["client"]
    reponse = {cle: valeur for cle, valeur in brouillon.items() if cle != "client"}
    return {**reponse, "id": str(identifiant), "statut": statut, "note": note,
            "client": client["nom"], "client_detail": client}


def _inserer_lignes(connexion, identifiant, version, lignes):
    for numero, l in enumerate(lignes, start=1):
        connexion.execute(
            """INSERT INTO pre_devis_lignes (pre_devis_id, version, ligne, produit, designation,
                   quantite, prix_unitaire_ht, total_ht, pose_ht, tva, source_tva)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (identifiant, version, numero, l["ref"], l["designation"], l["quantite"],
             l["prix_unitaire_ht"], l["total_ht"], l.get("pose_ht"), l["tva"], l.get("source_tva")),
        )


def _enregistrer(connexion, note, brouillon):
    totaux = brouillon["totaux"]
    identifiant = connexion.execute(
        """INSERT INTO pre_devis (note, client_id, client_nom, age_batiment_annees, usage,
               brouillon, total_ht_propose, total_ttc_propose)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (note, brouillon["client"]["id"], brouillon["client"]["nom"],
         brouillon["age_batiment_annees"], brouillon["usage"], _json(brouillon),
         totaux["total_ht"], totaux["total_ttc"]),
    ).fetchone()["id"]
    _inserer_lignes(connexion, identifiant, "proposée", brouillon["lignes"])
    return identifiant


@router.get("/pre-devis", response_model=list[PreDevisResume], summary="Liste les pré-devis enregistrés")
def lister_pre_devis(statut: Statut | None = None):
    filtre = "WHERE statut = %s" if statut else ""
    parametres = (statut,) if statut else None
    return db.lire(
        f"""SELECT id::text AS id, client_nom AS client, statut, cree_le, modifie_le,
                   CASE WHEN statut = 'validé' THEN total_ht_valide ELSE total_ht_propose END AS total_ht,
                   CASE WHEN statut = 'validé' THEN total_ttc_valide ELSE total_ttc_propose END AS total_ttc
            FROM pre_devis
            {filtre}
            ORDER BY modifie_le DESC
            """,
        parametres,
    )


@router.get(
    "/pre-devis/{identifiant}",
    response_model=PreDevis,
    summary="Rouvre un pré-devis enregistré",
)
def lire_pre_devis(identifiant: UUID):
    lignes = db.lire(
        "SELECT statut, brouillon, note FROM pre_devis WHERE id = %s",
        (identifiant,),
    )
    if not lignes:
        raise HTTPException(404, "Pré-devis introuvable.")
    return en_reponse(
        identifiant,
        lignes[0]["brouillon"],
        lignes[0]["statut"],
        lignes[0].get("note"),
    )


def _mettre_a_jour_brouillon(connexion, identifiant, demande):
    pre_devis = connexion.execute(
        "SELECT statut, brouillon, note FROM pre_devis WHERE id = %s FOR UPDATE",
        (identifiant,),
    ).fetchone()
    if pre_devis is None:
        raise HTTPException(404, "Pré-devis introuvable.")
    if pre_devis["statut"] != "brouillon":
        raise HTTPException(409, f"Ce pré-devis est déjà {pre_devis['statut']}.")

    brouillon = pre_devis["brouillon"]
    originales = {ligne["ref"]: ligne for ligne in brouillon["lignes"]}
    lignes_soumises = [ligne.model_dump() for ligne in demande.lignes]
    references = [ligne["ref"] for ligne in lignes_soumises]
    if len(references) != len(set(references)):
        raise HTTPException(422, "Une seule ligne par produit est autorisée.")
    inconnues = set(references) - originales.keys()
    inconnues_non_manuelles = {
        ref for ref in inconnues if not ref.startswith("MANUEL-") or len(ref) <= 7
    }
    if inconnues_non_manuelles:
        raise HTTPException(422, "Une ligne ne correspond pas au brouillon enregistré.")

    lignes = []
    for soumise in lignes_soumises:
        originale = originales.get(soumise["ref"])
        if originale is None:
            ligne = {
                "ref": soumise["ref"],
                "designation": soumise["designation"],
                "quantite": soumise["quantite"],
                "prix_unitaire_ht": soumise["prix_unitaire_ht"],
                "source_prix": "saisie Bruno",
                "prix_approximatif": False,
                "prix_a_verifier": True,
                "ref_referentiel": None,
                "lien_referentiel": None,
                "regles_candidates": [],
                "pose_ht": None,
                "tva": soumise["tva"],
                "source_tva": soumise["source_tva"],
            }
        else:
            ligne = {
                **originale,
                "quantite": soumise["quantite"],
                "prix_unitaire_ht": soumise["prix_unitaire_ht"],
                "tva": soumise["tva"],
                "source_tva": soumise["source_tva"],
            }
        total_ht = _euros(Decimal(str(ligne["prix_unitaire_ht"])) * ligne["quantite"])
        pose_origine = originale.get("pose_ht") if originale is not None else None
        pose_ht = (
            _euros(Decimal(str(pose_origine)) * ligne["quantite"] / originale["quantite"])
            if originale is not None and pose_origine is not None
            else None
        )
        ligne["total_ht"] = float(total_ht)
        ligne["pose_ht"] = float(pose_ht) if pose_ht is not None else None
        ligne["total_ligne_ht"] = float(
            _euros(total_ht + pose_ht) if pose_ht is not None else total_ht
        )
        chiffrage.montants_tva(ligne)
        lignes.append(ligne)

    brouillon["lignes"] = lignes
    brouillon["totaux"] = chiffrage.totaux(lignes)
    connexion.execute(
        """UPDATE pre_devis
           SET brouillon = %s, total_ht_propose = %s, total_ttc_propose = %s, modifie_le = now()
           WHERE id = %s""",
        (
            _json(brouillon),
            brouillon["totaux"]["total_ht"],
            brouillon["totaux"]["total_ttc"],
            identifiant,
        ),
    )
    return en_reponse(identifiant, brouillon, note=pre_devis.get("note"))


@router.patch(
    "/pre-devis/{identifiant}",
    response_model=PreDevis,
    summary="Enregistre les corrections d'un pré-devis encore en brouillon",
)
def enregistrer_brouillon(identifiant: UUID, demande: EnregistrerBrouillon):
    return db.ecrire(lambda connexion: _mettre_a_jour_brouillon(connexion, identifiant, demande))


@router.post("/pre-devis", response_model=PreDevis, summary="Pré-devis à partir d'une note")
def creer_pre_devis(demande: DemandePreDevis):
    """Lit la note (regex + modèle configuré), choisit les produits de Bruno, chiffre fourniture, pose,
    majorations et TVA avec les règles du graphe, puis enregistre le brouillon."""
    try:
        brouillon = calculer_pre_devis(demande.note)
    except ValueError as erreur:
        raise HTTPException(422, str(erreur)) from erreur
    except anthropic.APIError as erreur:
        raise HTTPException(502, "Le modèle n'a pas répondu : réessayez dans un instant.") from erreur
    except RuntimeError as erreur:  # configuration manquante (clé, base…)
        raise HTTPException(503, str(erreur)) from erreur

    identifiant = db.ecrire(lambda connexion: _enregistrer(connexion, demande.note, brouillon))
    return en_reponse(identifiant, brouillon, note=demande.note)


async def _flux_pre_devis(note):
    boucle = asyncio.get_running_loop()
    evenements = asyncio.Queue()

    def signaler_etape(etape):
        boucle.call_soon_threadsafe(
            evenements.put_nowait, {"type": "etape", "etape": etape}
        )

    async def calculer_et_enregistrer():
        try:
            brouillon = await asyncio.to_thread(
                calculer_pre_devis, note, progression_fn=signaler_etape
            )
            await evenements.put({"type": "etape", "etape": "enregistrement"})
            identifiant = await asyncio.to_thread(
                db.ecrire,
                lambda connexion: _enregistrer(connexion, note, brouillon),
            )
            await evenements.put({
                "type": "resultat",
                "pre_devis": en_reponse(identifiant, brouillon, note=note),
            })
        except ValueError as erreur:
            await evenements.put({"type": "erreur", "message": str(erreur)})
        except anthropic.APIError:
            await evenements.put({
                "type": "erreur",
                "message": "Le modèle n'a pas répondu : réessayez dans un instant.",
            })
        except RuntimeError as erreur:
            await evenements.put({"type": "erreur", "message": str(erreur)})
        except psycopg.Error:
            logger.exception("Erreur PostgreSQL pendant le pré-devis")
            await evenements.put({
                "type": "erreur",
                "message": "La base a empêché la génération ou l'enregistrement du pré-devis.",
            })
        finally:
            await evenements.put(None)

    travail = asyncio.create_task(calculer_et_enregistrer())
    while True:
        try:
            evenement = await asyncio.wait_for(evenements.get(), timeout=15)
        except asyncio.TimeoutError:
            yield ": contrôle en cours\n\n"
            continue
        if evenement is None:
            break
        yield f"data: {json.dumps(jsonable_encoder(evenement), ensure_ascii=False)}\n\n"
    await travail


@router.post(
    "/pre-devis/progression",
    summary="Génère un pré-devis en transmettant les étapes réelles",
)
async def creer_pre_devis_avec_progression(demande: DemandePreDevis):
    return StreamingResponse(
        _flux_pre_devis(demande.note),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/pre-devis/lire-photo", summary="Transcrit une photo de note manuscrite (Ollama en local, sinon Groq)")
def lire_photo(image: UploadFile = File(...)):
    contenu, _ = _lire_televersement(image, FORMATS_PHOTO, TAILLE_MAX_PHOTO, "photo")
    try:
        return {"note": lire_note_image(contenu)}
    except ValueError as erreur:
        raise HTTPException(422, str(erreur)) from erreur
    except RuntimeError as erreur:
        raise HTTPException(503, str(erreur)) from erreur


@router.post("/pre-devis/transcrire-audio", summary="Transcrit une dictée (Whisper en local, sinon Whisper de Groq)")
def transcrire_audio(audio: UploadFile = File(...)):
    contenu, suffixe = _lire_televersement(audio, FORMATS_AUDIO, TAILLE_MAX_AUDIO, "audio")
    try:
        return {"note": transcrire_audio_local(contenu, suffixe, _noms_clients())}
    except ValueError as erreur:
        raise HTTPException(422, str(erreur)) from erreur
    except RuntimeError as erreur:
        raise HTTPException(503, str(erreur)) from erreur


def _noms_clients():
    """Les noms des clients aident Whisper à les écrire ; sans base, on transcrit quand même."""
    try:
        return [client["nom"] for client in lire_clients()]
    except Exception:
        logger.warning("Clients indisponibles pour la transcription", exc_info=True)
        return []


def valider_lignes(lignes_bruno, lignes_proposees):
    """Recalcule les lignes validées par Bruno : montants, pose et TVA.

    La pose est celle proposée, ramenée à la nouvelle quantité si Bruno l'a changée.
    Une ligne sans pose connue est signalée : jamais un montant inventé sans le dire.
    """
    if not lignes_bruno:
        raise HTTPException(422, "Aucune ligne à valider.")
    sans_tva = [l.ref for l in lignes_bruno if l.tva is None]
    if sans_tva:
        raise HTTPException(422, "Choisir la TVA avant de valider : " + ", ".join(sans_tva) + ".")

    pose_unitaire = {}
    for p in lignes_proposees:
        if p.get("pose_ht") is not None and p["ref"] not in pose_unitaire:
            pose_unitaire[p["ref"]] = Decimal(str(p["pose_ht"])) / p["quantite"]

    lignes, avertissements = [], []
    for l in lignes_bruno:
        total = _euros(Decimal(str(l.prix_unitaire_ht)) * l.quantite)
        pose = _euros(pose_unitaire[l.ref] * l.quantite) if l.ref in pose_unitaire else None
        if pose is None:
            avertissements.append(f"Pose de {l.ref} non chiffrée : elle n'est pas comprise dans le total.")
        ligne = {
            "ref": l.ref, "designation": l.designation, "quantite": l.quantite,
            "prix_unitaire_ht": l.prix_unitaire_ht, "total_ht": float(total),
            "pose_ht": float(pose) if pose is not None else None,
            "tva": l.tva, "source_tva": l.source_tva or "choix de Bruno",
            "total_ligne_ht": float(total + (pose or 0)),
        }
        chiffrage.montants_tva(ligne)
        lignes.append(ligne)

    totaux = chiffrage.totaux([{**l, "pose_ht": l["pose_ht"] or 0} for l in lignes])
    return lignes, totaux, avertissements


def _decider(connexion, identifiant, decision):
    pre_devis = connexion.execute(
        "SELECT statut, brouillon FROM pre_devis WHERE id = %s FOR UPDATE", (identifiant,)
    ).fetchone()
    if pre_devis is None:
        raise HTTPException(404, "Pré-devis introuvable.")
    if pre_devis["statut"] != "brouillon":
        raise HTTPException(409, f"Ce pré-devis est déjà {pre_devis['statut']}.")

    if decision.decision == "rejeter":
        connexion.execute(
            "UPDATE pre_devis SET statut = 'rejeté', decide_le = now() WHERE id = %s", (identifiant,))
        return {"id": str(identifiant), "statut": "rejeté"}

    lignes, totaux, avertissements = valider_lignes(decision.lignes, pre_devis["brouillon"]["lignes"])
    _inserer_lignes(connexion, identifiant, "validée", lignes)
    connexion.execute(
        """UPDATE pre_devis SET statut = 'validé', decide_le = now(),
               total_ht_valide = %s, total_ttc_valide = %s
           WHERE id = %s""",
        (totaux["total_ht"], totaux["total_ttc"], identifiant),
    )
    return {"id": str(identifiant), "statut": "validé", "lignes": lignes,
            "totaux": totaux, "avertissements": avertissements}


@router.post("/pre-devis/{identifiant}/decision", response_model=ResultatDecision,
             summary="Bruno valide ou rejette un pré-devis")
def decider(identifiant: UUID, decision: Decision):
    """Valider enregistre les lignes corrigées par Bruno (quantité, prix, TVA) à côté des lignes
    proposées ; rejeter garde la trace du brouillon. Rien n'est envoyé au client."""
    return db.ecrire(lambda connexion: _decider(connexion, identifiant, decision))
