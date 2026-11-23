// Affiche la partie : interroge le serveur chaque seconde et redessine tout.
const PIECES = { k: "♚", q: "♛", r: "♜", b: "♝", n: "♞", p: "♟" };
const $ = (id) => document.getElementById(id);
let partieId = null;
let commentairesLus = 0;

function dessinerPlateau(fen, dernierCoup) {
  // "rnbqkbnr/pppppppp/8/..." -> 64 caractères, un par case de a8 à h1 ("." = case vide)
  const cases = fen.split(" ")[0].replace(/\d/g, (n) => ".".repeat(n)).replaceAll("/", "");
  const marquees = dernierCoup ? [dernierCoup.slice(0, 2), dernierCoup.slice(2, 4)] : [];
  $("plateau").innerHTML = [...cases].map((c, i) => {
    const ligne = Math.floor(i / 8);
    const nom = "abcdefgh"[i % 8] + (8 - ligne);
    const couleur = (ligne + i) % 2 ? "sombre" : "claire";
    // ︎ : force le dessin en texte (sinon certains systèmes affichent ♟ en emoji)
    const piece = c === "." ? "" :
      `<span class="${c === c.toUpperCase() ? "p-blanc" : "p-noir"}">${PIECES[c.toLowerCase()]}︎</span>`;
    return `<div class="case ${couleur}${marquees.includes(nom) ? " marquee" : ""}" title="${nom}">${piece}</div>`;
  }).join("");
}

// Le texte vient des LLM : textContent (jamais innerHTML) pour qu'il ne puisse pas injecter de HTML.
function remplirListe(id, lignes) {
  $(id).replaceChildren(...lignes.slice().reverse().map(([etiquette, texte]) => {
    const li = document.createElement("li");
    if (etiquette) {
      const b = document.createElement("strong");
      b.textContent = etiquette;
      li.append(b, " ");
    }
    li.append(texte);
    return li;
  }));
}

function dire(texte) {
  if (!("speechSynthesis" in window) || !$("voix").checked) return;
  const phrase = new SpeechSynthesisUtterance(texte);
  phrase.lang = "fr-FR";
  speechSynthesis.speak(phrase);
}

function afficher(etat) {
  dessinerPlateau(etat.fen, etat.dernier_coup);

  for (const camp of ["blanc", "noir"]) {
    $(`plan-${camp}`).textContent = etat.plans[camp] || "…";
    $(`f-${camp}`).textContent =
      `Stratège : ${etat.fournisseurs[`stratege_${camp}`]} · Joueur : ${etat.fournisseurs[`joueur_${camp}`]}`;
  }

  remplirListe("commentaires", etat.commentaires.map((c) => [c.voix ? "🔊" : "", c.texte]));
  remplirListe("journal", etat.journal.map((j) => [j.agent, j.texte]));
  $("coups").textContent = etat.coups || "—";

  $("statut").textContent =
    etat.statut === "en attente" ? "Cliquez sur « Nouvelle partie » pour lancer les agents." :
    etat.statut === "en cours" ? `Partie en cours — trait aux ${etat.trait}s` :
    `Partie ${etat.statut}${etat.resultat ? " : " + etat.resultat : ""}`;

  // Voix : seulement les nouveaux commentaires (pas tout l'historique quand on ouvre la page en cours de partie)
  if (etat.id !== partieId) {
    commentairesLus = partieId === null ? etat.commentaires.length : 0;
    partieId = etat.id;
  }
  etat.commentaires.slice(commentairesLus).filter((c) => c.voix).forEach((c) => dire(c.texte));
  commentairesLus = etat.commentaires.length;
}

async function rafraichir() {
  try {
    afficher(await (await fetch("/api/etat")).json());
  } catch {
    $("statut").textContent = "Serveur injoignable… (uvicorn est-il lancé ?)";
  }
}

$("nouvelle").addEventListener("click", async () => {
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  await fetch("/api/partie", { method: "POST" });
  rafraichir();
});

rafraichir();
setInterval(rafraichir, 1000);
