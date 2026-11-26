# Préparation de la soutenance : questions probables

Questions que le prof peut poser à l'oral, classées selon sa grille de notation
(`Projet_multiagents_LangChain.md`). Chaque réponse est courte, à dire avec vos mots, et indique
**où montrer le code** si on vous le demande.

Les questions marquées ⭐ sont les plus probables : elles reprennent directement des phrases du sujet
(« une simple succession de prompts ne suffit pas », « des actions entièrement simulées ne démontrent pas
une intégration effective »…).

**Conseils pour l'oral**
- Répartissez-vous les thèmes à l'avance (ex. l'un l'architecture et les agents, l'autre le code, les LLM
  et les limites), mais entraînez-vous tous les deux sur toutes les questions : le sujet exige que les deux
  membres sachent expliquer le projet.
- Ayez ouverts pendant les questions : `backend/agents/joueur.py`, `backend/agents/agent.py`,
  `backend/orchestrateur.py` (méthode `tour`) et le journal des agents dans la page.
- Pour répondre à une question sur les agents, montrez le **journal des agents** : on y voit chaque outil
  appelé (✓ / ✗) et chaque message entre agents (→).

---

## 1. L'application (4 points)

### 1. ⭐ À quel besoin répond votre application ?
Montrer en direct une **équipe d'IA qui collabore** pour jouer aux échecs, comme une retransmission de
tournoi : chaque camp a un stratège qui réfléchit et un joueur qui exécute, et un commentateur raconte la
partie au public. Le besoin est fictif (divertissement, pédagogie), mais l'application est complète : on
lance une partie, on la regarde, on l'arrête.

### 2. Comment le front-end et le backend communiquent-ils ?
Par trois routes HTTP de FastAPI (`backend/main.py`) :
- `POST /api/partie` lance une nouvelle partie ;
- `POST /api/arreter` arrête la partie en cours (bouton « Quitter la partie ») ;
- `GET /api/etat` renvoie l'état de la partie en JSON : position, plans, coups, commentaires, journal.

Le front (`frontend/app.js`, fonction `rafraichir`) interroge `GET /api/etat` chaque seconde et ne
redessine que ce qui a changé.

### 3. Pourquoi interroger le serveur chaque seconde, et pas utiliser des WebSockets ?
Par simplicité : une requête par seconde ne coûte rien, et une partie avance au rythme des LLM (plusieurs
secondes par coup), donc une seconde de retard ne se voit pas. Les WebSockets seraient plus élégants
(le serveur pousse les nouveautés) : c'est une amélioration possible, pas un besoin.

### 4. Pourquoi la partie tourne-t-elle dans un thread ?
Une partie dure plusieurs minutes. Si `POST /api/partie` attendait la fin de la partie, la requête
resterait bloquée. On lance donc `jouer_partie` dans un thread séparé (`main.py`, `nouvelle_partie`) et la
route répond tout de suite ; le front suit ensuite la partie avec `GET /api/etat`.

### 5. Qu'est-ce que la « photo de l'état » ?
Le thread de jeu modifie la partie pendant que le serveur répond au front. Pour que le front ne lise jamais
un plateau à moitié modifié, la partie construit une copie de son état (`publier()` dans
`orchestrateur.py`), et `GET /api/etat` renvoie cette copie. `publier()` est appelé après chaque action
(coup joué, commentaire, ligne de journal).

---

## 2. L'architecture multi-agent (5 points)

### 6. ⭐ Présentez vos agents. Pourquoi ce découpage ?
Trois types d'agents, cinq agents en jeu :
- **Stratège** (un par camp) : analyse la position et décide d'un plan en français ;
- **Joueur** (un par camp) : traduit ce plan en un coup légal et le joue ;
- **Commentateur** (un pour la partie) : raconte les moments forts à l'écran ou à voix haute.

Le découpage sépare **décider**, **exécuter** et **communiquer**, comme dans une vraie équipe. Chaque
rôle a ses propres outils et sa propre consigne.

