/* Verrou de publication. Les pages restent fermées si ce fichier ne charge pas.
   N'activer une marque qu'après validation TVA et essai de livraison. */
(() => {
  "use strict";
  window.LEVIF_CHECKOUT_OPEN = Object.freeze({ flux: false, yossi: false });
})();
