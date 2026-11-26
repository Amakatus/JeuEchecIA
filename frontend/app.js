// Affiche la partie : interroge le serveur chaque seconde et met à jour ce qui a changé.
// Le texte vient des LLM : on l'écrit avec textContent (jamais innerHTML) pour qu'il ne puisse pas injecter de HTML.

const DEPART = { q: 1, r: 2, b: 2, n: 2, p: 8 };                // pièces de chaque camp au début de la partie
const VALEURS = { q: 9, r: 5, b: 3, n: 3, p: 1 };
const NOMS_AGENTS = { stratege: "Stratège", joueur: "Joueur", commentateur: "Commentateur", orchestrateur: "Orchestrateur" };
const COLONNES = "abcdefgh";
const POSITION_DEPART = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR";
const $ = (id) => document.getElementById(id);

// Ce qui est déjà affiché, pour ne redessiner que ce qui change
let partieId = null;
let fenAffichee = null;
let coupsAffiches = null;
let nbCommentaires = -1;
let signatureJournal = "";
let dejaLus = 0;   // commentaires déjà traités (voix ou animation du portrait)
const IMAGES_PIXEL = {};   // les 12 pièces en pixel art, une fois prêtes (voir pixeliser)

// ── Petits outils ─────────────────────────────────────────────────────────────

function element(balise, classe, texte) {
  const el = document.createElement(balise);
  if (classe) el.className = classe;
  if (texte !== undefined) el.textContent = texte;
  return el;
}

// Fichier d'une pièce : lettre FEN ("N" cavalier blanc, "q" dame noire…) -> pieces/wN.svg, pieces/bQ.svg
function cheminPiece(lettre) {
  return `pieces/${lettre === lettre.toUpperCase() ? "w" : "b"}${lettre.toUpperCase()}.svg`;
}

// Image d'une pièce : la version pixel art si elle est prête, sinon le SVG normal
function imagePiece(lettre, classe) {
  const img = element("img", classe);
  img.src = IMAGES_PIXEL[lettre] || cheminPiece(lettre);
  img.alt = "";
  img.draggable = false;
  return img;
}

// ── Pièces en pixel art ───────────────────────────────────────────────────────
// Chaque pièce SVG est dessinée en tout petit (32 × 32) sur un canvas, réduite à 2 couleurs sans bords flous,
// puis affichée en grand avec « image-rendering: pixelated » (CSS) : on obtient de gros pixels nets.
const TAILLE_PIXEL = 32;
const COULEURS = {                       // [parties foncées, parties claires] en RVB
  blanc: [[34, 34, 59], [255, 250, 238]],
  noir: [[34, 34, 59], [214, 207, 238]],
};

async function pixeliser(lettre) {
  // Le SVG n'a pas de taille : on lui en donne une, sinon certains navigateurs refusent de le dessiner
  const svg = (await (await fetch(cheminPiece(lettre))).text()).replace("<svg ", '<svg width="45" height="45" ');
  const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
  const img = new Image();
  img.src = url;
  await img.decode();
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = TAILLE_PIXEL;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(img, 0, 0, TAILLE_PIXEL, TAILLE_PIXEL);
  URL.revokeObjectURL(url);

  const image = ctx.getImageData(0, 0, TAILLE_PIXEL, TAILLE_PIXEL);
  const [fonce, clair] = COULEURS[lettre === lettre.toUpperCase() ? "blanc" : "noir"];
  for (let i = 0; i < image.data.length; i += 4) {      // 4 nombres par pixel : rouge, vert, bleu, opacité
    const couleur = image.data[i] > 140 ? clair : fonce;
    image.data.set([...couleur, image.data[i + 3] > 110 ? 255 : 0], i);   // opaque ou transparent, rien entre les deux
  }
  ctx.putImageData(image, 0, 0);
  return canvas.toDataURL();
}

async function preparerPieces() {
  try {
    await Promise.all([..."KQRBNPkqrbnp"].map(async (lettre) => { IMAGES_PIXEL[lettre] = await pixeliser(lettre); }));
  } catch {
    return;   // en cas de souci, on garde simplement les pièces SVG normales
  }
  document.querySelectorAll("[data-piece]").forEach((img) => (img.src = IMAGES_PIXEL[img.dataset.piece]));
  dessinerPlateau(fenAffichee || POSITION_DEPART, null, null, false);   // redessine avec les pièces pixel
  fenAffichee = null;                                                    // et la prochaine mise à jour remet tout
  rafraichir();
}

// Relance une animation CSS (retirer la classe, laisser le navigateur le voir, la remettre)
function rejouer(el, classe) {
  el.classList.remove(classe);
  void el.offsetWidth;
  el.classList.add(classe);
}

