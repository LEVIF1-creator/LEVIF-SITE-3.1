# FLUX — transport authentifié de fichiers volumineux (recette locale V16)

Le format FLUXENC1 est conservé : mêmes champs d'identité SKU/version/SHA, même dérivation HKDF-SHA-256, AES-256-GCM et tag. V12 bufferisé reste intact. Cette brique locale ne crée aucun serveur public et ne modifie aucun paiement.

**Limite de recette : 64 MiB plaintext**, pour borner disque et durée. Ce n'est pas une limite contractuelle de GitHub. Un téléchargement Vercel non streamé est limité à 4,5 MB ; une réponse streamée peut être plus grande mais sa durée, son disque temporaire et son coût restent bornés. Le code n'a pas été déployé ni testé sur Vercel.

- Chiffrement depuis un fichier dont l'empreinte attendue est fournie ; le flux source est relu, haché et sa taille vérifiée ; toute divergence rejette l'archive.
- Le tag GCM et SHA plaintext sont vérifiés entièrement dans un répertoire temporaire privé avant que l'appelant puisse fournir un octet clair. Aucune sortie dans le checkout. L'appelant doit éliminer le fichier temporaire au succès ou à l'abandon.
- L'appelant doit authentifier et vérifier l'achat via Stripe côté serveur, version exacte, droits et révocations, avant de télécharger le ciphertext ou d'appeler le déchiffreur. Le test HTTP est local et son jeton est fictif ; aucun paiement Stripe exécuté.
- Avant déploiement : adaptateurs réels GitHub/Stripe, identité utilisateur, consentement et preuve, contrôle de taille/empreinte distants, délai/annulation, quota/concurrence, nettoyage après crash serveur, séparation des clés, stockage commercial compatible contrat. Jamais de clé ni ZIP brut publié. Ne pas élargir le lot automatique V15 avant cette recette.

Tests: `node --test flux/marketplace/vercel/test_verified_transport_v16.mjs` (Node 24 local, ZIP synthétique valide de 6 MiB ; compatibilité V12, corruption, mauvaise identité/clé, troncature, sortie HTTP locale, aucune livraison sans droit simulé).

## Raccord local V10/V11, Release et sandbox
Le nouveau chemin test `prepareEncryptedWithTestSession` utilise la session
vérifiée de V11, le droit de commande V10 et l'archive authentifiée V16. Le
lecteur Stripe sandbox impose une clé test, GET uniquement, vérifie la session
et le paiement canonique et refuse litiges, remboursements même partiels,
captures/identité ou montants incompatibles. Contrôle du paiement avant et
après l'IO. Aucun endpoint public. Le registre de Release et les adapters
restent côté serveur. Lecture HTTPS avec taille/SHA, redirection à hôtes
bornés. Lots de publication simulation par défaut, revue exigée, snapshot
ciphertext privé authentifié, reprise idempotente et limites par lot. Aucun
upload réel. La vérification KDP, juridique, compte Stripe et hébergeur
restent indépendantes.

La recette complète Node utilise une archive historique déjà présente dans
le dépôt (Horizon Stock, 5726 octets, SHA256 f97c4500979eb516345d19ebcd77e7c6fd92778e20acca011a2e94edc65ebc68),
sans recopier un ZIP commercial dans l'historique. 28 tests locaux : le
compte/SQL/HTTP/Stripe et écriture Release sont simulés. Pour la recette :
`node --test flux/marketplace/vercel/test_verified_transport_v16.mjs flux/marketplace/vercel/test_encrypted_existing_order.mjs flux/marketplace/vercel/test_release_transport_v16.mjs flux/marketplace/vercel/test_publish_encrypted_batch.mjs flux/marketplace/vercel/test_stripe_test_reader_v16.mjs`.
Ne pas annoncer une recette Stripe sandbox réelle, un upload, un test PC ou
une vente à partir de ces tests.
