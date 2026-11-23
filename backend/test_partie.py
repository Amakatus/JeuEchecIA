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

print("Tous les tests passent.")