// "1. Nf3 d5 2. c4" -> ["Nf3", "d5", "c4"]
function listeCoups(texte) {
  return texte.replace(/\d+\.(\.\.)?/g, " ").trim().split(/\s+/).filter(Boolean);
}

// ── L'échiquier ───────────────────────────────────────────────────────────────

function dessinerPlateau(fen, dernierCoup, roiEnEchec, animer) {
  // "rnbqkbnr/pppppppp/8/..." -> 64 caractères, un par case de a8 à h1 ("." = case vide)
  const cases = fen.split(" ")[0].replace(/\d/g, (n) => ".".repeat(n)).replaceAll("/", "");
  const depart = dernierCoup ? dernierCoup.slice(0, 2) : null;
  const arrivee = dernierCoup ? dernierCoup.slice(2, 4) : null;

  $("plateau").replaceChildren(...[...cases].map((c, i) => {
    const ligne = Math.floor(i / 8), colonne = i % 8;
    const nom = COLONNES[colonne] + (8 - ligne);
    const div = element("div", "case " + ((ligne + colonne) % 2 ? "sombre" : "claire"));
    div.title = nom;
    if (nom === depart || nom === arrivee) div.classList.add("marquee");
    if (c === roiEnEchec) div.classList.add("echec");

    if (c !== ".") {
      const piece = imagePiece(c, "piece");
      if (animer && nom === arrivee) {
        // La pièce glisse depuis sa case de départ : décalage en nombre de cases (100 % = une case)
        piece.classList.add("arrive");
        piece.style.setProperty("--dx", (COLONNES.indexOf(depart[0]) - colonne) * 100 + "%");
        piece.style.setProperty("--dy", (Number(arrivee[1]) - Number(depart[1])) * 100 + "%");
      }
      div.append(piece);
    }
    return div;
  }));
}

// Pièces prises par chaque camp et points correspondants, calculés depuis la position (FEN)
function compterPrises(fen) {
  const placement = fen.split(" ")[0];
  const nombre = (lettre) => placement.split(lettre).length - 1;
  const resultat = {};
  for (const camp of ["blanc", "noir"]) {
    const prises = [];
    let points = 0;
    for (const p of Object.keys(DEPART)) {
      const lettre = camp === "blanc" ? p : p.toUpperCase();   // les blancs prennent des pièces noires (minuscules)
      const manquantes = Math.max(0, DEPART[p] - nombre(lettre));
      for (let k = 0; k < manquantes; k++) prises.push(lettre);
      points += manquantes * VALEURS[p];
    }
    resultat[camp] = { prises, points };
  }
  return resultat;
}

// ── Les deux camps ────────────────────────────────────────────────────────────

function afficherCamp(camp, etat, prises) {
  // Quel LLM joue chaque rôle du camp (redessiné seulement s'il change, pour éviter tout clignotement)
  const ia = $(`ia-${camp}`);
  const fournisseurs = ["stratege", "joueur"].map((role) => etat.fournisseurs[`${role}_${camp}`] || "?");
  if (ia.dataset.affiche !== fournisseurs.join()) {
    ia.dataset.affiche = fournisseurs.join();
    ia.replaceChildren(...["stratege", "joueur"].map((role, i) => {
      const puce = element("span", "puce", `${NOMS_AGENTS[role]} `);
      puce.append(element("b", "", fournisseurs[i]));
      return puce;
    }));
  }

  const plan = $(`plan-${camp}`);
  const texte = etat.plans[camp] || "En attente du premier plan…";
  if (plan.textContent !== texte) {
    plan.textContent = texte;
    plan.title = texte;              // le plan complet au survol, s'il est coupé
    rejouer(plan, "apparait");       // le nouveau plan glisse en place
  }

  // Pièces prises et avance, redessinées seulement quand elles changent
  const adverse = camp === "blanc" ? "noir" : "blanc";
  const avance = prises[camp].points - prises[adverse].points;
  const zone = $(`prises-${camp}`);
  const signature = prises[camp].prises.join("") + avance + (IMAGES_PIXEL.K ? "pixel" : "");
  if (zone.dataset.affiche !== signature) {
    zone.dataset.affiche = signature;
    zone.replaceChildren(...prises[camp].prises.map((lettre) => imagePiece(lettre)));
    if (avance > 0) zone.append(element("span", "avance", `+${avance}`));
  }

  $(`camp-${camp}`).classList.toggle("actif", etat.statut === "en cours" && etat.trait === camp);
}

// ── Liste des coups ───────────────────────────────────────────────────────────

