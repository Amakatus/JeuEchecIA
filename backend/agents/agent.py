"""Un agent = un agent LangChain (create_agent) : un LLM, une consigne et SES outils, rien d'autre.

LangChain gère la boucle : le LLM réfléchit, appelle un de ses outils, lit le résultat… jusqu'à finir.
Un agent ne peut appeler que les outils qu'on lui a donnés (règle multi-agent).
"""
import json

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.errors import GraphBubbleUp

import llm


class Agent:
    def __init__(self, nom, consigne, outils, partie):
        self.nom = nom
        self.outils = {o.name: o for o in outils}
        # Fournisseurs de secours (FOURNISSEURS_SECOURS dans .env) : si le LLM plante (quota dépassé…),
        # LangChain réessaie la même requête avec le suivant de la liste, sans arrêter l'agent.
        self.noter = partie.noter  # écrit dans le journal affiché par le front
        secours = llm.secours(nom)
        middleware = [Secours(self, llm.fournisseur_de(nom), secours)] if secours else []
        self.agent = create_agent(llm.modele(nom), tools=outils, system_prompt=consigne, name=nom,
                                  middleware=middleware)

    def executer(self, message):
        """Donne une tâche à l'agent et renvoie sa réponse finale (ou le résultat de son outil final)."""
        # recursion_limit : ~5 allers-retours LLM ↔ outil maximum, sinon erreur (rattrapée par l'orchestrateur)
        resultat = self.agent.invoke({"messages": [HumanMessage(message)]}, {"recursion_limit": 12})
        self.journaliser(resultat["messages"])
        # .text et pas .content : certains fournisseurs (Gemini) renvoient une liste de blocs
        # (texte + signature de pensée) au lieu d'un simple texte ; .text n'en garde que le texte.
        return resultat["messages"][-1].text.strip()

    def journaliser(self, messages):
        """Recopie dans le journal chaque outil appelé par l'agent, avec ses arguments et son résultat."""
        appels = {a["id"]: a["args"] for m in messages if isinstance(m, AIMessage) for a in m.tool_calls}
        for m in messages:
            if isinstance(m, ToolMessage):
                args = appels.get(m.tool_call_id)
                args = json.dumps(args, ensure_ascii=False) if args else ""
                reussi = m.status != "error" and not str(m.content).startswith("Erreur")
                self.noter(self.nom, f"{m.name}({args}) " + ("✓" if reussi else f"✗ {m.content}"))


class Secours(AgentMiddleware):
    """Middleware LangChain : si le LLM plante (quota dépassé, réseau…), refait la même requête
    avec le fournisseur de secours suivant, et le note dans le journal (pour voir les quotas atteints)."""

    def __init__(self, agent, principal, secours):
        super().__init__()
        self.agent, self.principal, self.secours = agent, principal, secours

    def wrap_model_call(self, request, handler):
        try:
            return handler(request)
        except GraphBubbleUp:  # signal interne de LangGraph, pas une vraie erreur
            raise
        except Exception as e:
            erreur, fournisseur = e, self.principal
        for nom, modele in self.secours:
            self.agent.noter(self.agent.nom, f"✗ {fournisseur} en panne ({llm.resume_erreur(erreur, 160)}) → secours : {nom}")
            try:
                return handler(request.override(model=modele))
            except GraphBubbleUp:
                raise
            except Exception as e:
                erreur, fournisseur = e, nom
        raise erreur  # tous en panne : l'orchestrateur jouera un coup de secours
