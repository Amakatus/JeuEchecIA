"""Un agent = un agent LangChain (create_agent) : un LLM, une consigne et SES outils, rien d'autre.

LangChain gère la boucle : le LLM réfléchit, appelle un de ses outils, lit le résultat… jusqu'à finir.
Un agent ne peut appeler que les outils qu'on lui a donnés (règle multi-agent).
"""
import json

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

import llm


class Agent:
    def __init__(self, nom, consigne, outils, partie):
        self.nom = nom
        self.outils = {o.name: o for o in outils}
        self.agent = create_agent(llm.modele(nom), tools=outils, system_prompt=consigne, name=nom)
        self.noter = partie.noter  # écrit dans le journal affiché par le front

    def executer(self, message):
        """Donne une tâche à l'agent et renvoie sa réponse finale (ou le résultat de son outil final)."""
        # recursion_limit : ~5 allers-retours LLM ↔ outil maximum, sinon erreur (rattrapée par l'orchestrateur)
        resultat = self.agent.invoke({"messages": [HumanMessage(message)]}, {"recursion_limit": 12})
        self.journaliser(resultat["messages"])
        return resultat["messages"][-1].content

    def journaliser(self, messages):
        """Recopie dans le journal chaque outil appelé par l'agent, avec ses arguments et son résultat."""
        appels = {a["id"]: a["args"] for m in messages if isinstance(m, AIMessage) for a in m.tool_calls}
        for m in messages:
            if isinstance(m, ToolMessage):
                args = appels.get(m.tool_call_id)
                args = json.dumps(args, ensure_ascii=False) if args else ""
                reussi = m.status != "error" and not str(m.content).startswith("Erreur")
                self.noter(self.nom, f"{m.name}({args}) " + ("✓" if reussi else f"✗ {m.content}"))
