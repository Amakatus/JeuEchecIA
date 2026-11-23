"""Joueur : reçoit le plan de son Stratège et le traduit en un coup légal sur le plateau."""
from langchain_core.tools import tool

from agents.agent import Agent

CONSIGNE = """Tu es le joueur des {camp}s dans une partie d'échecs.
Ton stratège te donne un plan. Ton rôle : choisir UN coup légal qui suit ce plan, et le jouer.
1. Appelle coups_legaux() pour voir les coups possibles.
2. Appelle jouer_coup(coup) avec un coup de cette liste, écrit exactement pareil."""


def creer_joueur(partie, camp):
    @tool
    def coups_legaux() -> str:
        """Coups légaux de ton camp, en notation algébrique anglaise (N = cavalier, B = fou, R = tour, Q = dame, K = roi, O-O = roque)."""
        return ", ".join(partie.coups_legaux())

    # return_direct : l'agent s'arrête dès que cet outil est appelé (pas de requête en plus pour conclure)
    @tool(return_direct=True)
    def jouer_coup(coup: str) -> str:
        """Joue un coup sur le plateau. coup : un coup de la liste de coups_legaux(), ex. Nf3 ou e4."""
        try:
            return partie.jouer(coup, camp)
        except ValueError as e:  # coup refusé : l'orchestrateur redonne la main au Joueur avec ce message
            return f"Erreur : {e}"

    return Agent(f"joueur_{camp}", CONSIGNE.format(camp=camp), [coups_legaux, jouer_coup], partie)