### 7. ⭐ Pourquoi ne pas faire un seul agent qui fait tout ?
- Chaque agent a une consigne courte et un seul objectif, donc il se trompe moins.
- Chaque agent n'a que les outils de son rôle : le Stratège ne peut pas jouer, le Commentateur ne peut
  pas toucher au plateau. C'est plus sûr et plus facile à contrôler.
- On peut donner un LLM différent à chaque rôle (ex. Gemini pour les blancs, Groq pour les noirs) et
  répartir les quotas gratuits.
- On voit qui fait quoi dans le journal, donc on peut trouver et corriger une erreur.

### 8. Pourquoi deux Stratèges et deux Joueurs ?
Chaque camp a sa propre équipe, qui ne voit que les messages de son camp : le plan des blancs n'est
jamais donné aux noirs. Ça permet aussi de faire s'affronter deux LLM différents
(`FOURNISSEUR_STRATEGE_BLANC=gemini`, `FOURNISSEUR_STRATEGE_NOIR=groq`…).

### 9. ⭐ Comment vos agents communiquent-ils ?
Par **messages**, passés par l'orchestrateur (`orchestrateur.py`, méthode `tour`) :
1. l'orchestrateur envoie au Stratège « C'est au tour des blancs. Quel est ton plan ? » ;
2. la réponse du Stratège (le plan) devient le message envoyé au Joueur :
   « Plan de ton stratège : … Joue un coup qui suit ce plan. » ;
3. sur un moment fort, l'orchestrateur prévient le Commentateur.

Dans le journal, ces messages apparaissent avec une flèche : `stratege_blanc → joueur_blanc : …`.

### 10. ⭐ L'orchestrateur est-il un agent ? Pourquoi pas un LLM qui distribue le travail ?
Non : c'est une boucle Python, volontairement. L'ordre d'une partie d'échecs est fixe (Stratège, puis
Joueur, puis éventuellement Commentateur, puis l'autre camp) : un LLM ne ferait que le deviner, avec des
erreurs possibles et des requêtes en plus. L'orchestrateur ne réfléchit jamais à la place des agents : il
donne la parole, transmet les messages et tient le plateau. Toutes les décisions (plan, coup,
commentaire) sont prises par les agents.

### 11. Vos agents partagent l'objet `partie` : n'est-ce pas une mémoire partagée cachée ?
`partie` est **l'environnement**, l'équivalent du vrai échiquier que tout le monde regarde. Les agents n'y
accèdent que par leurs outils : le Stratège et le Commentateur le lisent, seul le Joueur le modifie avec
`jouer_coup`. Ce qu'un agent veut dire à un autre (le plan) passe par un message, jamais par une variable.

### 12. Comment garantissez-vous qu'un agent n'utilise pas les outils d'un autre ?
Chaque agent est créé avec **sa** liste d'outils (`create_agent(modèle, tools=[...])` dans
`agents/agent.py`). Le LLM ne reçoit que la description de ces outils : il ne connaît même pas les
autres. `test_partie.py` vérifie la liste exacte des outils de chaque agent.

### 13. ⭐ Comment empêchez-vous le Stratège de donner directement un coup ?
Par sa consigne (`agents/stratege.py`) : « Tu ne donnes JAMAIS de coup précis ». Et surtout, il n'a pas
d'outil pour jouer : même s'il écrit un coup dans son plan, seul le Joueur peut jouer, et seulement un coup
légal. Limite honnête : une consigne n'est pas une garantie, un LLM peut désobéir. Un filtre qui détecte
une notation de coup dans le plan serait une amélioration.

### 14. Vos agents ont-ils une mémoire d'un tour à l'autre ?
Non, volontairement : à chaque tour, l'agent repart d'un nouveau message. Le contexte vient de ses outils
(`voir_plateau()`, `historique()`), qui donnent toujours la situation réelle. Ça évite d'envoyer un
historique de messages de plus en plus long (plus de tokens, plus lent, quotas vidés plus vite). Donner
au Stratège la mémoire de son plan précédent serait une amélioration possible.

