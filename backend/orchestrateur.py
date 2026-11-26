"""Chef d'orchestre : fait jouer les agents à tour de rôle et leur passe les messages.

Il ne réfléchit pas à la place des agents : il tient le plateau (python-chess), donne la parole
au bon agent au bon moment et publie l'état de la partie pour le front-end.
"""
import os
import random
import time

import chess

import llm
from agents.commentateur import creer_commentateur
from agents.joueur import creer_joueur
from agents.stratege import creer_stratege

CAMPS = {chess.WHITE: "blanc", chess.BLACK: "noir"}
FINS = {
    chess.Termination.CHECKMATE: "échec et mat",
    chess.Termination.STALEMATE: "pat",
    chess.Termination.INSUFFICIENT_MATERIAL: "matériel insuffisant",
    chess.Termination.THREEFOLD_REPETITION: "triple répétition",
    chess.Termination.FIVEFOLD_REPETITION: "quintuple répétition",
    chess.Termination.FIFTY_MOVES: "règle des 50 coups",
    chess.Termination.SEVENTYFIVE_MOVES: "règle des 75 coups",
}


def max_coups():
    """Nombre de coups par camp avant la nulle : MAX_COUPS dans .env (ex. 3 pour un test économe), 100 par défaut."""
    return int(os.getenv("MAX_COUPS", "100"))


