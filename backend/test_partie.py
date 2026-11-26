"""Vérification rapide, sans clé ni serveur :  python test_partie.py"""
import os

os.environ["FOURNISSEUR"] = "mock"
os.environ["PAUSE_SECONDES"] = "0"

from orchestrateur import Partie  # noqa: E402


def jouer(partie, joueur, coup):
    return partie.agents[joueur].outils["jouer_coup"].invoke({"coup": coup})


# 1. Une partie complète en mode mock va jusqu'au bout, avec les 3 types d'agents
p = Partie()
p.jouer_partie()
assert p.statut == "terminée", p.statut
assert p.plateau.move_stack and p.resultat
assert {j["agent"] for j in p.journal} >= {"stratege_blanc", "joueur_noir", "commentateur"}
assert not any("✗" in j["texte"] or "erreur" in j["texte"] for j in p.journal), "un outil a échoué en mode mock"
print(f"Partie OK : {p.resultat}, {len(p.plateau.move_stack)} demi-coups, {len(p.commentaires)} commentaires")

# 2. Règle multi-agent : chaque type d'agent n'a que SES outils
assert set(p.agents["stratege_blanc"].outils) == {"voir_plateau", "historique"}
assert set(p.agents["joueur_blanc"].outils) == {"coups_legaux", "jouer_coup"}
assert set(p.agents["commentateur"].outils) == {"dernier_coup", "afficher", "parler"}

# 3. Un joueur ne joue que pour son camp, et que des coups légaux
p = Partie()
assert jouer(p, "joueur_noir", "e5").startswith("Erreur")  # c'est aux blancs
assert jouer(p, "joueur_blanc", "e5").startswith("Erreur")  # illégal
assert jouer(p, "joueur_blanc", "Nf3") == "Coup joué : Nf3"
assert jouer(p, "joueur_noir", "d7d5") == "Coup joué : d5"  # notation UCI acceptée aussi
assert p.historique() == "1. Nf3 d5", p.historique()

# 4. Configuration invalide : erreur claire, pas de plantage
os.environ["FOURNISSEUR"] = "inconnu"
assert Partie().statut.startswith("erreur : fournisseur inconnu")

# 5. Fournisseurs de secours : on saute le fournisseur principal et ceux sans clé
os.environ["FOURNISSEUR"] = "groq"
os.environ["GROQ_API_KEY"] = "fausse-cle-de-test"
os.environ["FOURNISSEURS_SECOURS"] = "groq,mistral,mock"
os.environ.pop("MISTRAL_API_KEY", None)
import llm  # noqa: E402
assert [nom for nom, _ in llm.secours("joueur_blanc")] == ["mock"]
os.environ["FOURNISSEURS_SECOURS"] = "inconnu"
assert Partie().statut.startswith("erreur : fournisseur de secours inconnu")

# 6. Gemini passe par la librairie officielle de Google (signatures de pensée), les autres par ChatOpenAI
os.environ["GEMINI_API_KEY"] = "fausse-cle-de-test"
assert type(llm.creer_modele("gemini")).__name__ == "ChatGoogleGenerativeAI"
assert type(llm.creer_modele("groq")).__name__ == "ChatOpenAI"
assert llm.creer_modele("gemini", delai=30, essais=0).max_retries == 0

# 7. « Quitter la partie » : arrêt demandé entre deux agents, aucun coup joué ensuite
os.environ["FOURNISSEUR"] = "mock"
p = Partie()
stratege_reel = p.agents["stratege_blanc"].executer
def stratege_puis_arret(message):
    reponse = stratege_reel(message)
    p.arreter = True                          # le bouton est cliqué pendant que le Stratège réfléchit
    return reponse
p.agents["stratege_blanc"].executer = stratege_puis_arret
p.jouer_partie()
assert p.resultat == "partie arrêtée" and not p.plateau.move_stack, (p.resultat, p.plateau.move_stack)

# 8. Réponse en blocs (comme Gemini : texte + signature) : l'agent renvoie quand même un simple texte
from langchain_core.messages import AIMessage  # noqa: E402
p = Partie()
bloc = [{"type": "text", "text": "Prendre le centre.", "extras": {"signature": "abc"}}]
p.agents["stratege_blanc"].agent.invoke = lambda *args, **kwargs: {"messages": [AIMessage(content=bloc)]}
assert p.agents["stratege_blanc"].executer("C'est ton tour.") == "Prendre le centre."

# 9. Le Joueur se corrige LUI-MÊME : coup refusé → il lit l'erreur dans sa boucle et rejoue, sans l'orchestrateur
from langchain_core.messages import ToolMessage  # noqa: E402

class JoueurQuiSeTrompe(llm.FauxLLM):
    def _repondre(self, messages):
        if isinstance(messages[-1], ToolMessage) and messages[-1].name == "coups_legaux":
            return llm._appel("jouer_coup", coup="Ke2")   # illégal au premier coup
        return super()._repondre(messages)

modele_reel = llm.modele
llm.modele = lambda agent: JoueurQuiSeTrompe()
p = Partie()
llm.modele = modele_reel
reponse = p.agents["joueur_blanc"].executer("Plan de ton stratège : prendre le centre. Joue un coup qui suit ce plan.")
journal = [j["texte"] for j in p.journal if j["agent"] == "joueur_blanc"]
assert reponse.startswith("Coup joué") and len(p.plateau.move_stack) == 1, (reponse, journal)
assert "✗" in journal[1] and journal[2].endswith("✓"), journal   # coups_legaux ✓, jouer_coup ✗, jouer_coup ✓
print("Auto-correction du Joueur OK :", " | ".join(journal))

print("Tous les tests passent.")