### 15. Comment le Commentateur sait-il quand parler ?
L'orchestrateur le prévient seulement sur les moments forts : prise, échec, roque, promotion, et fin de
partie (`tour` et `terminer` dans `orchestrateur.py`). C'est ensuite **lui** qui décide : il appelle
`dernier_coup()` pour savoir ce qui s'est passé, puis choisit `parler` (moment très fort, lu à voix haute)
ou `afficher` (seulement à l'écran). Le prévenir à chaque coup coûterait deux requêtes de plus par coup.

---

## 3. Les outils et les actions des agents (6 points)

### 16. ⭐ Quels outils a chaque agent, et que font-ils vraiment ?
| Agent | Outil | Action réelle |
|---|---|---|
| Stratège | `voir_plateau()` | lit la position du vrai plateau python-chess |
| Stratège | `historique()` | lit la liste des coups joués |
| Joueur | `coups_legaux()` | demande à python-chess les coups légaux |
| Joueur | `jouer_coup(coup)` | **joue le coup sur le plateau** (refusé s'il est illégal) |
| Commentateur | `dernier_coup()` | lit le dernier coup (prise, échec…) et le plan du camp |
| Commentateur | `afficher(texte)` | affiche le commentaire dans la page |
| Commentateur | `parler(texte)` | affiche **et fait parler le navigateur** |

### 17. ⭐ Vos actions sont-elles simulées ?
Non. `jouer_coup` modifie le vrai plateau de la librairie **python-chess**, qui applique toutes les règles
(coups légaux, échec, mat, roque, promotion). Le coup apparaît dans la page, et un coup illégal est
refusé. `parler` déclenche vraiment la synthèse vocale du navigateur. Le mode `mock` (faux LLM) ne sert
qu'à développer et tester sans quota ; la démo se fait avec de vrais LLM (Gemini, Groq, OpenRouter).

### 18. Comment le LLM sait-il qu'un outil existe et comment l'utiliser ?
Chaque outil est une fonction Python décorée `@tool`. LangChain transforme son **nom**, sa **docstring** et
ses **paramètres typés** en une description JSON envoyée au LLM (c'est le « tool calling »). Le LLM répond
alors « appelle `jouer_coup` avec `coup = "Nf3"` », LangChain exécute la fonction et renvoie le résultat
au LLM. C'est pour ça que les docstrings sont soignées : c'est le mode d'emploi lu par le LLM.

### 19. ⭐ Que se passe-t-il si le Joueur propose un coup illégal ?
**Il se corrige lui-même**, dans sa propre boucle d'agent :
1. `jouer_coup` (`agents/joueur.py`) attrape l'erreur de python-chess et renvoie un texte
   « Erreur : coup illégal ou mal écrit : Ke2. Choisis un autre coup. » au lieu de planter ;
2. ce texte revient au LLM du Joueur (c'est un `ToolMessage`), qui le lit et rappelle `jouer_coup`
   avec un autre coup. Le journal montre `jouer_coup(Ke2) ✗` puis `jouer_coup(c4) ✓` ;
3. dès qu'un coup est accepté, le middleware `FinSiReussi` termine l'agent (question 21).

Filets de sécurité, qui ne servent qu'en cas de problème : `recursion_limit` arrête un Joueur qui se
trompe en boucle ; s'il abandonne sans jouer, l'orchestrateur le relance (3 fois) ; en dernier recours,
ou si le LLM ne répond plus, l'orchestrateur joue un coup légal au hasard (« coup de secours », visible
dans le journal). Le test 9 de `test_partie.py` vérifie l'auto-correction.

### 20. Pourquoi l'outil renvoie un texte « Erreur » au lieu de lever une exception ?
Une exception dans un outil fait planter tout l'agent LangChain : il ne rattrape que les arguments mal
formés. En renvoyant un texte, l'erreur devient une information que le LLM (ou l'orchestrateur) peut lire
et corriger.

### 21. ⭐ Comment un agent sait-il qu'il a fini ? (`return_direct` et `FinSiReussi`)
Normalement, l'agent s'arrête quand le LLM répond sans appeler d'outil : ça coûte une requête de plus
juste pour dire « j'ai joué ». Pour l'économiser :
- `afficher` et `parler` (Commentateur) sont en **`return_direct=True`** : l'agent s'arrête dès qu'il les
  appelle. Ces outils ne peuvent pas échouer, donc c'est sans risque.
- `jouer_coup` peut échouer (coup illégal). Avec `return_direct`, l'agent s'arrêterait **même sur un
  refus** et ne pourrait pas se corriger. On utilise donc notre middleware **`FinSiReussi`**
  (`agents/agent.py`) : avant chaque appel au LLM, il regarde le dernier résultat d'outil ; si c'est un
  `jouer_coup` réussi, il termine l'agent (`jump_to: "end"`), sinon il laisse le LLM lire l'erreur.

Résultat : pas de requête inutile quand ça marche, et l'agent garde la main quand ça rate.

### 22. Comment vérifiez-vous qu'un coup est légal ?
On ne le vérifie pas nous-mêmes : python-chess le fait. `jouer` (`orchestrateur.py`) essaie de lire le coup
en notation algébrique (`Nf3`) puis en notation UCI (`g1f3`) ; python-chess refuse tout coup qui n'est pas
dans les coups légaux de la position. On vérifie aussi que c'est bien le tour du camp qui joue.

### 23. Comment fonctionne la voix du Commentateur ?
`parler(texte)` enregistre le commentaire avec `voix=True` dans l'état de la partie. Le front voit ce
nouveau commentaire et le lit avec `speechSynthesis`, la synthèse vocale intégrée au navigateur :
gratuite, sans clé, sans serveur de voix. Le portrait du commentateur s'anime pendant qu'il parle.

---

## 4. LangChain et le code

### 24. ⭐ Que fait `create_agent` ? Pourquoi LangChain plutôt qu'appeler l'API directement ?
`create_agent(modèle, tools=[...], system_prompt=...)` (`agents/agent.py`) construit un agent LangChain :
une boucle (un graphe LangGraph) qui appelle le LLM, exécute les outils qu'il demande, lui renvoie les
résultats, et recommence jusqu'à une réponse finale. Sans LangChain, il faudrait coder cette boucle,
le format des outils et chaque fournisseur à la main. LangChain était aussi demandé par le sujet.

### 25. À quoi sert `recursion_limit=20` ?
C'est le nombre maximum d'étapes de la boucle de l'agent (`Agent.executer`), soit environ 6 allers-retours
LLM ↔ outil : assez pour que le Joueur se corrige 3 ou 4 fois. Si un LLM tourne en rond (appelle `voir_plateau` sans fin), l'agent s'arrête avec une
erreur, rattrapée par l'orchestrateur, au lieu de vider le quota.

### 26. ⭐ Expliquez le middleware `Secours`.
Un middleware LangChain s'intercale autour de chaque appel au LLM (`agents/agent.py`, classe `Secours`,
méthode `wrap_model_call`). Il essaie le fournisseur principal ; si celui-ci plante (quota dépassé, réseau,
modèle retiré), il refait **la même requête** avec le fournisseur suivant de `FOURNISSEURS_SECOURS`, et
l'écrit dans le journal (« ✗ gemini en panne (…) → secours : groq »). Si tous plantent, l'erreur remonte et
l'orchestrateur joue un coup de secours.

### 27. Comment changez-vous de LLM sans toucher au code ?
Tout passe par `backend/llm.py` et `backend/.env` : `FOURNISSEUR=` pour tous les agents,
`FOURNISSEUR_<AGENT>=` pour un agent précis, `MODELE_<FOURNISSEUR>=` pour le modèle. Groq, OpenRouter,
Mistral… ont une API compatible OpenAI : un seul modèle LangChain (`ChatOpenAI`) suffit, seuls l'adresse
et la clé changent. Ajouter un fournisseur = une ligne dans le dictionnaire `FOURNISSEURS`.

### 28. Pourquoi Gemini a-t-il un traitement à part ?
Les modèles Gemini récents exigent une « signature de pensée » à chaque appel d'outil, qu'il faut leur
renvoyer à la requête suivante. En passant par l'adresse compatible OpenAI, LangChain la perdait et Gemini
répondait « erreur 400 ». Gemini passe donc par la librairie officielle de Google
(`langchain-google-genai`), qui la conserve. Sa réponse arrive en « blocs » (texte + signature) :
on en extrait le texte avec `.text`.

### 29. ⭐ Comment testez-vous sans dépenser de quota ?
Avec le mode `mock` : `FauxLLM` (`llm.py`) est un vrai modèle LangChain fait maison, qui suit le scénario
de chaque agent et **appelle vraiment ses outils** (il regarde les coups légaux puis en joue un). Toute la
chaîne est testée (agents, outils, orchestrateur, plateau) sans clé. `python test_partie.py` joue une
partie complète et vérifie les outils de chaque agent, le refus des coups illégaux, une configuration
invalide, les secours et l'arrêt de partie.

### 30. Où sont les clés API et comment sont-elles protégées ?
Dans `backend/.env`, jamais dans le code. Ce fichier est dans `.gitignore`, donc il n'est jamais envoyé sur
git ; le dépôt contient seulement un modèle sans clé (`.env.example`). Le code lit les clés avec
`os.getenv` et ne les affiche jamais (même `liste_modeles.py` ne montre que les noms des modèles).
Chaque membre de l'équipe a ses propres clés.

---

## 5. Limites, quotas et améliorations (bilan)

### 31. Combien de requêtes coûte une partie ?
Environ 4,5 à 5,5 requêtes par demi-coup : 2 pour le Stratège (voir le plateau, puis donner le plan),
2 pour le Joueur (coups légaux, puis jouer), et en moyenne 0,35 pour le Commentateur, qui ne parle que sur
les moments forts (mesuré à 4,3 sur 20 parties en mode mock ; un peu plus avec de vrais LLM, qui consultent
parfois aussi `historique()` ou se trompent de coup). Une partie
complète (100 coups par camp) coûte donc 800 à 1 100 requêtes. Pour la démo, on limite la partie avec
`MAX_COUPS` dans `.env`.

### 32. Que se passe-t-il si le quota est dépassé en pleine démo ?
La partie ne plante pas : le middleware `Secours` passe la requête à un autre fournisseur, et si tous sont
en panne, l'orchestrateur joue un coup de secours. Tout est visible dans le journal. On répartit aussi les
agents sur trois fournisseurs (Gemini, Groq, OpenRouter) pour ne pas vider un seul quota.

### 33. Pourquoi vos IA jouent-elles plutôt mal aux échecs ?
Un LLM ne calcule pas les variantes comme un moteur d'échecs : il raisonne en langage naturel sur une
position écrite en texte. Le Stratège donne des intentions (« contrôler le centre »), pas un calcul
précis. Ce n'était pas l'objectif : le but est de montrer la collaboration entre agents. Amélioration :
donner au Stratège un outil `analyser_position()` qui interroge le moteur Stockfish.

### 34. ⭐ Quelle est la principale limite de votre projet ?
(Le sujet demande d'en présenter une.) Au choix :
- **la dépendance aux LLM gratuits** : quotas limités, modèles qui changent ou disparaissent, lenteur
  (10 à 25 secondes par demi-coup) ;
- **le niveau de jeu**, faible car les LLM ne calculent pas ;
- **une consigne n'est pas une garantie** : rien n'empêche techniquement le Stratège d'écrire un coup.

### 35. ⭐ Quelle amélioration feriez-vous en premier ?
(Le sujet demande aussi une piste.) Au choix :
- un outil `analyser_position()` (Stockfish) pour le Stratège, qui l'aide à jouer mieux sans jouer à sa place ;
- un mode **humain contre IA** : l'humain joue un camp, l'équipe d'agents l'autre ;
- passer aux **WebSockets** pour un affichage instantané ;
- donner aux agents une **mémoire** du plan précédent.

### 36. Si vous deviez ajouter un quatrième type d'agent, lequel ?
Par exemple un **Arbitre** qui vérifie que le Joueur suit bien le plan de son Stratège (et le signale sinon),
ou un **Analyste** qui écrit un résumé de la partie à la fin. Dans les deux cas : un seul rôle, ses
propres outils, et des messages passés par l'orchestrateur.

---

## 6. Comprendre l'agentique et valider la stack

Le prof veut vérifier que vous **comprenez ce qu'est un agent** et que votre stack est **vraiment
agentique** (et pas une suite de prompts). Questions plus « de fond », à préparer à deux.

**L'essentiel en 30 secondes** (à savoir par cœur) :
> Un agent, c'est un LLM dans une **boucle** : il lit une tâche, **décide lui-même** quel outil appeler,
> lit le résultat, et recommence jusqu'à avoir fini. Chez nous, chaque agent est un `create_agent`
> LangChain avec ses propres outils. Les agents ne se parlent pas directement : l'**orchestrateur**
> (une boucle Python) leur passe les messages dans un ordre fixe. Leurs outils agissent sur le **vrai
> plateau** python-chess et sur la page. Tout est visible dans le journal des agents.

### 37. ⭐ Quelle différence entre un agent et un simple appel à un LLM ?
Un appel à un LLM : on envoie un texte, on reçoit un texte, fin. Un **agent** a en plus :
- des **outils** qu'il peut appeler (lire le plateau, jouer un coup…) ;
- une **boucle** : il appelle un outil, lit le résultat, décide de la suite, autant de fois que nécessaire ;
- de l'**autonomie** : c'est lui qui choisit quel outil appeler, avec quels arguments, et quand s'arrêter.

Exemple chez nous : on ne dit pas au Joueur « appelle `coups_legaux()` puis joue `Nf3` ». On lui donne le
plan, et c'est lui qui consulte les coups légaux et choisit le coup.

### 38. ⭐ Montrez concrètement ce qui se passe dans la boucle d'un agent.
Pour le Stratège, la liste des messages LangChain ressemble à ça :
1. `SystemMessage` : sa consigne (« Tu es le stratège des blancs… ») ;
2. `HumanMessage` : « C'est au tour des blancs. Quel est ton plan ? » (envoyé par l'orchestrateur) ;
3. `AIMessage` avec un **`tool_call`** : le LLM demande `voir_plateau()` ;
4. `ToolMessage` : LangChain exécute la fonction Python et renvoie le plateau en texte ;
5. `AIMessage` final : le plan en français. Pas d'appel d'outil, donc la boucle s'arrête.

C'est exactement cette liste que `Agent.journaliser` (`agents/agent.py`) relit pour écrire le journal :
chaque `ToolMessage` donne une ligne `voir_plateau() ✓`.

### 39. ⭐ Qu'est-ce qui est décidé par un LLM, et qu'est-ce qui est codé en dur ?
| Décidé par un LLM (agent) | Codé en dur (Python) |
|---|---|
| le plan (Stratège) | l'ordre des tours : Stratège → Joueur → Commentateur |
| quels outils consulter (ex. `historique()` ou pas) | les règles des échecs (python-chess) |
| le coup joué, et la correction d'un coup refusé (Joueur) | les filets de sécurité (relance, coup de secours) |
| commenter avec `parler` ou `afficher`, et le texte | quand prévenir le Commentateur (moments forts) |

Règle : **tout ce qui demande du jugement est fait par un agent, tout ce qui doit être fiable est codé**.
Le code encadre les agents, il ne décide jamais à leur place (le coup de secours est un filet de
sécurité, marqué dans le journal).

### 40. ⭐ Quel modèle d'orchestration multi-agent utilisez-vous ? Pourquoi celui-là ?
Un **orchestrateur central déterministe** (modèle « chef d'orchestre » ou « hub ») : tous les messages
passent par lui, les agents ne se parlent jamais directement. Les autres modèles possibles :
- **superviseur LLM** : un agent qui choisit quel agent appeler (ex. LangGraph *supervisor*) ;
- **passage de relais** (*handoff*) : un agent passe lui-même la main à un autre ;
- **réseau / essaim** (*swarm*) : chaque agent peut parler à tous les autres.

Pour les échecs, l'ordre est fixé par les règles (tour par tour) : un superviseur LLM ne ferait que
deviner cet ordre, avec des requêtes en plus et un risque d'erreur. L'orchestration est **explicite**,
comme le demande le sujet, et visible dans `tour()` (`orchestrateur.py`). Les agents gardent
l'autonomie sur le contenu (plan, coup, commentaire), pas sur l'ordre.

### 41. « Une simple succession de prompts ne suffit pas » : en quoi votre projet est-il plus que ça ?
- Les agents **agissent** avec des outils sur un état réel (le plateau change), ils ne font pas que
  produire du texte.
- Ils **décident** de leurs appels d'outils : le prompt ne dit pas quel coup jouer.
- Ils **réagissent** au résultat de leurs actions : un coup refusé revient au Joueur, **dans sa propre
  boucle**, et c'est lui qui en choisit un autre (pas l'orchestrateur).
- Leurs consignes donnent un **but**, pas une recette : on ne leur dit pas quels outils appeler, ni dans
  quel ordre (`agents/*.py`, constante `CONSIGNE`).
- Chaque agent a un **rôle et des droits différents** (outils séparés) : ce n'est pas le même LLM avec
  trois prompts.

### 42. Quel est le « contrat » entre le Stratège et le Joueur ? Pourquoi du texte libre ?
Le contrat, c'est le **plan en français** : le Stratège le produit, l'orchestrateur le met dans le message
du Joueur. Du texte libre, parce que c'est une **intention** (« attaquer à l'aile roi »), pas une donnée
technique, et que le Joueur est lui-même un LLM qui comprend le langage. Limite : rien ne vérifie que le
Joueur suit vraiment le plan. Amélioration : une **sortie structurée** (`response_format` avec un schéma
Pydantic : objectif, pièces visées…) ou un agent Arbitre (question 36).

