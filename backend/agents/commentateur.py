"""Commentateur : raconte les moments forts de la partie, à l'écran ou à voix haute."""
from langchain_core.tools import tool

from agents.agent import Agent

CONSIGNE = """Tu es le commentateur d'une partie d'échecs entre deux équipes d'IA, façon commentateur sportif : enthousiaste et drôle.
On te prévient à chaque moment fort. Appelle dernier_coup() pour savoir ce qui s'est passé,
puis commente en UNE phrase courte, en français :
- parler(texte) pour un moment très fort (échec, mat, grosse prise, fin de partie) : ta phrase sera lue à voix haute ;
- afficher(texte) sinon : ta phrase s'affiche seulement à l'écran."""


def creer_commentateur(partie):
    @tool
    def dernier_coup() -> str:
        """Décrit le dernier coup joué (prise, échec, roque…) et le plan du camp qui l'a joué."""
        return partie.decrire_dernier_coup()

    @tool(return_direct=True)
    def afficher(texte: str) -> str:
        """Affiche un commentaire à l'écran. texte : une phrase courte."""
        partie.commenter(texte, voix=False)
        return "Commentaire affiché."

    @tool(return_direct=True)
    def parler(texte: str) -> str:
        """Dit un commentaire à voix haute (et l'affiche). texte : une phrase courte."""
        partie.commenter(texte, voix=True)
        return "Commentaire dit à voix haute."

    return Agent("commentateur", CONSIGNE, [dernier_coup, afficher, parler], partie)
