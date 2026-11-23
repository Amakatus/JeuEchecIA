"""Liste les modèles disponibles chez chaque fournisseur dont la clé est dans .env :  python liste_modeles.py

N'affiche jamais les clés. Sert à choisir MODELE_<FOURNISSEUR> dans .env (les modèles gratuits changent souvent).
Une seule requête par fournisseur, qui ne compte pas dans le quota des LLM.

python liste_modeles.py --tester : en plus, vérifie que le modèle choisi répond ET sait utiliser un outil
(indispensable pour nos agents). Coûte 1 vraie requête LLM par fournisseur.
"""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.tools import tool

load_dotenv(Path(__file__).parent / ".env")
import llm  # noqa: E402  (après load_dotenv)


@tool
def dire_bonjour(prenom: str) -> str:
    """Dit bonjour à quelqu'un."""
    return f"Bonjour {prenom}"


def tester(nom):
    """1 requête : le modèle choisi doit appeler l'outil, comme le feront les agents."""
    print("  test en cours (30 s max)…", flush=True)
    debut = time.time()
    try:
        modele = llm.creer_modele(nom, delai=30, essais=0)
        reponse = modele.bind_tools([dire_bonjour]).invoke("Utilise l'outil pour dire bonjour à Alice.")
    except Exception as e:
        return f"✗ test échoué après {time.time() - debut:.0f} s : {str(e)[:150]}"
    if reponse.tool_calls:
        return f"✓ test OK en {time.time() - debut:.0f} s : le modèle répond et utilise les outils"
    return "✗ le modèle répond mais n'utilise pas l'outil : en choisir un autre"


for nom, (url, variable, defaut) in llm.FOURNISSEURS.items():
    if not variable or not os.getenv(variable):
        continue  # pas de clé (ou ollama, local) : on saute
    utilise = os.getenv(f"MODELE_{nom.upper()}") or defaut
    requete = urllib.request.Request(url.rstrip("/") + "/models",
                                     headers={"Authorization": f"Bearer {os.getenv(variable)}",
                                              # sans ça, le pare-feu de certains fournisseurs (Groq) répond 403
                                              "User-Agent": "echecs-agents/1.0"})
    try:
        modeles = json.load(urllib.request.urlopen(requete, timeout=15))["data"]
    except Exception as e:
        print(f"\n{nom} : erreur ({e}). Clé valide ?")
        continue
    if nom == "openrouter":  # chez OpenRouter, seuls les modèles « :free » sont gratuits, et il faut les outils
        modeles = [m for m in modeles if m["id"].endswith(":free") and "tools" in (m.get("supported_parameters") or [])]
    ids = sorted(m["id"].removeprefix("models/") for m in modeles)
    print(f"\n{nom} : {len(ids)} modèles")
    for i in ids:
        print(("  → " if i == utilise else "    ") + i)
    if utilise not in ids:
        print(f"  ✗ le modèle utilisé « {utilise} » n'est pas dans la liste : changer MODELE_{nom.upper()} dans .env")
    if "--tester" in sys.argv:
        print(f"  {tester(nom)}")