function afficherCoups(texte) {
  if (texte === coupsAffiches) return;
  coupsAffiches = texte;
  const sans = listeCoups(texte);
  const liste = $("coups");
  if (!sans.length) {
    liste.replaceChildren(element("li", "vide", "Aucun coup joué."));
    return;
  }
  const lignes = [];
  for (let i = 0; i < sans.length; i += 2) {      // une ligne = un coup blanc + un coup noir
    const li = element("li");
    li.append(element("span", "num", `${i / 2 + 1}.`));
    for (const j of [i, i + 1]) {
      if (sans[j] === undefined) break;
      const coup = element("span", "coup", sans[j]);
      if (j === sans.length - 1) coup.classList.add("dernier");
      li.append(coup);
    }
    lignes.push(li);
  }
  liste.replaceChildren(...lignes);
  liste.scrollTop = liste.scrollHeight;   // toujours montrer le dernier coup
}

// ── Le Commentateur ───────────────────────────────────────────────────────────

function afficherCommentaires(commentaires) {
  if (commentaires.length === nbCommentaires) return;
  nbCommentaires = commentaires.length;
  const bulle = $("bulle");
  const dernier = commentaires.at(-1);
  if (!dernier) {
    bulle.replaceChildren(element("p", "bulle-vide", "J'attends le premier moment fort de la partie…"));
    $("anciens").replaceChildren();
    return;
  }

  // Le dernier commentaire en grand : la bulle glisse, puis chaque mot arrive l'un après l'autre
  const p = element("p", "bulle-texte");
  dernier.texte.split(/\s+/).filter(Boolean).forEach((mot, i) => {
    const span = element("span", "mot", mot);
    span.style.setProperty("--i", i);
    p.append(span, " ");
  });
  bulle.replaceChildren(p);
  if (dernier.voix) bulle.append(element("p", "bulle-voix", "🔊 à voix haute"));
  rejouer(bulle, "entree");

  // Les précédents en dessous, du plus récent au plus ancien
  $("anciens").replaceChildren(...commentaires.slice(0, -1).slice(-8).reverse().map((c) => element("li", "", c.texte)));
}

// Le portrait s'anime pendant que le commentateur parle (ou quelques secondes s'il écrit seulement)
function animerAvatar(duree) {
  const avatar = $("avatar");
  avatar.classList.add("parle");
  clearTimeout(animerAvatar.minuteur);
  animerAvatar.minuteur = setTimeout(() => avatar.classList.remove("parle"), duree);
}

// Voix du commentateur : française du Canada (fr-CA), sinon n'importe quelle voix française.
// La liste des voix dépend du navigateur et du système.
// Chrome charge la liste des voix en arrière-plan : on la demande dès le chargement de la page
if ("speechSynthesis" in window) speechSynthesis.getVoices();

function voixCanadienne() {
  const voix = speechSynthesis.getVoices();
  return (
    voix.find((v) => v.lang.replace("_", "-").toLowerCase() === "fr-ca") ||
    voix.find((v) => /canad|qu[ée]bec/i.test(v.name)) ||
    null
  );
}

function dire(texte) {
  if (!("speechSynthesis" in window) || !$("voix").checked) {
    animerAvatar(2500);
    return;
  }
  const phrase = new SpeechSynthesisUtterance(texte);
  const voix = voixCanadienne();
  if (voix) phrase.voice = voix;
  phrase.lang = voix ? voix.lang : "fr-FR";
  phrase.onstart = () => animerAvatar(60000);
  phrase.onend = phrase.onerror = () => animerAvatar(300);
  speechSynthesis.speak(phrase);
}

// ── Journal des agents ────────────────────────────────────────────────────────

function afficherJournal(journal) {
  const signature = journal.length + "|" + (journal.length ? journal.at(-1).texte : "");
  if (signature === signatureJournal) return;
  signatureJournal = signature;

  $("journal").replaceChildren(...journal.slice().reverse().map(({ agent, texte }) => {
    const [type, camp] = agent.split("_");          // "joueur_blanc" -> "joueur", "blanc"
    const li = element("li");
    if (texte.startsWith("→")) li.classList.add("message");
    if (texte.includes("✗") || texte.startsWith("erreur")) li.classList.add("erreur");
    li.append(element("span", `agent agent-${type}`, (NOMS_AGENTS[type] || type) + (camp ? ` ${camp}` : "")),
              element("span", "texte", texte));
    return li;
  }));
  // Point doré sur le bouton : il s'est passé quelque chose pendant que le journal était fermé
  if (!$("tiroir-journal").classList.contains("ouvert")) $("journal-nouveau").hidden = false;
}

function ouvrirJournal(ouvert) {
  const tiroir = $("tiroir-journal");
  tiroir.classList.toggle("ouvert", ouvert);
  tiroir.inert = !ouvert;
  $("bouton-journal").setAttribute("aria-expanded", ouvert);
  if (ouvert) {
    $("journal-nouveau").hidden = true;
    $("fermer-journal").focus();
  }
}

