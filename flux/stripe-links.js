/* Liens de paiement FLUX
   Colle le lien Stripe Payment Links (https://buy.stripe.com/...) entre les
   guillemets de la bonne ligne. Vide = pas d'achat. Ne colle jamais de clé API.
   L’ouverture de la vitrine est indépendante : voir /assets/checkout-opening.js.
   F29 est un prototype et reste indisponible sur la vitrine principale. */
(() => {
  "use strict";
  const produits = {
    "atelier": "https://buy.stripe.com/bJebJ089x6ztg509nQ0RG0B", // Atelier
    "f01": "https://buy.stripe.com/eVq3cu2PdaPJ6uqeIa0RG0D", // Calendrier multiréseaux
    "f02": "https://buy.stripe.com/8x2dR8cpNaPJcSOdE60RG0E", // Sélection de shorts
    "f03": "https://buy.stripe.com/00w28q89x0b55qmgQi0RG0F", // Médiathèque anti-doublons
    "f04": "https://buy.stripe.com/aFacN489xe1VaKGdE60RG0G", // Descriptions multiplateformes
    "f05": "https://buy.stripe.com/aFa6oG4Xl2jd9GC9nQ0RG0H", // Veille de tendances
    "f06": "https://buy.stripe.com/5kQdR81L9f5Z4mi7fI0RG0I", // Recyclage de contenus longs
    "f07": "https://buy.stripe.com/28E5kC3Th7DxaKGfMe0RG0J", // Tableau de bord créateur
    "f08": "https://buy.stripe.com/00w00i3Th6zt9GCeIa0RG0K", // Tri des commentaires
    "f09": "https://buy.stripe.com/aFa4gy9dB1f91a643w0RG0L", // Kit de lancement créatif
    "f10": "https://buy.stripe.com/eVq7sK2Pd6zt3ie1Vo0RG0M", // Collaborations et sponsors
    "f11": "https://buy.stripe.com/bJe7sKcpNf5Z4miarU0RG0N", // Capture et qualification de prospects
    "f12": "https://buy.stripe.com/7sYbJ09dBaPJbOKbvY0RG0O", // Devis et suivi commercial
    "f13": "https://buy.stripe.com/5kQbJ09dBga3g506bE0RG0P", // Commandes boutique vers registre
    "f14": "https://buy.stripe.com/8x23cu75tbTN8Cy57A0RG0Q", // Facturation et rapprochement
    "f15": "https://buy.stripe.com/28E8wO0H56ztdWS7fI0RG0R", // Relances de rendez-vous
    "f16": "https://buy.stripe.com/eVq28qdtR9LF5qm1Vo0RG0S", // SAV et tri de demandes
    "f17": "https://buy.stripe.com/00w5kC2Pd2jdg500Rk0RG0T", // Demandes d'avis éthiques
    "f18": "https://buy.stripe.com/cNieVcblJbTN7yu1Vo0RG0U", // Alertes de stock
    "f19": "https://buy.stripe.com/4gMdR889xbTNg507fI0RG0V", // Reporting dirigeant hebdomadaire
    "f20": "https://buy.stripe.com/7sYaEW61p2jd7yuarU0RG0W", // Onboarding client
    "f21": "https://buy.stripe.com/4gM4gy9dBcXR5qmfMe0RG0X", // Assistant de gestion de projet
    "f22": "https://buy.stripe.com/fZu5kC4Xlga36uqarU0RG0Y", // Base de connaissances locale
    "f23": "https://buy.stripe.com/bJe5kCgG3aPJg50arU0RG0Z", // Veille métier et digest
    "f24": "https://buy.stripe.com/bJe14m0H54rl5qmcA20RG10", // Révisions espacées
    "f25": "https://buy.stripe.com/dRm6oG2Pd2jd8CyeIa0RG11", // Événements et inscriptions
    "f26": "https://buy.stripe.com/14AdR8fBZ1f9dWSeIa0RG12", // Dossiers administratifs
    "f27": "https://buy.stripe.com/6oUcN40H5aPJ4mi7fI0RG13", // Sauvegarde et contrôle
    "f28": "https://buy.stripe.com/6oU3cu89x8HBg501Vo0RG14", // Validation d'équipe
    "f29": "", // Parrainage (prototype interne)
    "f30": "https://buy.stripe.com/aFadR81L92jd5qm2Zs0RG15", // FLUX Control
    "flux": "https://buy.stripe.com/9B63cu75tga3g50eIa0RG0z", // Flux
    "memoire": "https://buy.stripe.com/14A7sKahF0b59GC0Rk0RG0A", // Mémoire
    "nudge": "https://buy.stripe.com/00waEW75tf5ZdWSbvY0RG0w", // Nudge
    "ping": "https://buy.stripe.com/8x26oGcpN9LF9GC7fI0RG0u", // Ping
    "radar": "https://buy.stripe.com/dRmaEWdtRbTN5qmfMe0RG0y", // Radar
    "relais": "https://buy.stripe.com/9B64gy2Pd5vpaKGeIa0RG0C", // Relais
    "stash": "https://buy.stripe.com/eVq7sK89x9LFg508jM0RG0v", // Stash
    "tally": "https://buy.stripe.com/cNidR875t8HBdWSeIa0RG0x", // Tally
    "pack-essentiels": "", // Pack des neuf outils de base
  };
  const sites = {
    "plombier": "https://buy.stripe.com/5kQbJ0dtRf5Z4mi43w0RG16", // 1 · Plomberie
    "electricien": "https://buy.stripe.com/dRmdR82Pd5vp2ea8jM0RG17", // 2 · Électricité
    "menuisier": "https://buy.stripe.com/eVqaEWgG38HB8Cy1Vo0RG18", // 3 · Menuiserie
    "peintre": "https://buy.stripe.com/fZu00i4Xl0b5dWSgQi0RG19", // 4 · Peinture en bâtiment
    "macon": "https://buy.stripe.com/bJe00i89x3nh9GCarU0RG1a", // 5 · Maçonnerie
    "couvreur": "https://buy.stripe.com/bJedR8blJ6ztaKG6bE0RG1b", // 6 · Couverture
    "serrurier": "https://buy.stripe.com/aFacN4cpN6zt1a643w0RG1c", // 7 · Serrurerie
    "jardinier": "https://buy.stripe.com/6oUcN4dtRga36uq57A0RG1d", // 8 · Jardinage
    "paysagiste": "https://buy.stripe.com/6oUfZg61p8HB1a6fMe0RG1e", // 9 · Paysagisme
    "carreleur": "https://buy.stripe.com/4gM3cublJ6zt3iebvY0RG1f", // 10 · Carrelage
    "plaquiste": "https://buy.stripe.com/7sYcN4blJ9LF2ea7fI0RG1g", // 11 · Plâtrerie
    "chauffagiste": "https://buy.stripe.com/4gMdR82Pde1V6uqbvY0RG1h", // 12 · Chauffage
    "climatisation": "https://buy.stripe.com/cNi9AS4Xl6zt9GCarU0RG1i", // 13 · Climatisation
    "demenageur": "https://buy.stripe.com/7sY28qgG3aPJ6uq1Vo0RG1j", // 14 · Déménagement
    "nettoyage": "https://buy.stripe.com/aFacN42Pd0b51a6dE60RG1k", // 15 · Nettoyage professionnel
    "pressing": "https://buy.stripe.com/cNi4gy3ThaPJ2ea9nQ0RG1l", // 16 · Pressing et blanchisserie
    "mecanicien": "https://buy.stripe.com/8x24gyfBZ7Dx9GC6bE0RG1m", // 17 · Garage automobile
    "carrosserie": "https://buy.stripe.com/4gM28q9dB3nh3ieeIa0RG1n", // 18 · Carrosserie
    "auto-ecole": "https://buy.stripe.com/aFa4gy1L9cXR9GCcA20RG1o", // 19 · Auto-école
    "taxi": "https://buy.stripe.com/8x23cugG3f5Z3iecA20RG1p", // 20 · Taxi et transport
    "coiffeur": "https://buy.stripe.com/00w00i4Xle1V9GC7fI0RG1q", // 21 · Salon de coiffure
    "barbier": "https://buy.stripe.com/4gM6oG61p2jd6uq0Rk0RG1r", // 22 · Barbier
    "esthetique": "https://buy.stripe.com/8x2aEWfBZ2jd8Cy7fI0RG1s", // 23 · Institut de beauté
    "onglerie": "https://buy.stripe.com/00wcN41L94rl8Cy8jM0RG1t", // 24 · Prothésiste ongulaire
    "maquilleuse": "https://buy.stripe.com/6oUcN4exVf5ZaKG0Rk0RG1u", // 25 · Maquillage
    "tatoueur": "https://buy.stripe.com/bJeaEW0H55vp5qm8jM0RG1v", // 26 · Studio de tatouage
    "massage": "https://buy.stripe.com/8x2eVc89x2jdf0W7fI0RG1w", // 27 · Massage bien-être
    "yoga": "https://buy.stripe.com/14AeVc2Pdga3062gQi0RG1x", // 28 · Cours de yoga
    "pilates": "https://buy.stripe.com/4gMbJ0exV7DxcSO43w0RG1y", // 29 · Studio de pilates
    "coach-sportif": "https://buy.stripe.com/00weVcahF2jd8CycA20RG1z", // 30 · Coaching sportif
    "danse": "https://buy.stripe.com/dRm14m4Xle1V4mi0Rk0RG1A", // 31 · École de danse
    "arts-martiaux": "https://buy.stripe.com/bJecN4ahF7Dxf0WfMe0RG1B", // 32 · Club d'arts martiaux
    "kine": "https://buy.stripe.com/28EfZg2Pd9LF0628jM0RG1C", // 33 · Cabinet de kinésithérapie
    "osteopathe": "https://buy.stripe.com/aFa9ASfBZ8HB7yubvY0RG1D", // 34 · Ostéopathie
    "dentiste": "https://buy.stripe.com/eVqfZg75tf5Z9GCgQi0RG1E", // 35 · Cabinet dentaire
    "opticien": "https://buy.stripe.com/bJe28q1L90b56uq43w0RG1F", // 36 · Opticien
    "psychologue": "https://buy.stripe.com/9B65kC2Pd8HB6uqarU0RG1G", // 37 · Cabinet de psychologie
    "dieteticien": "https://buy.stripe.com/7sYcN42Pd1f9bOK43w0RG1H", // 38 · Diététique et nutrition
    "sophrologue": "https://buy.stripe.com/fZubJ0exVe1V2ea9nQ0RG1I", // 39 · Sophrologie
    "infirmier": "https://buy.stripe.com/6oU14mdtR4rlcSO9nQ0RG1J", // 40 · Infirmier à domicile
    "veterinaire": "https://buy.stripe.com/bJeeVcdtR5vp062bvY0RG1K", // 41 · Cabinet vétérinaire
    "toiletteur": "https://buy.stripe.com/7sYdR8dtR1f94mi43w0RG1L", // 42 · Toilettage canin et félin
    "educateur-canin": "https://buy.stripe.com/dRm4gy0H57Dx4mi0Rk0RG1M", // 43 · Éducation canine
    "pension-animaux": "https://buy.stripe.com/fZuaEW75t4rl9GC6bE0RG1N", // 44 · Pension pour animaux
    "boulanger": "https://buy.stripe.com/8x228qahF0b59GC2Zs0RG1O", // 45 · Boulangerie
    "patissier": "https://buy.stripe.com/7sY3cu3Th1f95qmeIa0RG1P", // 46 · Pâtisserie
    "traiteur": "https://buy.stripe.com/3cIdR8exVe1VdWS1Vo0RG1Q", // 47 · Traiteur
    "restaurant": "https://buy.stripe.com/5kQbJ01L91f9dWSgQi0RG1R", // 48 · Restaurant
    "pizzeria": "https://buy.stripe.com/4gMeVc0H57Dx0628jM0RG1S", // 49 · Pizzeria
    "food-truck": "https://buy.stripe.com/00w6oGblJcXR3ieeIa0RG1T", // 50 · Food truck
    "cafe": "https://buy.stripe.com/14A9AScpNbTN2ea1Vo0RG1U", // 51 · Café et salon de thé
    "epicerie-fine": "https://buy.stripe.com/7sYfZgdtRaPJaKG43w0RG1V", // 52 · Épicerie fine et bio
    "vigneron": "https://buy.stripe.com/cNi6oGahFga31a67fI0RG1W", // 53 · Domaine viticole
    "fleuriste": "https://buy.stripe.com/fZufZgexVe1VaKG9nQ0RG1X", // 54 · Fleuriste
    "brasseur": "https://buy.stripe.com/fZu5kC89xcXR1a67fI0RG1Y", // 55 · Brasserie artisanale
    "photographe": "https://buy.stripe.com/fZu00iblJ5vpf0WeIa0RG1Z", // 56 · Photographe
    "videaste": "https://buy.stripe.com/bJe4gy4Xle1VcSO7fI0RG20", // 57 · Vidéaste
    "dj": "https://buy.stripe.com/3cI3cu75t7Dxg50arU0RG21", // 58 · DJ et animation
    "musicien": "https://buy.stripe.com/dRm3cu89xf5Z6uqarU0RG22", // 59 · Musicien et groupe
    "professeur-musique": "https://buy.stripe.com/fZu00iexVe1VbOK2Zs0RG23", // 60 · Cours de musique
    "artiste-peintre": "https://buy.stripe.com/9B65kC61pf5Z8Cy6bE0RG24", // 61 · Artiste peintre
    "ceramiste": "https://buy.stripe.com/6oUfZgexV1f9aKGfMe0RG25", // 62 · Céramiste
    "bijoutier": "https://buy.stripe.com/5kQfZg4Xl1f96uqarU0RG26", // 63 · Créateur de bijoux
    "couturier": "https://buy.stripe.com/3cI6oG0H50b5dWSeIa0RG27", // 64 · Couture et retouches
    "tapissier": "https://buy.stripe.com/8x27sKblJ0b59GC57A0RG28", // 65 · Tapissier
    "graphiste": "https://buy.stripe.com/bJedR8ahF9LFg5043w0RG29", // 66 · Graphiste
    "developpeur-web": "https://buy.stripe.com/8x23cu4Xl6ztcSO2Zs0RG2a", // 67 · Développeur web freelance
    "community-manager": "https://buy.stripe.com/cNi3cu1L99LFcSO8jM0RG2b", // 68 · Community manager
    "redacteur": "https://buy.stripe.com/bJe4gyexVbTNcSO1Vo0RG2c", // 69 · Rédacteur web
    "traducteur": "https://buy.stripe.com/3cI5kC4Xl4rlbOK43w0RG2d", // 70 · Traducteur
    "consultant": "https://buy.stripe.com/5kQdR861p6zt4mi1Vo0RG2e", // 71 · Consultant indépendant
    "coach-pro": "https://buy.stripe.com/6oU3cu2Pdga3f0WeIa0RG2f", // 72 · Coach professionnel
    "comptable": "https://buy.stripe.com/14A00i1L99LFg5057A0RG2g", // 73 · Cabinet comptable
    "secretaire": "https://buy.stripe.com/aFacN40H53nh3iebvY0RG2h", // 74 · Assistante indépendante
    "avocat": "https://buy.stripe.com/9B69AS3ThaPJ7yu0Rk0RG2i", // 75 · Cabinet d'avocat
    "notaire": "https://buy.stripe.com/00w14m0H53nh3ie7fI0RG2j", // 76 · Étude notariale
    "agent-immobilier": "https://buy.stripe.com/bJefZggG3f5Z7yudE60RG2k", // 77 · Agence immobilière
    "diagnostiqueur": "https://buy.stripe.com/7sYcN475t5vp1a60Rk0RG2l", // 78 · Diagnostics immobiliers
    "architecte": "https://buy.stripe.com/eVq4gy2Pde1V062fMe0RG2m", // 79 · Architecte
    "decorateur": "https://buy.stripe.com/8x27sK2Pd5vpf0W9nQ0RG2n", // 80 · Décoration d'intérieur
    "assureur": "https://buy.stripe.com/dRmbJ0gG3cXR4micA20RG2o", // 81 · Courtier en assurance
    "formateur": "https://buy.stripe.com/6oU3cu75t5vp06243w0RG2p", // 82 · Organisme de formation
    "cours-particuliers": "https://buy.stripe.com/28E8wOdtRaPJ8Cy9nQ0RG2q", // 83 · Cours particuliers
    "cours-langues": "https://buy.stripe.com/5kQ8wO3Th6ztf0WgQi0RG2r", // 84 · Cours de langues
    "micro-creche": "https://buy.stripe.com/14A6oGgG3aPJg50eIa0RG2s", // 85 · Micro-crèche
    "assistante-maternelle": "https://buy.stripe.com/3cI4gygG34rl6uq2Zs0RG2t", // 86 · Assistante maternelle
    "aide-domicile": "https://buy.stripe.com/28E6oG61paPJdWSgQi0RG2u", // 87 · Aide à domicile
    "babysitting": "https://buy.stripe.com/fZuaEW3The1Vg50dE60RG2v", // 88 · Garde d'enfants
    "location-velos": "https://buy.stripe.com/dRm8wOdtR9LF2ea57A0RG2w", // 89 · Location de vélos
    "guide": "https://buy.stripe.com/5kQ6oGexVcXR2ea0Rk0RG2x", // 90 · Guide touristique
    "gite": "https://buy.stripe.com/4gMcN42PdaPJg509nQ0RG2y", // 91 · Gîte et chambres d'hôtes
    "camping": "https://buy.stripe.com/bJe14m1L92jd0627fI0RG2z", // 92 · Camping
    "organisateur-mariage": "https://buy.stripe.com/fZucN40H58HBaKGdE60RG2A", // 93 · Organisation de mariage
    "salle-reception": "https://buy.stripe.com/14AeVc2Pdf5Z062fMe0RG2B", // 94 · Salle de réception
    "location-materiel": "https://buy.stripe.com/9B6aEW61pcXRf0W8jM0RG2C", // 95 · Location de matériel
    "agriculteur": "https://buy.stripe.com/7sYaEW89x0b506243w0RG2D", // 96 · Ferme et vente directe
    "apiculteur": "https://buy.stripe.com/dRmfZgexV9LF7yufMe0RG2E", // 97 · Apiculteur
    "association": "https://buy.stripe.com/5kQ4gy89x0b51a6dE60RG2F", // 98 · Association locale
    "club-sport": "https://buy.stripe.com/aFa7sKdtRe1V7yu6bE0RG2G", // 99 · Club sportif
    "maison-quartier": "https://buy.stripe.com/eVq8wO89xe1VdWSbvY0RG2H", // 100 · Maison de quartier
  };
  window.LEVIF_STRIPE = (famille, id) => {
    if (window.LEVIF_CHECKOUT_OPEN?.flux !== true) return "";
    if (famille === "produits" && id === "f29") return "";
    const groupe = famille === "produits" ? produits : famille === "sites" ? sites : null;
    if (!groupe || !Object.hasOwn(groupe, id)) return "";
    const value = groupe[id];
    if (typeof value !== "string" || !value.trim()) return "";
    try {
      const url = new URL(value.trim());
      return url.protocol === "https:" && url.hostname === "buy.stripe.com" &&
        !url.username && !url.password && !url.port &&
        !url.pathname.startsWith("/test_") && /^\/[a-zA-Z0-9_-]+\/?$/.test(url.pathname) ? url.href : "";
    } catch { return ""; }
  };
})();
