# Livraison directe FLUX / YOSSI · recette isolée

Acheter sur le site → lien Stripe test existant → retour sur le site → vérification Stripe côté serveur → téléchargement du ZIP privé. Aucun compte client, aucun e-mail, aucun service d’envoi. La recette couvre un ZIP fictif et un Payment Link de test, pas tout le catalogue.

- Actif uniquement dans une préversion Vercel, et seulement après configuration. Toujours désactivé sur le site en production.
- Un cookie d’achat temporaire rapproche la session Stripe du navigateur d’origine sans collecter d’adresse e-mail. Réutiliser le même navigateur. Une URL copiée sur un autre navigateur est insuffisante.
- La route vérifie la session, le lien, le montant, la devise, le prix, le signal de paiement et l’absence de remboursement ou de contestation. Le fichier privé est revérifié avant le départ vers Stripe et avant le téléchargement.
- Un paiement différé affiche une attente. Le client peut actualiser. Aucun ZIP n’est servi sans preuve de paiement. La recette ne couvre pas la récupération si le client ferme Stripe avant le retour, perd son cookie, ou change d’appareil.

## Brancher le test

1. Vérifier la préversion et son accès, sans toucher à la protection du site public. Le retour Stripe doit viser exactement cette URL.
2. Pour FLUX Ping **de test uniquement**, régler le retour sur `<préversion>/api/retour-livraison?session_id={CHECKOUT_SESSION_ID}`. Le bouton refuse de partir si cette adresse n’est pas configurée dans Stripe.
3. Enregistrer dans Vercel une clé Stripe restreinte test avec lecture du compte, des Payment Links, des Checkout Sessions et des paiements/charges, et l’accès à l’archive Blob privée. Limiter les secrets à la branche de recette. Ne jamais les partager dans le chat ni GitHub. Les identifiants du prix/lien/compte, le montant et l’empreinte sont les autres réglages. Laisser `DELIVERY_TEST_ENABLED=no` tant que le test complet n’est pas prêt.
4. Tester avec une carte Stripe de test, vérifier retour, empreinte du ZIP, refus d’un lien copié sur un autre navigateur et blocage après remboursement. Les tests locaux : `node --test test-direct.mjs`.

Avant ouverture commerciale : réconcilier aussi les événements Stripe signés pour retrouver les commandes sans retour réussi, prévoir une récupération sans compte, charger et vérifier les vraies archives et les gros téléchargements, confirmer TVA et hébergement commercial. [Stripe : traitement après paiement](https://docs.stripe.com/checkout/fulfillment).
