# CariCkat — audit de vente et livraison numérique, 28 décembre 2026

Statut : audit en lecture seule effectué, chantier de recette isolé. Aucune activation Stripe, aucun achat, aucune création de produit Stripe, aucun changement de prix, de page publique ou de TITAN.

## Inventaire vérifié
- `originaux.html` : Vitrine Source, œuvre Constitution (original 01), offre physique signée numérotée à 39,99 EUR et poster numérique à 12,99 EUR. Les deux boutons sont étiquetés disponibles alors que leurs liens Stripe sont désactivés.
- `index-carickat.html` : popup poster numérique 12,99 EUR, même lien Stripe.
- `boutique.html` : grille générique 40 EUR et 10 EUR, sans achat direct. Ne pas traiter les tarifs génériques comme des tarifs Stripe vérifiés des autres œuvres.
- `originaux-1.jpg` : aperçu public déjà présent, référencé dans ces trois pages, dans un dépôt public. Ce fichier n'est pas automatiquement le master à livrer.
- Les autres œuvres et les offres physiques restent hors périmètre.

### Stripe, lecture de l'environnement réel
| Offre | Prix EUR | Payment Link | Price | Product | Statut |
|---|---:|---|---|---|---|
| CONSTITUTION- Poster numérique | 12,99 | plink_1TZ7f8BhFbcQiD01ObhFuzp5 | price_1TZ7f1BhFbcQiD015FkmqHt3 | prod_UYE7JcT5GFROsM | inactif |
| CONSTITUTION- print numeroté signé | 39,99 | plink_1TZ7XnBhFbcQiD019giscGki | price_1TZ7XVBhFbcQiD01K8HFFdqz | prod_UYDzbkvrSfgJS4 | inactif |

Les deux liens utilisent une confirmation hébergée Stripe et Stripe Tax activé ; aucun retour vers le site n'est configuré. Conditions de consentement non configurées sur ces liens. Ne pas modifier ces paramètres en recette. Vérifier la situation fiscale et les conditions du contenu numérique avant ouverture.

## Reprise du mécanisme FLUX
Références : `flux/marketplace/DEPLOY.md`, `flux/marketplace/server.py`, `flux/marketplace/test_http.py` (commit c1c26c71fb578173e5a65c5ebe5d32c7f95753c1), `flux/marketplace/vercel/README.md`, `flux/marketplace/vercel/stripe_test_reader_v16.mjs`.
Le principe existant est le retour direct avec CHECKOUT_SESSION_ID, vérification serveur de l'offre, paiement et révocation, puis déverrouillage local sans envoi du fichier par e-mail. Les composants FLUX de test ne constituent pas une livraison CariCkat opérationnelle. Réutiliser la logique et les tests, pas les données, comptes, secrets ou processus d'usine FLUX.
Vercel est le serveur d'exécution prévu. Des variables de livraison et Blob existent en environnement Preview ; ne pas en présumer la valeur, disponibilité en production ou autorisation de réemploi. Aucun nouveau fournisseur payant.

## Contrat de livraison CariCkat
1. Aperçu raster basse résolution filigrané SPECIMEN pour la seule offre numérique Constitution dans Source. L'original artistique et les autres œuvres ne sont pas altérés. Ne pas s'appuyer sur un simple overlay CSS comme protection. Si l'aperçu historique expose le master, ne pas prétendre pouvoir révoquer les copies déjà distribuées. Identifier le véritable master avant de protéger/servir ce dernier.
2. Conserver les liens Stripe existants ; le lien numérique ne devient actif qu'après recette et validation commerciale. Le prix de la fiche spécifique est 1299 centimes EUR.
3. Retour Stripe vers l'offre Source ou page de livraison liée à celle-ci via session_id={CHECKOUT_SESSION_ID}. Le navigateur ne décide jamais du droit de téléchargement. Contrôle serveur du compte/mode, Checkout Session complète et payée, Payment Link et Price exacts, quantité 1, total EUR exact, PaymentIntent et Charge réussis, non remboursés ni contestés. En cas d'incertitude refuser.
4. Jeton de session ou cookie sécurisé, HttpOnly/SameSite, de durée limitée ; refuser les accès directs, les sessions étrangères et les fichiers arbitraires. Pas de clé, de master ni d'URL de stockage privé dans le dépôt public. Contrôler empreinte SHA-256, taille, type de fichier ; servir en téléchargement avec no-store. Revalidation des remboursements avant téléchargement. Prévoir reprise de commande et support sans exposer l'identité client.
5. Tests sandbox séparés des identifiants live, avec fixture non commerciale ; test de paiement validé, impayé, offre étrangère, montant/devise incorrects, téléchargement direct, remboursement, indisponibilité du stockage et parcours mobile. Le webhook authentifié et idempotent est à examiner pour les paiements asynchrones et la reprise.
6. Publication sur main et modification du retour Stripe uniquement après validation de la recette ; activation commerciale distincte, sans toucher aux offres physiques ou à FLUX.

## Restes / blocages
- Le fichier commercial HD et son empreinte/version ne sont pas identifiés.
- La présence de secrets Stripe dédiés à CariCkat et du stockage privé autorisé n'est pas établie.
- Le mécanisme graphique GitHub a un premier job annulé au checkout ; sa recette reste à effectuer, aucun spécimen validé.
- Aucun paiement réel ni livraison réelle réalisée. Ne pas afficher un statut disponible ou une promesse de téléchargement immédiat tant que la recette n'est pas faite.
