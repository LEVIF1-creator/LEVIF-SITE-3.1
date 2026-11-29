# RENAISSANCE 01 — Audit initial

Branche isolée de main. Aucun déploiement public autorisé sans validation.

## Inventaire vérifié par lecture
18 pages : index.html, index-carickat.html, galerie.html, boutique.html, commande.html, process.html, projet-le-chat.html, contact.html, a-propos.html, soutien.html, catalogue-flux.html, index-beb.html, index-yossi.html, originaux.html, animaux.html, expression-corporelle.html, caricatures.html, heros.html. Ressources lues : style-carickat.css, trace.js, robots.txt, sitemap.xml.

## Constats
- projet-le-chat.html absent du sitemap.
- Liens sociaux dupliqués ; Instagram signalé inaccessible par le propriétaire, cause non établie.
- Formulaires commande/contact présents ; réception réelle non testée.
- Liens Stripe et WhatsApp présents dans les vitrines ; transactions non testées.
- CSS commun volumineux (48160 caractères) ; analyser cascade et régressions avant refactorisation.
- YOSSI, BÉB, FLUX présents ; fonctionnement des modules et ressources à vérifier.

## Plan
1. Inventaire récursif complet et vérification des ressources, ancres, liens, formulaires, intégrations.
2. Tests navigateur mobile/desktop, accessibilité, performances et sécurité.
3. Prototypes artistiques distincts par branche, conservation du carnet vivant et des médias.
4. Catalogue réel, parcours client, devis, factures, acomptes, administration, prospection raccordable.
5. BÉB immersif et participatif ; YOSSI outils opérationnels et crédits ; FLUX produits installables Python/Make et catalogue de sites.
6. SEO, mesure des conversions, surveillance, sauvegardes et tests de non-régression.

## Critères proposés
Aucun lien interne cassé ; aucune erreur JS bloquante ; aucun formulaire annoncé fonctionnel sans test de réception ; aucune offre fictive ; parcours clavier et mobile ; WCAG 2.2 AA comme cible ; LCP <=2.5s, INP <=200ms, CLS <=0.1 comme cibles terrain au 75e percentile ; validation visuelle et commerciale par le propriétaire avant fusion. Respect RGPD, consentement et sécurité des paiements. Pas de consommation Make ni d'achat sans validation.

## Limites
Inventaire initial non récursif. Aucun test navigateur, paiement, livraison, API, performance ou sécurité réalisé à ce stade. Aucun changement de production.
