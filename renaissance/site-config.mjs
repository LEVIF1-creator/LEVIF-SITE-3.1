export const config = {
  "routes": {
    "home": "index.html",
    "art": "index-carickat.html",
    "gallery": "galerie.html",
    "process": "process.html",
    "cat": "projet-le-chat.html",
    "order": "commande.html",
    "beb": "index-beb.html",
    "yossi": "index-yossi.html",
    "flux": "catalogue-flux.html"
  },
  "external": {
    "bebSupport": "https://ko-fi.com/blorillaandbabyfly"
  },
  "status": {
    "socialLinks": "pending-verification",
    "yossi": "prototype",
    "fluxCheckout": "not-configured"
  }
};
export function route(key){if(!Object.hasOwn(config.routes,key))throw new Error('Unknown route: '+key);return new URL('../'+config.routes[key],import.meta.url).href;}
export function external(key){if(!Object.hasOwn(config.external,key))throw new Error('Unknown external link: '+key);return config.external[key];}
