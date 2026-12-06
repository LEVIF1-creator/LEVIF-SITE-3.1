# Retours privés FLUX (recette uniquement)

## Branchement sur la branche de préversion

- Dépendance Vercel : `@vercel/blob` **2.9.0** dans le `package.json` racine, avec lockfile cohérent. La fonction HTTP peut vivre dans `api/flux-retour.mjs` en réexportant le `default` de `vercel-feedback.mjs`, à côté duquel se trouve `feedback.mjs`.
- Confirmer que le déploiement est une **Preview**, que `VERCEL_GIT_COMMIT_REF=recette-relation-flux`, et que la protection Vercel de la préversion reste active. Configurer uniquement pour cette branche : `FLUX_FEEDBACK_ENABLED=yes`, `FLUX_FEEDBACK_PREVIEW_ORIGIN=https://<preview>.vercel.app`, `FLUX_FEEDBACK_BLOB_ORIGIN=https://<store>.private.blob.vercel-storage.com` et le secret `FLUX_FEEDBACK_BLOB_TOKEN`. Les valeurs manquantes ou une branche différente rendent le formulaire indisponible. Ne pas reprendre les secrets/export de la boutique.
- Utiliser un **nouveau store Blob privé réservé aux retours** (pas le coffre Stripe), dont l’identifiant doit correspondre au jeton. L’objet privé reçoit un TTL de 30 jours et n’est pas écrasable. Confirmer ce TTL dans le tableau de bord, ainsi que l’absence de réseau d’accès anonyme. Aucun compte de client n’est créé.
- Dans cette Preview, tester avec un commentaire et une image entièrement fictifs. L’interface montre la référence après succès, pas un e-mail ni une publication. Le propriétaire inspecte l’objet JSON dans le tableau de bord authentifié du store. L’objet contient commentaire, référence produit optionnelle, adresse optionnelle et image en base64, sans nom de fichier. Il n’existe aucune route publique de lecture.
- Ne pas afficher un fichier envoyé ni l’interpréter comme HTML. La vérification contrôle la structure et les dimensions sans décoder/réencoder l’image : une image peut toujours contenir des métadonnées. Prévenir les utilisateurs de ne pas transmettre de données personnelles de tiers, et supprimer les métadonnées via réencodage contrôlé avant toute réutilisation autorisée.
- Avant déploiement public : stockage pérenne reprenant la suppression automatique, accès modérateur vérifié, stratégie anti-abus distribuée, notice de confidentialité avec la durée effectivement appliquée, suivi/SAV opérationnel et permission distincte avant publication d’un témoignage. La recette n’accepte aucun vrai retour et ne se rend pas joignable hors Vercel Preview.

## Contrat

`POST /api/flux-retour`, strictement depuis la même origine, `multipart/form-data`.
- `comment` : obligatoire, 20 à 2 000 caractères.
- `email` : facultatif, pour réponse.
- `product` : identifiant minuscule facultatif, chiffres, lettres et tirets.
- `photo` : facultative, un fichier JPEG / PNG / WebP non animé, au plus 2 000 000 octets.
- `website` : honeypot facultatif, vide (ne pas le présenter comme un champ utilisateur).

Réponse `201` avec `{ "ok": true, "reference": "FLX-…" }`. Les autres statuts renvoient `{ "ok": false, "error": "…" }`. En cas de 503, aucun reçu n’est présenté. Un échec après une écriture du fournisseur peut exceptionnellement nécessiter un rapprochement avant nouvelle saisie.

Tests hors ligne : `node --test feedback.test.mjs`. Aucun provider, e-mail ou paiement n’est appelé.
