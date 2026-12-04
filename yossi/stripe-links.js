/* Liens Stripe des quatre produits YOSSI. Uniquement les liens publics buy.stripe.com. */
(() => {
  "use strict";
  const produits = {
    "v01": "", // Accroches pour contenus courts
    "v02": "", // Plan de série de contenus
    "v03": "", // Score avant publication
    "v04": "", // Analyse des contenus gagnants
  };
  window.YOSSI_STRIPE = id => {
    if (!Object.hasOwn(produits,id)||typeof produits[id]!=="string"||!produits[id].trim()) return "";
    try {
      const u=new URL(produits[id].trim());
      return u.protocol==="https:"&&u.hostname==="buy.stripe.com"&&!u.username&&!u.password&&!u.port&&/^\/[a-zA-Z0-9_-]+\/?$/.test(u.pathname)?u.href:"";
    } catch { return ""; }
  };
})();