### 43. Que se passe-t-il si le LLM appelle un outil qui n'existe pas, ou avec de mauvais arguments ?
LangChain (le `ToolNode` de LangGraph, sous `create_agent`) vérifie l'appel avec le schéma de l'outil.
Mauvais nom ou mauvais arguments : il **renvoie un message d'erreur au LLM** au lieu de planter, et le LLM
peut se corriger au tour de boucle suivant. Un agent ne peut de toute façon appeler que les outils de sa
liste : le Stratège qui tenterait `jouer_coup` recevrait une erreur.

### 44. ⭐ Comment avez-vous validé que votre stack agentique fonctionne ?
En quatre niveaux, du moins cher au plus réel :
1. **`python test_partie.py`** (sans clé) : une partie complète avec `FauxLLM`, qui **appelle vraiment les
   outils** à travers LangChain. Vérifie la liste exacte des outils de chaque agent, le refus des coups
   illégaux et des coups joués hors tour, l'**auto-correction du Joueur** (un coup refusé puis un coup
   accepté, dans la même boucle d'agent), les secours et l'arrêt de partie.
2. **`python liste_modeles.py --tester`** : teste chaque fournisseur **comme un agent** (un outil, puis une
   2ᵉ requête avec son résultat). C'est comme ça qu'on a trouvé le bug Gemini, qui n'apparaissait qu'à la
   2ᵉ requête (question 28).
