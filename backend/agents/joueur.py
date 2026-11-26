"""Joueur : reçoit le plan de son Stratège et le traduit en un coup légal sur le plateau."""
from langchain_core.tools import tool

from agents.agent import Agent

# La consigne donne un BUT, pas une recette : c'est l'agent qui décide quels outils appeler, et dans quel ordre.
CONSIGNE = """Tu es le joueur des {camp}s dans une partie d'échecs.
Ton stratège te donne un plan. Ton but : que ton camp ait joué UN coup légal qui suit ce plan.
Tu ne vois pas le plateau : sers-toi de tes outils. Ta tâche est finie dès qu'un coup est accepté.
Si un coup est refusé, lis l'erreur et corrige-toi."""


def creer_joueur(partie, camp):
    @tool
    def coups_legaux() -> str:
        """Coups légaux de ton camp, en notation algébrique anglaise (N = cavalier, B = fou, R = tour, Q = dame, K = roi, O-O = roque)."""
        return ", ".join(partie.coups_legaux())

    # Outil final : l'agent s'arrête dès qu'un coup est ACCEPTÉ (FinSiReussi dans agent.py).
    # S'il est refusé, l'agent lit l'erreur et réessaie lui-même, dans sa propre boucle.
    @tool
    def jouer_coup(coup: str) -> str:
        """Joue un coup sur le plateau. coup : un coup de la liste de coups_legaux(), ex. Nf3 ou e4."""
        try:
            return partie.jouer(coup, camp)
        except ValueError as e:  # coup refusé : le message revient au LLM du Joueur, qui choisit un autre coup
            return f"Erreur : {e}. Choisis un autre coup."

    return Agent(f"joueur_{camp}", CONSIGNE.format(camp=camp), [coups_legaux, jouer_coup], partie,
                 outils_finaux=["jouer_coup"])
