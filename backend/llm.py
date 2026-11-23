"""Seul fichier qui parle aux fournisseurs d'IA (LLM), via LangChain.

Tous les fournisseurs ci-dessous ont une API compatible OpenAI : un seul modèle LangChain (`ChatOpenAI`)
suffit pour tous, seuls l'adresse, la clé et le nom du modèle changent. Ajouter un fournisseur = une ligne.
"""
import os
import random
import uuid

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool
from langchain_openai import ChatOpenAI

# nom : (adresse de l'API, variable de la clé dans .env, modèle par défaut)
# shortcut: modèles gratuits du moment, ils changent souvent ; vérifier sur la console du fournisseur
# et changer sans toucher au code avec MODELE_<FOURNISSEUR> dans .env (ex. MODELE_GEMINI=...).
# Pour voir les modèles disponibles avec vos clés : python liste_modeles.py
FOURNISSEURS = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY", "gemini-flash-latest"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY", "openai/gpt-oss-120b"),
    "mistral": ("https://api.mistral.ai/v1", "MISTRAL_API_KEY", "mistral-small-latest"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "google/gemma-4-31b-it:free"),
    "cerebras": ("https://api.cerebras.ai/v1", "CEREBRAS_API_KEY", "gpt-oss-120b"),
    "ollama": ("http://localhost:11434/v1", None, "qwen2.5:7b"),  # modèle local, sans clé
}


def fournisseur_de(agent):
    """Fournisseur d'un agent : FOURNISSEUR_<AGENT> (ex. FOURNISSEUR_STRATEGE_BLANC), sinon FOURNISSEUR, sinon mock."""
    return os.getenv(f"FOURNISSEUR_{agent.upper()}") or os.getenv("FOURNISSEUR") or "mock"


def modele(agent):
    """Le modèle LangChain d'un agent. ValueError (affichée dans le front) si la configuration est incomplète."""
    return creer_modele(fournisseur_de(agent))


def secours(agent):
    """Modèles de secours d'un agent, essayés dans l'ordre si son modèle plante (quota dépassé, réseau…).

    Liste dans .env : FOURNISSEURS_SECOURS=groq,mistral,gemini. On saute le fournisseur principal de l'agent
    et ceux dont la clé est vide : on peut donc lister tous les fournisseurs sans avoir toutes les clés.
    """
    principal = fournisseur_de(agent)
    noms = [n.strip() for n in os.getenv("FOURNISSEURS_SECOURS", "").split(",") if n.strip()]
    modeles = []  # liste de (nom du fournisseur, modèle)
    for nom in noms:
        if nom == principal or principal == "mock":
            continue
        if nom != "mock" and nom not in FOURNISSEURS:
            raise ValueError(f"fournisseur de secours inconnu « {nom} » (choix : mock, {', '.join(FOURNISSEURS)})")
        variable = FOURNISSEURS[nom][1] if nom in FOURNISSEURS else None
        if variable and not os.getenv(variable):
            continue  # pas de clé pour ce fournisseur : on le saute
        modeles.append((nom, creer_modele(nom)))
    return modeles


def creer_modele(fournisseur, delai=60, essais=2):
    """Crée le modèle LangChain d'un fournisseur (mock, gemini, groq…).

    delai : secondes max par requête (sinon erreur, et le secours prend le relais) ; essais : nouvelles tentatives.
    """
    if fournisseur == "mock":
        return FauxLLM()
    if fournisseur not in FOURNISSEURS:
        raise ValueError(f"fournisseur inconnu « {fournisseur} » (choix : mock, {', '.join(FOURNISSEURS)})")
    url, variable, modele_defaut = FOURNISSEURS[fournisseur]
    if variable and not os.getenv(variable):
        raise ValueError(f"clé manquante : {variable} dans backend/.env")
    return ChatOpenAI(
        model=os.getenv(f"MODELE_{fournisseur.upper()}") or modele_defaut,
        base_url=url,
        api_key=os.getenv(variable) if variable else "ollama",
        timeout=delai,
        max_retries=essais,
    )


# ── Mode mock : faux LLM pour développer et tester sans clé ni quota ──────────

PLANS = [
    "Contrôler le centre et développer les pièces mineures.",
    "Mettre le roi à l'abri puis attaquer sur l'aile roi.",
    "Mettre la pression sur les pièces adverses mal protégées.",
    "Avancer les pions de l'aile dame pour gagner de l'espace.",
]
EXCLAMATIONS = ["Incroyable !", "Quel coup !", "Oh là là !", "Audacieux !", "Le public retient son souffle !"]


class FauxLLM(BaseChatModel):
    """Modèle LangChain qui joue le scénario attendu de chaque agent, en appelant vraiment ses outils."""

    outils: list[str] = []

    @property
    def _llm_type(self):
        return "mock"

    def bind_tools(self, tools, **kwargs):
        return self.model_copy(update={"outils": [convert_to_openai_tool(t)["function"]["name"] for t in tools]})

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        return ChatResult(generations=[ChatGeneration(message=self._repondre(messages))])

    def _repondre(self, messages):
        dernier = messages[-1]
        resultat = dernier.content if isinstance(dernier, ToolMessage) else None
        outil_precedent = dernier.name if resultat is not None else None

        if "jouer_coup" in self.outils:  # Joueur : regarde les coups légaux, en joue un au hasard
            if outil_precedent == "coups_legaux":
                return _appel("jouer_coup", coup=random.choice(resultat.split(", ")))
            return _appel("coups_legaux")
        if "parler" in self.outils:  # Commentateur : regarde le dernier coup, puis le commente
            if outil_precedent == "dernier_coup":
                phrase = f"{random.choice(EXCLAMATIONS)} {resultat.split('.')[0]}."
                return _appel(random.choice(["parler", "afficher"]), texte=phrase)
            return _appel("dernier_coup")
        if outil_precedent is None:  # Stratège : regarde le plateau, puis donne un plan
            return _appel("voir_plateau")
        return AIMessage(random.choice(PLANS))


def _appel(nom, **args):
    return AIMessage("", tool_calls=[{"name": nom, "args": args, "id": f"mock_{uuid.uuid4().hex[:8]}"}])