// ── État de la partie et annonce sur le plateau ───────────────────────────────

function afficherStatut(etat, nbDemiCoups) {
  const erreur = etat.statut.startsWith("erreur");
  document.body.classList.toggle("en-cours", etat.statut === "en cours");
  document.querySelector(".etat-partie").classList.toggle("erreur", erreur);

  let trait, detail, titre = "", texte = "";
  if (etat.statut === "en cours") {
    trait = `Trait aux ${etat.trait}s`;
    detail = `Coup ${Math.floor(nbDemiCoups / 2) + 1} · les agents réfléchissent`;
  } else if (etat.statut === "terminée") {
    trait = "Partie terminée";
    detail = etat.resultat;
    titre = etat.resultat.includes("échec et mat") ? "Échec et mat !" :
            etat.resultat === "partie arrêtée" ? "Partie arrêtée" : "Partie terminée";
    texte = etat.resultat;
  } else if (erreur) {
    trait = "Erreur";
    detail = etat.statut.replace(/^erreur : /, "");
    titre = "Problème de configuration";
    texte = detail;
  } else {
    trait = "Prêt à jouer";
    detail = "Les agents attendent le coup d'envoi.";
    titre = "Prêt à jouer";
    texte = "Cliquez sur « Nouvelle partie » pour lancer les agents.";
  }
  $("trait").textContent = trait;
  $("detail").textContent = detail;

  // « Quitter la partie » : visible seulement pendant une partie
  const quitter = $("quitter");
  quitter.hidden = etat.statut !== "en cours";
  if (quitter.hidden) {
    quitter.disabled = false;
    quitter.textContent = "Quitter la partie";
  }

  $("annonce").hidden = !titre;
  $("annonce").classList.toggle("erreur", erreur);
  $("annonce-titre").textContent = titre;
  $("annonce-texte").textContent = texte;
}

// ── Mise à jour générale ──────────────────────────────────────────────────────

function afficher(etat) {
  // Nouvelle partie : on repart de zéro (sans relire l'historique si on ouvre la page en cours de partie)
  if (etat.id !== partieId) {
    dejaLus = partieId === null ? etat.commentaires.length : 0;
    partieId = etat.id;
    fenAffichee = null;
    nbCommentaires = -1;
  }

  const sans = listeCoups(etat.coups);
  if (etat.fen !== fenAffichee) {
    // Échec : le dernier coup finit par + ou # ; c'est le roi du camp qui a le trait qui est attaqué
    const enEchec = /[+#]$/.test(sans.at(-1) || "");
    const roi = enEchec ? (etat.trait === "blanc" ? "K" : "k") : null;
    dessinerPlateau(etat.fen, etat.dernier_coup, roi, fenAffichee !== null);
    fenAffichee = etat.fen;
  }

  const prises = compterPrises(etat.fen);
  afficherCamp("blanc", etat, prises);
  afficherCamp("noir", etat, prises);
  afficherCoups(etat.coups);
  afficherCommentaires(etat.commentaires);
  afficherJournal(etat.journal);
  afficherStatut(etat, sans.length);

  // Nouveaux commentaires : à voix haute, ou seulement le portrait qui s'anime
  etat.commentaires.slice(dejaLus).forEach((c) => (c.voix ? dire(c.texte) : animerAvatar(2500)));
  dejaLus = etat.commentaires.length;
}

async function rafraichir() {
  try {
    afficher(await (await fetch("/api/etat")).json());
  } catch {
    $("trait").textContent = "Serveur injoignable";
    $("detail").textContent = "uvicorn est-il lancé ?";
    document.querySelector(".etat-partie").classList.add("erreur");
  }
}

async function nouvellePartie() {
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  await fetch("/api/partie", { method: "POST" });
  rafraichir();
}

// Arrêt demandé au serveur : la partie s'arrête dès que l'agent en cours a fini (quelques secondes au plus)
async function quitterPartie() {
  $("quitter").disabled = true;
  $("quitter").textContent = "Arrêt en cours…";
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  await fetch("/api/arreter", { method: "POST" });
  rafraichir();
}

$("nouvelle").addEventListener("click", nouvellePartie);
$("quitter").addEventListener("click", quitterPartie);
$("annonce-bouton").addEventListener("click", nouvellePartie);
$("bouton-journal").addEventListener("click", () => ouvrirJournal(!$("tiroir-journal").classList.contains("ouvert")));
$("fermer-journal").addEventListener("click", () => ouvrirJournal(false));
document.addEventListener("keydown", (e) => { if (e.key === "Escape") ouvrirJournal(false); });

// Position de départ tout de suite, sans attendre la réponse du serveur
dessinerPlateau(POSITION_DEPART, null, null, false);
preparerPieces();
rafraichir();
setInterval(rafraichir, 1000);
