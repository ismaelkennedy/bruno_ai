"""Point d'entrée de l'API du Copilote de Bruno.

Lancer en local, depuis la racine du projet :
    uvicorn backend.app.main:app --reload
Documentation automatique : http://localhost:8000/docs
"""
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app import db
from backend.app.routes import alertes, dashboard, devis, monitoring, pre_devis, referentiel

load_dotenv(db.RACINE / ".env")


@asynccontextmanager
async def cycle_de_vie(app):
    db.ouvrir()
    db.migrer()
    yield
    db.fermer()


app = FastAPI(
    title="API du Copilote de Bruno",
    description="Ateliers Michel (entreprise fictive) : tableau de bord, alertes, pré-devis, référentiel.",
    version="0.1.0",
    lifespan=cycle_de_vie,
)

# Les adresses du front autorisées à appeler l'API, séparées par des virgules.
# En ligne : mettre l'adresse Vercel dans la variable FRONT_ORIGINS de l'hébergeur.
origines = os.getenv("FRONT_ORIGINS", "http://localhost:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in origines if o.strip()],
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type"],
)

app.include_router(dashboard.router)
app.include_router(devis.router)
app.include_router(alertes.router)
app.include_router(pre_devis.router)
app.include_router(referentiel.router)
app.include_router(monitoring.router)


@app.get("/sante", tags=["Santé"], summary="Vérifie que l'API et la base répondent")
def sante():
    db.lire("SELECT 1")
    return {"statut": "ok"}