3. **Parties réelles** avec les 3 fournisseurs gratuits (Gemini, Groq, OpenRouter) : ça marche, et on a
   mesuré le coût (question 31).
4. **Le journal des agents** : chaque appel d'outil, ses arguments et son résultat (✓ / ✗) sont visibles,
   ce qui permet de voir si un agent se comporte bien.

### 45. Comment observez-vous et déboguez-vous un agent ?
Avec le **journal des agents** dans la page : messages entre agents (→), outils appelés avec leurs
arguments, succès ou échec, pannes de fournisseur et secours. On voit donc qui a fait quoi, dans quel
ordre. Amélioration possible : **LangSmith**, l'outil de traçage de LangChain, qui montre chaque requête
au LLM en détail (tokens, temps, contenu).

### 46. Comment votre système résiste-t-il aux erreurs des agents ?
Plusieurs couches, de la plus fine à la plus large :
1. l'**outil** renvoie « Erreur : … » au lieu de planter (question 20) ;
2. l'**agent se corrige lui-même** : il lit l'erreur et réessaie (question 19) ;
3. `recursion_limit=20` arrête un agent qui tourne en rond (question 25) ;
4. chaque requête a un délai max de 60 s et 2 nouvelles tentatives (`creer_modele`, `llm.py`) ;
5. le middleware **`Secours`** change de fournisseur si un LLM est en panne (question 26) ;
6. l'**orchestrateur** relance un Joueur qui abandonne, puis joue un coup de secours (question 19).

