"""Liste les modèles disponibles chez chaque fournisseur dont la clé est dans .env :  python liste_modeles.py

N'affiche jamais les clés. Sert à choisir MODELE_<FOURNISSEUR> dans .env (les modèles gratuits changent souvent).
Une seule requête par fournisseur, qui ne compte pas dans le quota des LLM.

python liste_modeles.py --tester : en plus, vérifie que le modèle choisi marche comme un de nos agents :
il appelle un outil sans paramètre, puis lit son résultat. Coûte 2 vraies requêtes LLM par fournisseur.
"""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import tool

load_dotenv(Path(__file__).parent / ".env")
import llm  # noqa: E402  (après load_dotenv)


@tool
def voir_heure() -> str:
    """Donne l'heure actuelle."""
    return time.strftime("%H:%M")


def tester(nom):
    """2 requêtes, comme un agent : appel d'un outil sans paramètre (comme voir_plateau), puis lecture du résultat."""
    print("  test en cours (2 requêtes, 30 s max chacune)…", flush=True)
    modele = llm.creer_modele(nom, delai=30, essais=0).bind_tools([voir_heure])
    messages = [HumanMessage("Quelle heure est-il ? Utilise l'outil voir_heure, puis réponds en une phrase.")]
    debut = time.time()
    try:
        appel = modele.invoke(messages)                                    # 1. le modèle demande l'outil
        if not appel.tool_calls:
            return "✗ le modèle répond mais n'utilise pas l'outil : en choisir un autre"
        duree = time.time() - debut
        messages += [appel, ToolMessage(voir_heure.invoke({}), tool_call_id=appel.tool_calls[0]["id"])]
        modele.invoke(messages)                                            # 2. il lit le résultat et répond
    except Exception as e:
        etape = "2 (lecture du résultat de l'outil)" if len(messages) > 1 else "1 (appel de l'outil)"
        return f"✗ échec à l'étape {etape} après {time.time() - debut:.0f} s : {llm.resume_erreur(e)}"
    total = time.time() - debut
    return f"✓ test OK en {total:.0f} s ({duree:.0f} s + {total - duree:.0f} s) : le modèle marche comme un agent"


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
