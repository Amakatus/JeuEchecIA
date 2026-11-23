"""Liste les modèles disponibles chez chaque fournisseur dont la clé est dans .env :  python liste_modeles.py

N'affiche jamais les clés. Sert à choisir MODELE_<FOURNISSEUR> dans .env (les modèles gratuits changent souvent).
Une seule requête par fournisseur, qui ne compte pas dans le quota des LLM.
"""
import json
import os
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")
import llm  # noqa: E402  (après load_dotenv)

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
