/* Liens Stripe YOSSI : outils et modèles distincts, fermés par défaut. */
(() => {
  "use strict";
  const produits = {
    "v01": "https://buy.stripe.com/6oUdR80H5bTNaKG8jM0RG2I", // Accroches pour contenus courts
    "v02": "https://buy.stripe.com/4gM00i0H54rl8Cy0Rk0RG2J", // Plan de série de contenus
    "v03": "https://buy.stripe.com/8x2eVccpN8HBf0W6bE0RG2K", // Score avant publication
    "v04": "https://buy.stripe.com/bJe5kC89xe1VbOK2Zs0RG2L", // Analyse des contenus gagnants
  };
  const sites = {
    "bio-liens": "https://buy.stripe.com/cNi7sKdtR8HB0626bE0RG2M",
    "portfolio-video": "https://buy.stripe.com/bJe14mexV7Dx4mi7fI0RG2N",
    "kit-media": "https://buy.stripe.com/6oU00idtR9LF7yucA20RG2O",
    "lancement-serie": "https://buy.stripe.com/6oU9AS9dBga31a68jM0RG2P",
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
