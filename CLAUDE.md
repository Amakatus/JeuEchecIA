# CLAUDE.md — echecs-agents

Projet du cours d'IA avancée : une partie d'échecs **IA contre IA** jouée par une équipe d'agents, avec un front-end qui montre la partie en direct.

## Règle n°1 : c'est un projet MULTI-AGENT

C'est le critère noté par le prof. Toute modification doit le respecter :

- **Chaque agent a un seul rôle et ses propres outils.** Un agent n'a jamais accès aux outils d'un autre (ex. le Stratège ne peut pas jouer un coup).
- **Les agents communiquent par messages**, passés par l'orchestrateur (ex. le plan du Stratège est donné au Joueur). Pas de variable partagée cachée entre agents.
- **Le Stratège ne donne jamais de coup précis**, seulement une intention en français. Sinon le Joueur ne sert à rien.
- Ne pas fusionner deux agents en un seul « pour simplifier », même si c'est plus court.

## Les agents

5 agents en jeu, de 3 types :

| Agent | Combien | Rôle | Outils |
|---|---|---|---|
| **Stratège** | 1 par camp (blanc, noir) | Analyse la position, décide d'un plan en français | `voir_plateau()`, `historique()`, `analyser_position()` (Stockfish, optionnel) |
| **Joueur** | 1 par camp | Traduit le plan en un coup légal et le joue | `coups_legaux()`, `jouer_coup(coup)` |
| **Commentateur** | 1 pour la partie | Raconte la partie au public | `dernier_coup()`, `afficher(texte)`, `parler(texte)` |

- Le Stratège reçoit seulement « c'est ton tour » : il doit utiliser ses outils pour voir la position. `analyser_position()` n'est pas encore codé.
- Les coups sont en notation algébrique anglaise (`Nf3`, `O-O`), et `jouer_coup` accepte aussi l'UCI (`g1f3`).
- Un coup refusé par `jouer_coup` est renvoyé au Joueur par l'orchestrateur, qui lui redonne la main (3 essais). Ensuite, ou si son LLM plante (quota, réseau…), l'orchestrateur joue un coup légal au hasard (« coup de secours », visible dans le journal).
- Le Commentateur ne parle que sur les moments forts (prise, échec, roque, promotion, fin de partie) pour économiser le quota.
- La voix est faite **dans le navigateur** (`speechSynthesis`, gratuit, sans clé) : `parler(texte)` envoie seulement le texte au front.

## Déroulement d'un tour

```
orchestrateur (boucle Python)
  1. Stratège du camp actif  → plan en français
  2. Joueur du camp actif    → coups_legaux() → jouer_coup(...)
  3. Commentateur            → (si moment fort) afficher / parler
  4. état publié au front, au tour de l'autre camp
```

Limite de sécurité : partie arrêtée après 100 coups (nulle).

## Fournisseur d'IA (LLM) : pas encore choisi

Le prof décidera plus tard pour la clé API (Gemini gratuit envisagé).

- **Un seul fichier parle au fournisseur : `backend/llm.py`.** Tous les fournisseurs gratuits prévus (gemini, groq, mistral, openrouter, cerebras, ollama) ont une API compatible OpenAI : un seul modèle LangChain `ChatOpenAI` pour tous, seuls l'adresse, la clé et le modèle changent. Ajouter un fournisseur = une ligne dans `FOURNISSEURS`.
- **Choix du fournisseur dans `backend/.env`** : `FOURNISSEUR=` pour tous les agents, `FOURNISSEUR_<AGENT>=` (ex. `FOURNISSEUR_JOUEUR_NOIR=groq`) pour un agent précis. Ça répartit les quotas gratuits sur plusieurs clés, et on peut faire jouer un LLM contre un autre. `MODELE_<FOURNISSEUR>=` change de modèle sans toucher au code. Modèle de config : `backend/.env.example`.
- **Mode `mock` par défaut** (sans clé) : `FauxLLM`, un modèle LangChain maison qui suit le scénario de chaque agent en appelant vraiment ses outils (plan tout fait, coup légal au hasard, commentaire tout fait). Sert à développer et tester sans quota.
- Économiser les requêtes : chaque appel d'outil = une requête de plus. Les outils `jouer_coup`, `afficher` et `parler` sont en `return_direct=True` : l'agent s'arrête dès qu'il les appelle, sans requête finale.
- Les clés vont dans `backend/.env`, jamais dans le code, jamais commitées (`.gitignore`), jamais affichées. Claude ne lit pas `.env`.

## Stack