class Partie:
    def __init__(self):
        self.id = time.time()
        self.plateau = chess.Board()
        self.plans = {"blanc": "", "noir": ""}
        self.commentaires = []
        self.journal = []
        self.dernier = None  # détails du dernier coup, pour le Commentateur
        self.statut = "en attente"
        self.resultat = ""
        self.arreter = False

        # L'équipe : 5 agents LangChain de 3 types, chacun avec ses propres outils
        noms = ["stratege_blanc", "joueur_blanc", "stratege_noir", "joueur_noir", "commentateur"]
        self.fournisseurs = {nom: llm.fournisseur_de(nom) for nom in noms}
        self.agents = {}
        try:
            agents = [creer_stratege(self, "blanc"), creer_joueur(self, "blanc"),
                      creer_stratege(self, "noir"), creer_joueur(self, "noir"), creer_commentateur(self)]
            self.agents = {a.nom: a for a in agents}
        except ValueError as e:  # fournisseur inconnu ou clé manquante : affiché dans le front
            self.statut = f"erreur : {e}"
        self.publier()

    # ── La boucle de jeu ────────────────────────────────────────────────────────

    def jouer_partie(self):
        """Joue la partie du début à la fin (lancée dans un thread par main.py)."""
        if self.statut != "en attente":  # configuration invalide : l'erreur est déjà affichée
            return
        try:
            self.statut = "en cours"
            self.publier()
            while not (self.arreter or self.plateau.is_game_over(claim_draw=True)
                       or len(self.plateau.move_stack) >= 2 * max_coups()):
                self.tour()
                if not self.arreter:
                    time.sleep(float(os.getenv("PAUSE_SECONDES", "1")))
            self.terminer()
        except Exception as e:
            self.statut = f"erreur : {e}"
            self.publier()

    def tour(self):
        camp = CAMPS[self.plateau.turn]
        stratege, joueur = self.agents[f"stratege_{camp}"], self.agents[f"joueur_{camp}"]

        # 1. Le Stratège analyse et décide d'un plan
        plan = self.demander(stratege, f"C'est au tour des {camp}s. Quel est ton plan ?") or "(pas de plan)"
        self.plans[camp] = plan
        self.noter(stratege.nom, f"→ {joueur.nom} : {plan}")
        if self.arreter:  # bouton « Quitter la partie » : on s'arrête dès que l'agent en cours a fini
            return

        # 2. Le Joueur reçoit le plan (message entre agents) et joue un coup. Si son coup est refusé, il se
        #    corrige lui-même dans sa propre boucle (agents/agent.py, FinSiReussi). Filet de sécurité : s'il
        #    abandonne sans avoir joué (réponse en texte), l'orchestrateur le relance, 3 fois maximum.
        demi_coups = len(self.plateau.move_stack)
        message = f"Plan de ton stratège : {plan}\nJoue un coup qui suit ce plan."
        for _ in range(3):
            if self.arreter:
                return
            reponse = self.demander(joueur, message)
            if len(self.plateau.move_stack) > demi_coups or reponse is None:  # coup joué, ou LLM en panne
                break
            message = f"Plan de ton stratège : {plan}\nTu n'as pas encore joué ({reponse}). Joue un coup légal."
        if self.arreter:
            return
        if len(self.plateau.move_stack) == demi_coups:  # le Joueur n'a pas réussi : coup de secours
            coup = random.choice(self.coups_legaux())
            self.jouer(coup, camp)
            self.noter("orchestrateur", f"coup de secours pour les {camp}s : {coup}")

        # 3. Le Commentateur, seulement sur les moments forts (économise les requêtes)
        d = self.dernier
        if d["prise"] or d["echec"] or d["roque"] or d["promotion"]:
            self.demander(self.agents["commentateur"], "Moment fort ! Commente le dernier coup.")

    def terminer(self):
        fin = self.plateau.outcome(claim_draw=True)
        if self.arreter:
            self.resultat = "partie arrêtée"
        elif fin is None:
            self.resultat = f"nulle (limite de {max_coups()} coups)"
        elif fin.winner is None:
            self.resultat = f"nulle ({FINS.get(fin.termination, fin.termination.name)})"
        else:
            self.resultat = f"victoire des {CAMPS[fin.winner]}s ({FINS.get(fin.termination, fin.termination.name)})"
        self.statut = "terminée"
        self.noter("orchestrateur", f"fin de partie : {self.resultat}")
        if not self.arreter:
            self.demander(self.agents["commentateur"], f"La partie est finie : {self.resultat}. Fais ton dernier commentaire.")

    def demander(self, agent, message):
        """Envoie un message à un agent. Une erreur (quota, réseau…) est notée sans arrêter la partie."""
        try:
            return agent.executer(message)
        except Exception as e:
            self.noter(agent.nom, f"erreur : {llm.resume_erreur(e)}")
            return None

    # ── Ce que les outils des agents utilisent ────────────────────────────────

    def plateau_texte(self):
        lignes = [f"{8 - i} {ligne}" for i, ligne in enumerate(str(self.plateau).splitlines())]
        return "\n".join(lignes + ["  a b c d e f g h",
                                   f"Trait aux {CAMPS[self.plateau.turn]}s.",
                                   f"FEN : {self.plateau.fen()}"])

    def historique(self):
        return chess.Board().variation_san(self.plateau.move_stack)

    def coups_legaux(self):
        return [self.plateau.san(coup) for coup in self.plateau.legal_moves]

    def jouer(self, coup, camp):
        """Joue un coup pour `camp`. ValueError si ce n'est pas son tour ou si le coup est illégal."""
        if CAMPS[self.plateau.turn] != camp:
            raise ValueError(f"ce n'est pas le tour des {camp}s")
        for lire in (self.plateau.parse_san, self.plateau.parse_uci):  # accepte « Nf3 » ou « g1f3 »
            try:
                move = lire(str(coup).strip())
                break
            except ValueError:
                pass
        else:
            raise ValueError(f"coup illégal ou mal écrit : {coup}")
        self.dernier = {
            "camp": camp,
            "san": self.plateau.san(move),
            "prise": self.plateau.is_capture(move),
            "roque": self.plateau.is_castling(move),
            "promotion": move.promotion is not None,
        }
        self.plateau.push(move)
        self.dernier["echec"] = self.plateau.is_check()
        self.dernier["mat"] = self.plateau.is_checkmate()
        self.publier()
        return f"Coup joué : {self.dernier['san']}"

    def decrire_dernier_coup(self):
        d = self.dernier
        if not d:
            return "Aucun coup joué pour l'instant."
        details = [mot for mot, oui in (("prise", d["prise"]), ("roque", d["roque"]), ("promotion", d["promotion"]),
                                        ("échec et mat" if d["mat"] else "échec", d["echec"])) if oui]
        texte = f"Les {d['camp']}s ont joué {d['san']}" + (f" ({', '.join(details)})" if details else "")
        texte += f". Leur plan : {self.plans[d['camp']]}"
        return texte + (f" Partie terminée : {self.resultat}." if self.resultat else "")

    def commenter(self, texte, voix):
        self.commentaires.append({"texte": str(texte), "voix": voix})
        self.publier()

    # ── Ce que voit le front-end ──────────────────────────────────────────────

    def noter(self, agent, texte):
        self.journal.append({"agent": agent, "texte": texte})
        self.publier()

    def publier(self):
        # Le front lit une photo de l'état prise par le thread de jeu : jamais un plateau à moitié modifié.
        self.etat = {
            "id": self.id,
            "statut": self.statut,
            "resultat": self.resultat,
            "fen": self.plateau.fen(),
            "dernier_coup": self.plateau.peek().uci() if self.plateau.move_stack else None,
            "trait": CAMPS[self.plateau.turn],
            "coups": self.historique(),
            "plans": dict(self.plans),
            "commentaires": list(self.commentaires),
            "journal": self.journal[-40:],
            "fournisseurs": self.fournisseurs,
        }
