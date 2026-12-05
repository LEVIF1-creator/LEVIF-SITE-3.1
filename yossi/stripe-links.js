/* Liens Stripe YOSSI : outils et modèles distincts, fermés par défaut. */
(() => {
  "use strict";
  const produits = {
    "v01": "", // Accroches pour contenus courts
    "v02": "", // Plan de série de contenus
    "v03": "", // Score avant publication
    "v04": "", // Analyse des contenus gagnants
  };
  const sites = {
    "bio-liens": "",
    "portfolio-video": "",
    "kit-media": "",
    "lancement-serie": "",
  };
  const lire = (groupe, id) => {
    if (window.LEVIF_CHECKOUT_OPEN?.yossi !== true || !Object.hasOwn(groupe, id)) return "";
    const value = groupe[id];
    if (typeof value !== "string" || !value.trim()) return "";
    try {
      const u = new URL(value.trim());
      return u.protocol === "https:" && u.hostname === "buy.stripe.com" &&
        !u.username && !u.password && !u.port && !u.pathname.startsWith("/test_") &&
        /^\/[a-zA-Z0-9_-]+\/?$/.test(u.pathname) ? u.href : "";
    } catch { return ""; }
  };
  window.YOSSI_STRIPE = id => lire(produits, id);
  window.YOSSI_STRIPE_SITE = id => lire(sites, id);
})();
