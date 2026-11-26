# ♞ Échecs multi-agent

Projet du cours d'IA avancée : une partie d'échecs **IA contre IA**, jouée par une équipe de **5 agents LangChain** qui ont chacun un rôle et des outils différents. Un front-end web montre la partie en direct : le plateau, le plan de chaque camp, les commentaires (à l'écran et à voix haute) et le journal de tout ce que font les agents.

## Sommaire

1. [L'architecture multi-agent](#1-larchitecture-multi-agent)
2. [La stack technique](#2-la-stack-technique)
3. [Installer et lancer le projet](#3-installer-et-lancer-le-projet)
4. [Brancher une vraie IA (clé API gratuite)](#4-brancher-une-vraie-ia-clé-api-gratuite)
5. [Modifier le projet](#5-modifier-le-projet)
6. [Dépannage](#6-dépannage)

---

## 1. L'architecture multi-agent

### Les agents

5 agents de 3 types différents. **Chaque agent n'a accès qu'à ses propres outils.**

| Agent | Combien | Rôle | Ses outils |
|---|---|---|---|
| **Stratège** | 1 par camp | Analyse la position et donne un **plan en français** à son Joueur. Ne donne jamais de coup précis. | `voir_plateau()`, `historique()` |
| **Joueur** | 1 par camp | Traduit le plan de son Stratège en **un coup légal**, et le joue. | `coups_legaux()`, `jouer_coup(coup)` |
| **Commentateur** | 1 pour la partie | Commente les moments forts, à l'écran ou à voix haute. | `dernier_coup()`, `afficher(texte)`, `parler(texte)` |

### Le déroulement d'un tour

L'**orchestrateur** (une boucle Python) donne la parole aux agents à tour de rôle et leur transmet les messages :

```
                     ┌──────────────────────────── Orchestrateur ────────────────────────────┐
                     │                                                                       │
 « C'est ton tour »  ▼          plan en français                  « Moment fort ! »          │
              ┌────────────┐   ─────────────────►  ┌────────────┐   ─────────────────►  ┌──────────────┐
              │  STRATÈGE  │                       │   JOUEUR   │                       │ COMMENTATEUR │
              └─────┬──────┘                       └─────┬──────┘                       └──────┬───────┘
                    │ voir_plateau()                     │ coups_legaux()                      │ dernier_coup()
                    │ historique()                       │ jouer_coup("Nf3")                   │ afficher() / parler()
                    ▼                                    ▼                                     ▼
              ┌──────────────────────────── Partie (plateau python-chess) ────────────────────────────┐
              └─────────────────────────────────────────┬─────────────────────────────────────────────┘
                                                        │ GET /api/etat (chaque seconde)
                                                        ▼
                                              Front-end (navigateur)
```

1. Le **Stratège** du camp qui joue regarde le plateau avec ses outils et répond par un plan (« Développe le cavalier et prépare le roque »).
2. L'orchestrateur **transmet ce plan au Joueur**, qui choisit un coup et le joue. Si le coup est refusé, le Joueur lit l'erreur et **se corrige lui-même** en rejouant un autre coup. S'il abandonne sans jouer, l'orchestrateur le relance (3 fois) ; en dernier recours, ou si l'IA ne répond pas (quota, réseau), l'orchestrateur joue un **coup de secours** au hasard.
3. Sur un moment fort (prise, échec, roque, promotion, fin de partie), le **Commentateur** est prévenu et commente.
4. Au tour de l'autre camp. La partie s'arrête au mat, au pat, sur une nulle, ou après 100 coups (`MAX_COUPS` dans `.env`).

---

## 2. La stack technique

| Couche | Technologie | Rôle dans le projet |
|---|---|---|
| **Agents** | [LangChain](https://docs.langchain.com/) (`langchain`) | Chaque agent est créé avec `create_agent(modèle, tools, system_prompt)`. LangChain gère la boucle « le LLM réfléchit → appelle un outil → lit le résultat → … ». |
| **Outils des agents** | LangChain `@tool` | Une fonction Python décorée `@tool` devient un outil : son nom, sa docstring et ses paramètres sont envoyés au LLM. |
| **Modèles d'IA** | `langchain-openai` (`ChatOpenAI`), `langchain-google-genai` | Un seul type de modèle (`ChatOpenAI`) pour les fournisseurs gratuits compatibles OpenAI (Groq, Mistral, OpenRouter, Cerebras, Ollama). Gemini passe par la librairie officielle de Google, qui gère les « signatures de pensée » exigées par ses modèles récents pour utiliser des outils. |
| **Mode sans clé** | `FauxLLM` (modèle LangChain maison) | Faux LLM qui joue le rôle de chaque agent en appelant vraiment ses outils. Pour développer et tester sans clé ni quota. |
| **Règles des échecs** | `chess` (python-chess) | Coups légaux, échec, mat, pat, roque, promotion, nulles… Aucune règle codée à la main. |
| **Serveur web** | FastAPI + uvicorn | Trois routes : `POST /api/partie` (nouvelle partie), `POST /api/arreter` (bouton « Quitter la partie » : arrêt dès que l'agent en cours a fini) et `GET /api/etat` (état de la partie). Sert aussi le front. |
| **Configuration** | `python-dotenv` | Lit les clés et le choix des fournisseurs dans `backend/.env`. |
| **Front-end** | HTML + CSS + JavaScript, sans framework | Style arcade pixel. Échiquier de taille fixe (cases de 80 px, réglables avec `--case` dans `style.css`), pièces SVG transformées en pixel art dans le navigateur, rafraîchi chaque seconde. Journal des agents dans un tiroir (bouton en haut). |
| **Voix** | Web Speech API du navigateur (`speechSynthesis`) | Lit à voix haute les commentaires de `parler()`. Gratuit, sans clé. |

### Les fichiers

```
echecs-agents/
├── README.md              ← ce fichier
├── Projet_multiagents_LangChain.md ← sujet du prof et grille de notation
├── docs/
│   ├── architecture.html  ← diagrammes pour la soutenance (ouvrir dans le navigateur)
│   ├── presentation.html  ← diapos de la soutenance (← → pour avancer, N = notes dans une fenêtre à part)
│   └── soutenance.md      ← 50 questions probables à l'oral, avec réponses et code à montrer
├── backend/
│   ├── main.py            ← serveur web (FastAPI)
│   ├── orchestrateur.py   ← la boucle de jeu : passe la parole et les messages entre agents
│   ├── llm.py             ← choix du fournisseur d'IA (le seul fichier qui en dépend) + FauxLLM
│   ├── agents/
│   │   ├── agent.py       ← classe commune : un agent LangChain + son journal
│   │   ├── stratege.py    ← consigne + outils du Stratège
│   │   ├── joueur.py      ← consigne + outils du Joueur
│   │   └── commentateur.py← consigne + outils du Commentateur
│   ├── liste_modeles.py   ← modèles disponibles avec vos clés (--tester : vérifie qu'ils marchent)
│   ├── test_partie.py     ← vérifications automatiques (sans clé)
│   ├── requirements.txt   ← dépendances Python
│   └── .env.example       ← modèle de configuration
└── frontend/
    ├── index.html          # camps à gauche, échiquier au centre, Commentateur et coups à droite
    ├── app.js
    ├── style.css           # --case en haut du fichier = taille d'une case
    └── pieces/             # pièces SVG « cburnett » (licence GPLv2+, voir pieces/LICENCE.md)
```

---

## 3. Installer et lancer le projet

### Prérequis

- **Python 3.10 ou plus récent** (testé avec 3.14). Vérifier avec `python3 --version` (sous Windows : `python --version`).
- Un navigateur récent (Chrome, Edge ou Firefox).
- **Aucune clé API n'est nécessaire pour démarrer** : le projet tourne en mode `mock` par défaut.

### Installation (une seule fois)

Toutes les commandes se lancent **depuis le dossier `backend/`**.

**Linux / macOS (bash, zsh)**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

**Linux avec fish** : la même chose, en remplaçant la 3ᵉ ligne par `source .venv/bin/activate.fish`.

**Windows (PowerShell)**

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

> Si PowerShell refuse d'activer l'environnement (« l'exécution de scripts est désactivée »), lancer une fois `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, puis recommencer.

### Lancer le projet

À chaque fois, depuis `backend/`, avec l'environnement activé (la ligne `activate` ci-dessus) :

```bash
uvicorn main:app --reload
```

Puis ouvrir **http://localhost:8000** et cliquer sur **« Nouvelle partie »**.

Pour arrêter le serveur : `Ctrl + C` dans le terminal.

### Vérifier que tout marche

```bash
python test_partie.py
```

Le script joue une partie complète en mode mock et vérifie les règles multi-agent : chaque agent n'a que ses outils, un Joueur ne peut pas jouer pour l'adversaire, les coups illégaux sont refusés. Il doit finir par `Tous les tests passent.`

---

## 4. Brancher une vraie IA (clé API gratuite)

Tout se règle dans le fichier **`backend/.env`**, sans toucher au code. Après chaque modification, **relancer `uvicorn`**.

### Étape 1 : créer une clé gratuite

| Fournisseur | Valeur dans `.env` | Où créer la clé | Variable de la clé |
|---|---|---|---|
| Google Gemini | `gemini` | https://aistudio.google.com/apikey | `GEMINI_API_KEY` |
| Groq | `groq` | https://console.groq.com/keys | `GROQ_API_KEY` |
| Mistral | `mistral` | https://console.mistral.ai/api-keys | `MISTRAL_API_KEY` |
| OpenRouter | `openrouter` | https://openrouter.ai/keys | `OPENROUTER_API_KEY` |
| Cerebras | `cerebras` | https://cloud.cerebras.ai | `CEREBRAS_API_KEY` |
| Ollama (IA locale sur votre PC) | `ollama` | pas de clé : installer https://ollama.com puis `ollama pull qwen2.5:7b` | — |

Les offres gratuites et leurs quotas changent souvent : vérifiez-les sur le site de chaque fournisseur.

### Étape 2 : remplir `.env`

```ini
FOURNISSEUR=gemini
GEMINI_API_KEY=collez-votre-clé-ici
```

### Options utiles

**Un fournisseur différent par agent.** Ça répartit les quotas gratuits sur plusieurs clés, et ça permet de faire jouer une IA contre une autre :

```ini
FOURNISSEUR=gemini                 # par défaut pour tous les agents
FOURNISSEUR_STRATEGE_NOIR=groq     # sauf le Stratège des noirs…
FOURNISSEUR_JOUEUR_NOIR=groq       # …et le Joueur des noirs
```

Noms d'agents possibles : `STRATEGE_BLANC`, `JOUEUR_BLANC`, `STRATEGE_NOIR`, `JOUEUR_NOIR`, `COMMENTATEUR`. Le fournisseur de chaque agent s'affiche au-dessus et en dessous du plateau.

**Fournisseurs de secours.** Si le fournisseur d'un agent plante (quota dépassé, réseau…), l'agent refait la même requête avec le suivant de la liste. Les fournisseurs sans clé sont sautés, on peut donc tous les lister :

```ini
FOURNISSEURS_SECOURS=groq,mistral,gemini,cerebras,openrouter
```

Le journal affiche alors `✗ gemini en panne (…) → secours : groq`. Le fournisseur principal est réessayé à chaque requête (un quota par minute se libère vite). Si tous sont en panne, l'orchestrateur joue un coup de secours.

**Changer de modèle.** Les noms de modèles gratuits changent souvent. Pour voir ceux disponibles avec vos clés (le modèle utilisé est marqué `→`, et chez OpenRouter seuls les modèles gratuits `:free` qui savent utiliser des outils sont listés) :

```bash
python liste_modeles.py            # gratuit : liste seulement
python liste_modeles.py --tester   # + 1 vraie requête par fournisseur : le modèle choisi sait-il utiliser les outils ?
```

Nos agents ont besoin d'un modèle qui sait **utiliser des outils** (tool calling). Beaucoup de modèles de la liste ne le savent pas (images, voix, embeddings, petits modèles) : vérifier avec `--tester`.

Si un modèle n'existe plus :

```ini
MODELE_GEMINI=nom-du-modèle-actuel
```

**Ralentir la partie** (pour suivre, ou pour respecter un quota par minute) :

```ini
PAUSE_SECONDES=3
```

**Partie courte** (pour tester une clé sans vider le quota) : nombre de coups par camp avant la nulle, 100 par défaut.

```ini
MAX_COUPS=3
```

### Sécurité des clés

- La clé va **uniquement** dans `backend/.env`, jamais dans le code.
- `.env` est dans `.gitignore` : il ne part pas sur GitHub. Ne le désactivez pas.
- Ne partagez jamais une clé dans un message, une capture d'écran ou un commit. Chaque membre de l'équipe crée la sienne.

---

## 5. Modifier le projet

| Je veux… | Où |
|---|---|
| Changer la personnalité d'un agent | La `CONSIGNE` en haut de `backend/agents/<agent>.py` |
| Donner un nouvel outil à un agent | Ajouter une fonction `@tool` dans `backend/agents/<agent>.py` et l'ajouter à la liste passée à `Agent(...)`. **La docstring est le mode d'emploi lu par l'IA** : elle doit être claire. |
| Changer l'ordre ou les règles du tour | `tour()` dans `backend/orchestrateur.py` |
| Ajouter un fournisseur d'IA | Une ligne dans `FOURNISSEURS` (`backend/llm.py`), s'il a une API compatible OpenAI |
| Changer l'affichage | `frontend/` |

Règle à respecter (c'est le critère du projet) : **chaque agent garde un seul rôle et ses propres outils**, et les agents ne communiquent que par messages via l'orchestrateur. Ne pas fusionner deux agents.

---

## 6. Dépannage

| Problème | Solution |
|---|---|
| `uvicorn: command not found` / `No module named ...` | L'environnement n'est pas activé : relancer la ligne `activate` de l'installation. |
| `Address already in use` | Le port 8000 est pris : `uvicorn main:app --reload --port 8001`, puis ouvrir http://localhost:8001. |
| La page affiche « Serveur injoignable » | Le serveur est arrêté : relancer `uvicorn` dans `backend/`. |
| « erreur : clé manquante : … » | La clé n'est pas remplie dans `backend/.env`, ou `uvicorn` n'a pas été relancé après la modification. |
| « erreur : fournisseur inconnu » | Faute de frappe dans `FOURNISSEUR=` : valeurs possibles `mock`, `gemini`, `groq`, `mistral`, `openrouter`, `cerebras`, `ollama`. |
| Le journal montre `erreur : … 429 …` et des « coups de secours » | Quota gratuit atteint. Attendre, augmenter `PAUSE_SECONDES`, répartir les agents sur plusieurs fournisseurs, ou ajouter `FOURNISSEURS_SECOURS`. |
| Le journal montre `erreur : … 404 …` ou « model not found » | Le modèle par défaut n'existe plus : mettre un modèle actuel avec `MODELE_<FOURNISSEUR>=` dans `.env`. |
| `ModuleNotFoundError: langchain_google_genai` au lancement | Une librairie a été ajoutée : relancer `pip install -r requirements.txt` (environnement activé). |
| Le journal montre `400 : … thought_signature …` pour Gemini | Code trop ancien : mettre le projet à jour (Gemini passe maintenant par `langchain-google-genai`) et relancer `pip install -r requirements.txt`. |
| `erreur : Connection error` avec Ollama | Ollama n'est pas lancé : démarrer l'application Ollama (ou `ollama serve`). |
| Pas de voix | Cocher « Voix du commentateur » et cliquer sur la page au moins une fois (les navigateurs bloquent le son sans clic). Seuls les commentaires marqués 🔊 sont lus. Sous Linux, Firefox a besoin de `speech-dispatcher`. |
