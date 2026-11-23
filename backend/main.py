"""Serveur web : lance les parties et sert le front-end.

Lancer depuis backend/ :  uvicorn main:app --reload   puis ouvrir http://localhost:8000
"""
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")  # avant les imports qui lisent la configuration

import threading  # noqa: E402

from fastapi import FastAPI  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from orchestrateur import Partie  # noqa: E402

app = FastAPI(title="Échecs multi-agent")
partie = Partie()


@app.post("/api/partie")
def nouvelle_partie():
    global partie
    partie.arreter = True  # l'ancienne partie s'arrête à la fin de son tour
    partie = Partie()
    threading.Thread(target=partie.jouer_partie, daemon=True).start()
    return {"ok": True}


@app.post("/api/arreter")
def arreter_partie():
    """Bouton « Quitter la partie » : la partie s'arrête dès que l'agent en cours a fini sa tâche."""
    if partie.statut == "en cours" and not partie.arreter:
        partie.arreter = True
        partie.noter("orchestrateur", "arrêt demandé : la partie s'arrête après l'agent en cours")
    return {"ok": True}


@app.get("/api/etat")
def etat():
    return partie.etat


app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "frontend", html=True), name="front")