La partie ne s'arrête jamais à cause d'un agent, et chaque incident est visible dans le journal.

### 47. Pourquoi `create_agent` et pas LangGraph directement, CrewAI ou AutoGen ?
LangChain était demandé par le sujet. `create_agent` est la façon actuelle de faire un agent en
LangChain : il construit un **graphe LangGraph** (nœud « LLM » ↔ nœud « outils ») sans qu'on ait à
l'écrire. CrewAI ou AutoGen apportent leur propre orchestration, qu'on n'aurait pas contrôlée aussi
finement. Amélioration : écrire l'orchestrateur lui-même en **LangGraph** (`StateGraph`, un nœud par
agent), pour avoir la même boucle avec un graphe visible et sauvegardable.

### 48. Un agent pourrait-il faire quelque chose de dangereux ou de non prévu ?
Non, grâce au **principe du moindre privilège** : chaque agent n'a que les outils de son rôle, et chaque
outil fait une seule chose limitée. Le Commentateur ne peut que lire le dernier coup et afficher du texte ;
le Joueur ne peut jouer que pour **son** camp (`jouer` refuse un coup hors tour) et seulement un coup
légal. Le pire qu'un agent puisse faire : un mauvais coup, ou un commentaire raté.

### 49. ⭐ Est-ce vraiment de l'agentique, ou une boucle Python qui appelle LangChain ?
Les deux niveaux sont à distinguer :
- **l'équipe** suit un déroulé fixe (Stratège → Joueur → Commentateur), écrit dans `tour()` : c'est un
  *workflow*, voulu, car l'ordre est imposé par les règles des échecs et le sujet demande une
  orchestration explicite ;
- **chaque agent** est un vrai agent : il a un but (pas une recette), choisit ses outils et leurs
  arguments, lit leurs résultats et **se corrige** (un coup refusé est rejoué par le Joueur lui-même).

Preuves à montrer : le journal (`jouer_coup(Ke2) ✗` puis `jouer_coup(c4) ✓` sans intervention de
l'orchestrateur), les consignes sans étapes numérotées, et le fait que deux LLM différents n'appellent pas
les mêmes outils (le Stratège consulte parfois `historique()`, parfois non). Le code ne choisit jamais
un coup ni un commentaire.

### 50. Pourquoi avoir retiré les étapes numérotées des consignes ?
Une consigne « 1. appelle `coups_legaux()`, 2. appelle `jouer_coup` » transforme l'agent en script : le
LLM ne décide plus rien. Maintenant la consigne donne le **but** (« que ton camp ait joué un coup légal qui
suit le plan ») et les outils se présentent eux-mêmes par leur docstring. L'agent peut par exemple jouer
directement un coup évident sans demander la liste, ou la demander s'il hésite. Contrepartie : un LLM
faible se trompe un peu plus souvent, d'où l'auto-correction et les filets de sécurité.
