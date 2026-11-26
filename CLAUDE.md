# CLAUDE.md — echecs-agents

Projet du cours d'IA avancée : une partie d'échecs **IA contre IA** jouée par une équipe d'agents, avec un front-end qui montre la partie en direct.

## Sujet du prof : document prioritaire

**`Projet_multiagents_LangChain.md` est le sujet officiel et la grille de notation. Il passe avant tout le reste de ce fichier.** À relire avant toute décision. Points clés :

- Notation /20 : application 4, architecture multiagent 5 (avec **diagramme**), **outils et actions visibles des agents 6**, démo + soutenance 5.
- Les outils doivent agir sur l'application réelle (ici le plateau python-chess) : des actions « entièrement simulées » ne comptent pas. Le mode `mock` sert au développement, **la démo se fait avec de vrais LLM**.
- Soutenance en binôme, 5 à 10 min : diagramme d'architecture, démo de bout en bout fiable, une limite + une piste d'amélioration.
- Bonus facultatifs : serveur ou client **MCP**, **RAG** (base documentaire pour les agents). **Décision de l'utilisateur : pas de bonus.**
- Préparation de l'oral : `docs/soutenance.md` (50 questions probables, réponses, code à montrer). À mettre à jour si le code change (noms de fichiers, outils, chiffres).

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
- **Les consignes donnent un but, pas une recette** (pas d'étapes « 1. appelle tel outil ») : l'agent choisit lui-même ses outils et leur ordre. C'est ce qui le rend agentique, ne pas remettre d'étapes numérotées.
- **Le Joueur se corrige lui-même** : un coup refusé par `jouer_coup` revient à son LLM dans sa propre boucle, qui rejoue. Le middleware `FinSiReussi` (`agents/agent.py`) termine l'agent dès qu'un coup est accepté. Filets de sécurité : `recursion_limit`, relance par l'orchestrateur s'il abandonne sans jouer (3 fois), puis coup légal au hasard (« coup de secours », visible dans le journal), aussi si son LLM plante.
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

Limite de sécurité : partie arrêtée après 100 coups par camp (nulle), réglable avec `MAX_COUPS=` dans `.env` (ex. 3 pour un test économe).

## Fournisseur d'IA (LLM)

Clés gratuites obtenues : **gemini, groq, openrouter** (les autres sont payants, ne pas les utiliser).

- **Un seul fichier parle au fournisseur : `backend/llm.py`.** Tous les fournisseurs gratuits prévus (gemini, groq, mistral, openrouter, cerebras, ollama) ont une API compatible OpenAI : un seul modèle LangChain `ChatOpenAI` pour tous, seuls l'adresse, la clé et le modèle changent. Ajouter un fournisseur = une ligne dans `FOURNISSEURS`. **Exception : Gemini** passe par `ChatGoogleGenerativeAI` (`langchain-google-genai`) : ses modèles récents exigent une `thought_signature` à chaque appel d'outil, que `ChatOpenAI` perd (erreur 400). L'adresse OpenAI de Gemini ne sert plus qu'à lister ses modèles (`liste_modeles.py`).
- **Choix du fournisseur dans `backend/.env`** : `FOURNISSEUR=` pour tous les agents, `FOURNISSEUR_<AGENT>=` (ex. `FOURNISSEUR_JOUEUR_NOIR=groq`) pour un agent précis. Ça répartit les quotas gratuits sur plusieurs clés, et on peut faire jouer un LLM contre un autre. `MODELE_<FOURNISSEUR>=` change de modèle sans toucher au code. `FOURNISSEURS_SECOURS=groq,mistral,…` : si le LLM d'un agent plante (quota…), le middleware `Secours` (`agents/agent.py`) refait la requête avec le suivant (sans clé = sauté) et le note dans le journal. Modèle de config : `backend/.env.example`.
- **Mode `mock` par défaut** (sans clé) : `FauxLLM`, un modèle LangChain maison qui suit le scénario de chaque agent en appelant vraiment ses outils (plan tout fait, coup légal au hasard, commentaire tout fait). Sert à développer et tester sans quota.
- Économiser les requêtes : chaque appel d'outil = une requête de plus. `afficher` et `parler` sont en `return_direct=True` : l'agent s'arrête dès qu'il les appelle, sans requête finale. `jouer_coup` passe par `FinSiReussi` à la place (arrêt seulement si le coup est accepté).
- Les clés vont dans `backend/.env`, jamais dans le code, jamais commitées (`.gitignore`), jamais affichées. Claude ne lit pas `.env`.
- Chaque requête a un délai max de 60 s et 2 nouvelles tentatives (`creer_modele`) ; `resume_erreur()` extrait le vrai message du fournisseur pour le journal.

### Quotas et durée d'une partie

- Coût mesuré : ~4,5 à 5,5 requêtes par demi-coup (Stratège 2, Joueur 2, Commentateur ~0,35 en moyenne). Une partie complète (100 coups par camp) = 800 à 1 100 requêtes et 30 à 60 min : elle vide au moins un quota gratuit.
- Pour la démo (5 à 10 min) : `MAX_COUPS=10` à `15`. Commentateur plutôt sur Groq ou Gemini : OpenRouter gratuit est souvent limité à ~50 requêtes par jour.
- Remise à zéro des quotas (à vérifier, ça change) : par minute au bout d'une minute ; par jour vers 9 h (Gemini, minuit heure de Californie), en continu sur 24 h (Groq), vers 1 h (OpenRouter, minuit UTC). Ne pas faire de longue partie dans les 24 h avant la soutenance.

## Stack

- **Agents** : **LangChain** (obligatoire, demandé par le prof). Chaque agent = `create_agent(modèle, tools=[...], system_prompt=...)`, chaque outil = une fonction décorée `@tool`. LangChain gère la boucle LLM ↔ outils (LangGraph en dessous).
- **Modèles** : `langchain-openai` (`ChatOpenAI` avec l'adresse du fournisseur choisi), `langchain-google-genai` pour Gemini, ou `FauxLLM` en mode mock.
- **Backend** : Python 3.10+, FastAPI + uvicorn, `chess` (python-chess : toutes les règles, coups légaux, échec, mat, roque…). Stockfish optionnel pour `analyser_position()`.
- **Front-end** : une page HTML + JS + CSS servie par FastAPI, sans librairie. Style « arcade pixel » original (polices Pixelify Sans et VT323, blocs crème aux contours noirs à coins coupés, ombres dures ; textes animés en `steps()`, mais pièces qui glissent de façon fluide : l'utilisateur prenait le mouvement saccadé pour un bug), demandé par l'utilisateur. Ne pas recopier l'interface d'un jeu existant : rester sur un style original. Disposition : camps à gauche (LLM de chaque rôle, pièces prises, plan du Stratège), échiquier au centre, Commentateur (portrait SVG animé, bulle avec texte qui glisse mot par mot) et coups à droite. Journal des agents dans un tiroir qu'on ouvre avec un bouton. Bouton « Quitter la partie » pendant une partie (`POST /api/arreter` : arrêt dès que l'agent en cours a fini, vérifié entre deux agents dans `tour()`).
- **L'échiquier a une taille FIXE** (`--case: 80px` en haut de `style.css`, 70 px sur petit écran) : demande forte de l'utilisateur, ne jamais le rendre extensible (les cases s'agrandissaient). Seule exception : les téléphones.
- Pièces : images SVG « cburnett » dans `frontend/pieces/` (licence GPLv2+, attribution dans `pieces/LICENCE.md`), transformées en pixel art au chargement par `pixeliser()` dans `app.js` (dessin 32 × 32 sur un canvas, 2 couleurs, affiché avec `image-rendering: pixelated`). Si ça échoue, les SVG normaux restent affichés.
- Mise à jour du front : il interroge `GET /api/etat` toutes les secondes (simple ; passer en WebSocket seulement si besoin).

## Structure

```
echecs-agents/
  Projet_multiagents_LangChain.md  # sujet officiel du prof + grille de notation (prioritaire)
  docs/architecture.html  # diagrammes pour la soutenance (vue d'ensemble + un tour de jeu), page autonome
  docs/soutenance.md      # 50 questions probables à l'oral, avec réponses et code à montrer
  docs/presentation.html  # diapos de la soutenance (5 min, style arcade pixel) : ← → pour avancer, N = notes, F = plein écran
  README.md            # documentation pour l'équipe : stack, installation, lancement, dépannage
  backend/
    main.py            # FastAPI : POST /api/partie (nouvelle partie), POST /api/arreter (bouton « Quitter la partie »), GET /api/etat, sert le front
    orchestrateur.py   # la boucle de jeu (classe Partie), passe les messages entre agents, tient le plateau
    llm.py             # seul point de contact avec les fournisseurs (+ mode mock)
    agents/
      agent.py         # classe Agent : enveloppe create_agent (LangChain) + journal des outils appelés
      stratege.py      # consigne + outils du Stratège
      joueur.py        # consigne + outils du Joueur
      commentateur.py  # consigne + outils du Commentateur
    liste_modeles.py   # liste les modèles dispo avec les clés de .env (sans les afficher), pour choisir MODELE_<FOURNISSEUR>
    test_partie.py     # vérifications sans clé (partie complète mock + règles multi-agent)
    requirements.txt
    .env.example       # modèle de configuration à copier en .env
  frontend/
    index.html         # camps | échiquier | commentateur + coups ; journal des agents en tiroir
    app.js
    style.css          # --case = taille fixe d'une case
    pieces/            # pièces SVG cburnett (GPLv2+, voir LICENCE.md)
```

Un outil = une fonction Python décorée `@tool` dans le fichier de l'agent. Son nom, sa docstring et ses paramètres typés sont envoyés au LLM : la docstring doit être claire, c'est le mode d'emploi de l'outil pour le LLM.

## Pièges à connaître

- **Un outil ne lève jamais d'exception pour une erreur « normale »** (coup illégal…). LangChain (`ToolNode`) ne rattrape que les arguments invalides et fait planter l'agent pour tout le reste. Renvoyer un texte `"Erreur : …"` (voir `jouer_coup`), que le journal marque ✗.
- **`return_direct=True` arrête l'agent même quand l'outil renvoie une erreur.** Ne pas le mettre sur un outil qui peut échouer (`jouer_coup`) : utiliser `outils_finaux=[...]` d'`Agent` (middleware `FinSiReussi`), qui laisse l'agent se corriger.
- **Un outil renvoie du texte (`str`)**, jamais une liste : LangChain la prendrait pour des blocs de contenu. Ex. `coups_legaux()` renvoie `"e4, Nf3, …"`.
- **`FauxLLM` suit un scénario par type d'agent** (`_repondre` dans `llm.py`), reconnu grâce aux noms des outils. Renommer ou ajouter un outil peut demander d'adapter le mock.
- **Le front lit une photo de l'état** (`Partie.etat`, refaite par `publier()`), jamais le plateau en direct. Après toute modification de la partie, appeler `publier()` (déjà fait par `noter()`, `jouer()` et `commenter()`).
- **Le journal d'un agent s'écrit quand l'agent a fini sa tâche** (relu dans ses messages LangChain), pas pendant.
- **Lire la réponse d'un message avec `.text`, jamais `.content`** : Gemini renvoie une liste de blocs (texte + signature), qui s'affichait en `[object Object]`.
- **Un test d'un modèle doit imiter un agent** (outil sans paramètre + 2ᵉ requête avec le résultat) : l'erreur `thought_signature` de Gemini n'apparaît qu'à la 2ᵉ requête.

## Commandes

Depuis `backend/` (sous fish, remplacer `activate` par `activate.fish`) :

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # puis remplir les clés (facultatif : mock par défaut)
python test_partie.py         # vérifications rapides, sans clé
python liste_modeles.py       # modèles disponibles avec vos clés (OpenRouter : seulement les « :free »)
python liste_modeles.py --tester  # + teste le modèle choisi comme un agent : outil sans paramètre puis lecture du résultat (2 requêtes par fournisseur)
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
- [x] Partie courte (`MAX_COUPS`) et fournisseurs de secours (`FOURNISSEURS_SECOURS`)
- [x] Tester avec les vraies clés (gemini, groq, openrouter) : les 3 marchent (modèles vérifiés avec `liste_modeles.py`)
- [x] Diagramme d'architecture pour la soutenance : `docs/architecture.html` (ouvrir dans le navigateur), à mettre à jour si les agents ou leurs outils changent
- [x] Gemini corrigé (librairie de Google, signatures de pensée) ; 3 fournisseurs qui marchent en partie réelle
- [x] Front-end refait : style arcade pixel, échiquier de taille fixe, bouton « Quitter la partie »
- [x] Questions probables de la soutenance : `docs/soutenance.md`
- [ ] Scénario de démo fiable (`.env` de démo, déroulé minuté, qui dit quoi)
- [ ] Stockfish pour `analyser_position()` (optionnel)
