"""Stratège : analyse la position et donne un plan en français à son Joueur. Ne joue jamais."""
from langchain_core.tools import tool

from agents.agent import Agent

CONSIGNE = """Tu es le stratège des {camp}s dans une partie d'échecs.
Ton rôle : analyser la position et donner à ton joueur un PLAN court (2 phrases maximum), en français.
Tu ne donnes JAMAIS de coup précis (pas de « e2e4 » ni de « Cf3 ») : c'est ton joueur qui choisit le coup.
Tu ne connais pas la position : observe la partie avec tes outils, ceux dont tu as besoin, puis réponds seulement par ton plan."""


def creer_stratege(partie, camp):
    @tool
    def voir_plateau() -> str:
        """Plateau actuel (majuscules = blancs, minuscules = noirs, . = case vide) et camp qui a le trait."""
        return partie.plateau_texte()

    @tool
    def historique() -> str:
        """Liste des coups joués depuis le début de la partie, en notation algébrique anglaise."""
        return partie.historique() or "Aucun coup joué pour l'instant."

    return Agent(f"stratege_{camp}", CONSIGNE.format(camp=camp), [voir_plateau, historique], partie)
