# Livraison directe FLUX / YOSSI · catalogue de test

Acheter sur le site → lien Stripe de test → retour → vérification Stripe côté serveur → téléchargement du ZIP privé. Aucun compte client, aucun e-mail et aucun Make ou Resend. Le module couvre 146 références existantes : 38 outils et 100 sites FLUX, 4 outils et 4 sites YOSSI. F29 est exclu. Les quatre tarifs des sites YOSSI restent de test.

- Démarre uniquement sur une préversion Vercel configurée avec une clé Stripe restreinte test et le stockage privé. Refuse tout lien ou session réelle.
- Au paiement, le produit est choisi côté serveur par correspondance unique lien/prix. Une signature lie ce paiement au navigateur d’origine, sans compte client. Durant sept jours, le retour Stripe peut être rouvert dans ce même navigateur. Aucun ZIP n’est servi sans preuve d’un paiement non remboursé.
- Le coffre versionné `catalogue-direct-v1.levifpack` contient les 146 ZIP intacts. Le serveur lit l’objet privé, vérifie son empreinte et ne retourne que le fichier correspondant. Le coffre et son index interne ne doivent jamais être publiés. Le seul identifiant public est la référence de catalogue.
- `npm test` : vérifications du parcours et de la reprise, dont retour sans cookie, paiement en attente, remboursement et montant incorrect. `node check-146.mjs <coffre> <inventaire privé>` : 146 achats fictifs, 146 fichiers vérifiés et 146 mauvais prix refusés.

## Connexions à terminer

1. Déposer le coffre dans le Blob **privé** de recette, à la racine, sous le nom exact ci-dessus. Ne pas mettre les ZIP dans le dépôt GitHub ni dans les fichiers statiques.
2. Configurer les Payment Links **de test** sur le retour exact `<préversion>/api/retour-livraison?session_id={CHECKOUT_SESSION_ID}`. Le bouton refuse de partir si le lien Stripe ne revient pas à cette adresse. Tester d’abord FLUX Ping et conserver les ventes réelles fermées.
3. Enregistrer en secrets dans Vercel, sur la seule branche de recette, le jeton du stockage et une clé Stripe restreinte pour lire compte, Payment Links, Checkout Sessions et paiements/charges. Ne transmettre aucun secret dans le chat. Basculer `DELIVERY_TEST_ENABLED` uniquement une fois prêt.
4. Tester avec une carte Stripe de test sur une préversion joignable sans authentification Vercel par le navigateur du client. Vérifier retour, empreinte du ZIP, refus d’un lien copié sur un autre navigateur et blocage après remboursement.

La branche fournit aussi une reprise dans le même navigateur, même si Stripe a été fermé avant le retour. Configurer un webhook **test** joignable sur `/api/stripe-livraison` (événements `checkout.session.completed` et `checkout.session.async_payment_succeeded`), et stocker sa valeur de signature dans `DELIVERY_WEBHOOK_SECRET`, sur la seule branche de recette. Ne pas exposer les préversions du site public ni leur secret d’automatisation. Les notifications signées ne journalisent que les sessions test payées et vérifiées, sous un identifiant opaque et pour sept jours. La liste est limitée au navigateur d’origine ; consulter une entrée contrôle à nouveau le paiement et le produit. Aucun e-mail ni compte client. Cette route n’est pas raccordée à Stripe tant que la destination et le secret ne sont pas configurés.

Avant ouverture commerciale : vérifier la réception effective des événements, prévoir une procédure de récupération sans compte en cas de perte du navigateur, puis vérifier TVA et hébergement commercial. [Stripe : traitement après paiement](https://docs.stripe.com/checkout/fulfillment).
