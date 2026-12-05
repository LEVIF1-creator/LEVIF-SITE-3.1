(() => {
  "use strict";
  for (const zone of document.querySelectorAll("[data-paiement-modele]")) {
    const url = window.YOSSI_STRIPE_SITE?.(zone.dataset.paiementModele) || "";
    if (!url) continue;
    const bouton = document.createElement("a");
    bouton.className = "tag";
    bouton.textContent = "Acheter le kit";
    bouton.href = url;
    bouton.rel = "noopener";
    zone.replaceChildren(bouton);
  }
})();