- **Agents** : **LangChain** (obligatoire, demandé par le prof). Chaque agent = `create_agent(modèle, tools=[...], system_prompt=...)`, chaque outil = une fonction décorée `@tool`. LangChain gère la boucle LLM ↔ outils (LangGraph en dessous).
- **Modèles** : `langchain-openai` (`ChatOpenAI` avec l'adresse du fournisseur choisi), ou `FauxLLM` en mode mock.
- **Backend** : Python 3.10+, FastAPI + uvicorn, `chess` (python-chess : toutes les règles, coups légaux, échec, mat, roque…). Stockfish optionnel pour `analyser_position()`.
- **Front-end** : une page HTML + JS + CSS servie par FastAPI. Plateau dessiné en grille CSS avec les pièces Unicode (♔♕…), sans librairie. Affiche : plateau, plan de chaque Stratège, coups joués, commentaires (+ voix).
- Mise à jour du front : il interroge `GET /api/etat` toutes les secondes (simple ; passer en WebSocket seulement si besoin).

## Structure

```
echecs-agents/
  README.md            # documentation pour l'équipe : stack, installation, lancement, dépannage
  backend/
    main.py            # FastAPI : POST /api/partie (nouvelle partie), GET /api/etat, sert le front
    orchestrateur.py   # la boucle de jeu (classe Partie), passe les messages entre agents, tient le plateau
    llm.py             # seul point de contact avec les fournisseurs (+ mode mock)
    agents/
      agent.py         # classe Agent : enveloppe create_agent (LangChain) + journal des outils appelés
      stratege.py      # consigne + outils du Stratège
      joueur.py        # consigne + outils du Joueur
      commentateur.py  # consigne + outils du Commentateur
    test_partie.py     # vérifications sans clé (partie complète mock + règles multi-agent)
    requirements.txt
    .env.example       # modèle de configuration à copier en .env
  frontend/
    index.html         # plateau, plans des Stratèges, commentaires, coups, journal des agents
    app.js
    style.css
```

Un outil = une fonction Python décorée `@tool` dans le fichier de l'agent. Son nom, sa docstring et ses paramètres typés sont envoyés au LLM : la docstring doit être claire, c'est le mode d'emploi de l'outil pour le LLM.

## Pièges à connaître

- **Un outil ne lève jamais d'exception pour une erreur « normale »** (coup illégal…). LangChain (`ToolNode`) ne rattrape que les arguments invalides et fait planter l'agent pour tout le reste. Renvoyer un texte `"Erreur : …"` (voir `jouer_coup`), que le journal marque ✗.
- **`return_direct=True` arrête l'agent même quand l'outil renvoie une erreur.** C'est pour ça que les nouveaux essais du Joueur sont gérés par l'orchestrateur (`tour()`), pas par l'agent lui-même.
- **Un outil renvoie du texte (`str`)**, jamais une liste : LangChain la prendrait pour des blocs de contenu. Ex. `coups_legaux()` renvoie `"e4, Nf3, …"`.
- **`FauxLLM` suit un scénario par type d'agent** (`_repondre` dans `llm.py`), reconnu grâce aux noms des outils. Renommer ou ajouter un outil peut demander d'adapter le mock.
- **Le front lit une photo de l'état** (`Partie.etat`, refaite par `publier()`), jamais le plateau en direct. Après toute modification de la partie, appeler `publier()` (déjà fait par `noter()`, `jouer()` et `commenter()`).
- **Le journal d'un agent s'écrit quand l'agent a fini sa tâche** (relu dans ses messages LangChain), pas pendant.

## Commandes

Depuis `backend/` (sous fish, remplacer `activate` par `activate.fish`) :

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # puis remplir les clés (facultatif : mock par défaut)
python test_partie.py         # vérifications rapides, sans clé
uvicorn main:app --reload     # puis ouvrir http://localhost:8000
```

Après une modification de `.env`, relancer `uvicorn`.

## Conventions

- Répondre en français, code simple et commenté, l'équipe débute.
- Noms en français pour le métier (`stratege`, `jouer_coup`…).
- Proposer avant d'ajouter une fonctionnalité non demandée.
- Après chaque modification du code, lancer `python test_partie.py`. Il vérifie la liste exacte des outils de chaque agent : le mettre à jour quand on ajoute ou renomme un outil.
- `README.md` est la documentation de l'équipe. Le mettre à jour en même temps que ce fichier dès que la stack, les commandes, la configuration (`.env`) ou les agents changent.

## Avancement

- [x] Architecture validée avec le prof (3 types d'agents, IA contre IA, front-end)
- [x] Backend + orchestrateur en mode mock
- [x] Front-end
- [x] Voix du Commentateur (navigateur)
- [x] Changement de fournisseur par `.env` (6 fournisseurs gratuits prêts)
- [x] Agents en LangChain (`create_agent` + `@tool`), demandé par le prof
- [x] README de lancement pour l'équipe
- [ ] Tester avec une vraie clé (en attente du prof), vérifier les noms de modèles
- [ ] Stockfish pour `analyser_position()` (optionnel)
