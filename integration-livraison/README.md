# Pilote livraison Stripe · Ateliers LEVIF

Prévu pour un **projet Vercel isolé**, racine `integration-livraison`. Pas de modification de la boutique ni de Stripe réel. Le pilote reste fermé sauf en Preview, sur un lien Stripe du bac à sable, une archive privée contrôlée et une seule adresse de recette autorisée.

### Préparer les connexions

1. Dans Vercel, ouvrir un projet de test et connecter le stockage Blob **privé**, une base Redis Upstash à conservation durable **sans éviction**, et limiter la configuration à cette Preview. Garder la protection des autres déploiements. Le webhook Stripe et le parcours de téléchargement doivent pouvoir joindre cette Preview; ne pas désactiver la protection du projet de production.
2. Téléverser uniquement l'archive de recette dans le Blob, chemin `pilot/levif-recette.zip`, moins de 3 Mio. Renseigner son SHA-256. Un achat de test sur un autre lien ne donne accès à aucun produit.
3. Vérifier la boîte `ateliers@levif-art.fr` dans le service de messagerie OVH. Le code est prévu pour SMTP TLS sur le port 465. Ne pas modifier le DNS ni substituer une autre adresse sans le signaler. Si l'hébergement bloque la connexion SMTP, passer à un expéditeur transactionnel avec domaine validé avant de réessayer.
4. Dans le bac à sable Stripe, créer une clé restreinte test lecture seule pour le compte, les sessions/paniers et les paiements/charges, et un endpoint Preview `/api/stripe-livraison` pour `checkout.session.completed` et `checkout.session.async_payment_succeeded`.
5. Variables de Preview: `DELIVERY_SITE_ORIGIN`, `DELIVERY_BLOB_ORIGIN`, `DELIVERY_ZIP_SHA256`, `DELIVERY_STRIPE_ACCOUNT`, `DELIVERY_PRICE_ID`, `DELIVERY_PRICE_CENTS`, `DELIVERY_PAYMENT_LINK_ID`, `DELIVERY_TEST_TO`, `UPSTASH_REDIS_REST_URL`. Stocker `DELIVERY_WEBHOOK_SECRET`, `DELIVERY_STRIPE_KEY`, `BLOB_READ_WRITE_TOKEN`, `UPSTASH_REDIS_REST_TOKEN` et `DELIVERY_OVH_SMTP_PASSWORD` comme valeurs sensibles dans Vercel, jamais dans le dépôt. Activer `DELIVERY_TEST_ENABLED=yes` seulement une fois ces branchements vérifiés.
6. Effectuer un achat dans Stripe **test** avec l'adresse autorisée. Vérifier la réception, l'empreinte du ZIP téléchargé, un rejeu sans double e-mail et l'invalidation après remboursement. En cas d'incertitude SMTP, le processus s'arrête pour rapprochement; il ne relance pas automatiquement l'envoi.

Aucune clé, archive de vente ni configuration produit dans le dépôt. La limite de 3 Mio est volontaire pour le pilote: les packs plus lourds requièrent une autorisation de téléchargement privée adaptée avant ouverture. Le déploiement, la réception du vrai e-mail et la validation Stripe restent à faire après les branchements.
