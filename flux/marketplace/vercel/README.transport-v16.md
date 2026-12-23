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

## Adaptateur Releases V16 et recette HTTP V17

`github_release_remote_v16.mjs` lie le transport à un dépôt et à une Release existante, publique et mutable. L'écriture est désactivée par défaut. Il ne crée ni Release ni version publique, ne remplace jamais un asset, valide l'URL de téléversement retournée par GitHub et limite la liste à 1 000 objets. Le jeton dédié doit avoir uniquement l'accès au dépôt voulu et le droit Contents:write. Le nom/ID/état/taille/digest/type MIME sont revérifiés après écriture; un résultat incertain impose une nouvelle lecture avant toute reprise. Le byte stream de téléchargement est vérifié indépendamment avant déchiffrement. Référence : https://docs.github.com/en/rest/releases/assets?apiVersion=2022-11-28.

`local_download_http_v17.mjs` raccorde le compte V11 et la commande V10 au transport, sur loopback uniquement et en mode test explicite, sans route `api/` publique. L'identité provient d'une session authentifiée; seul l'identifiant de commande test est accepté dans le corps. Refus sans enregistrement de consentement fourni par un adaptateur serveur de confiance, recontrôle de l'expiration/session et du paiement après IO, transmission du ZIP vérifié et nettoyage après succès ou interruption. Aucun cookie/session, secret, commande ou adresse dans les traces. À ce stade PostgreSQL et Stripe sandbox réels restent distincts de cette simulation. Les tests de nettoyage isolent leurs répertoires temporaires.

Vercel Hobby reste non commercial (https://vercel.com/legal/terms) ; le plan d'hébergement et le stockage à l'échelle doivent être validés avant ouverture. Aucun nouveau fournisseur, service facturable, transfert de ZIP clair, activation Stripe, ni changement sur le PC n'est réalisé par cette branche.

`consent_v17.sql` isole durablement les preuves des commandes de test existantes. `consent_v17.mjs` vérifie, via deux adaptateurs de preuve serveur distincts, l'acceptation explicite, l'accord d'exécution immédiate, la reconnaissance de la perte du droit de rétractation et la confirmation durable. Identité, politique versionnée et empreinte, horodatage, expiration et révocation sont liés à la commande. Aucune case du navigateur ne constitue une preuve à elle seule. Le stockage des justificatifs, la remise réelle de la confirmation et la validation juridique restent nécessaires ; ces tests ne remplacent pas les obligations commerciales. La CI PostgreSQL utilise un schéma jetable distinct, aucun compte ni message réel.

`release_registry_v17.sql` / `release_registry_v17.mjs` mettent les identités GitHub chiffrées en relation avec les versions qualifiées de la base test existante. Aucune activation d'offre. Les preuves doivent venir d'une lecture distante indépendante des octets encryptés. Une association immuable refuse un remplacement ; la mise hors qualification de la version révoque le lookup. La table de test ne constitue pas un registre commercial de production.

La préparation locale V13/V14 conserve le format et la recette historique ≤4 Mio et ajoute un transport borné jusqu'à 64 Mio en streaming pour les fichiers plus grands. Le bridge V15 est testé sur un ZIP synthétique de plus de 5 Mio, y compris reprise. Les objets et reçus sont installés atomiquement sans écrasement ; les copies de travail restent dans des répertoires temporaires privés. La limite 64 Mio est une protection locale, pas une garantie de Vercel ni le maximum des offres. Un crash brutal nécessite encore de contrôler et purger les anciens répertoires temporaires privés sans supprimer les objets réels.

Pour le PC Windows, `flux/factory/archive_key_windows.py` prépare une configuration DPAPI CurrentUser avec liaison au staging existant, vérification de toutes les archives locales et activation locale explicite. L'opérateur doit disposer de la clé 256 bits d'origine (ou une clé nouvelle pour une installation dont on a vérifié qu'elle n'a aucune archive), conservée séparément dans un coffre sécurisé. Le script ne génère ni remplace automatiquement une clé, et ne lit pas Git ni n'affiche de secrets. L'activation se fait sous le compte Windows propriétaire, après arrêt contrôlé de l'unique runner et son watchdog, jamais sur une usine en exécution. L'absence de fichiers locaux ne prouve pas l'absence d'archives distantes. La relecture du coffre externe doit être confirmée ; ne jamais communiquer la clé dans un chat ou un argument de commande. Le mode historique variable d'environnement reste disponible, mais ne convient pas à l'exploitation permanente. La CI teste DPAPI avec une clé fictive sur Windows ; le PC opérateur et la récupération après réinstallation restent à vérifier.

L'adaptateur Stripe de lecture test épingle une version API documentée `2025-03-31.basil`, surchargeable par la version effectivement validée dans le sandbox. À confirmer dans Workbench et en recette réelle ; aucun compte ni version de compte n'est modifié. Référence : https://docs.stripe.com/changelog/basil/2025-03-31/deprecate-subscription-current-period-start-and-end.

## Publication locale opt-in, sans vente

`publish_encrypted_cli_v16.mjs` réutilise le manifeste `commerce-staging/delivery-staging.json`, les revues privées `blob-release-reviews.json` et `blob-transfer-approvals.json` du dossier parent de staging. Les autorisations de l'ancien chemin privé ne suffisent pas à elles seules : l'opérateur doit désigner explicitement la destination GitHub chiffrée, uniquement après revue de confidentialité/propriété intellectuelle. Le CLI lit la clé existante et produit un registre local par identité, sans secret. Le mode normal est `node .../publish_encrypted_cli_v16.mjs <racine-privée>` : zéro réseau, zéro écriture de registre. Pour un futur upload autorisé, il faut en plus `--apply`, `FLUX_GITHUB_ENCRYPTED_RELEASE_ENABLED=true` et un jeton GitHub dédié avec les droits strictement nécessaires. Les métadonnées `FLUX_GITHUB_RELEASE_OWNER`, `FLUX_GITHUB_RELEASE_REPO`, `FLUX_GITHUB_RELEASE_ID` désignent une Release existante et autorisée. Les limites de lot ne sont pas un plafond de consommation du service. L'historique déjà enregistré n'est pas réaudité à chaque cycle ; le téléchargement vérifie à nouveau les octets et une revue distante périodique reste à faire.

Le cycle V15 appelle le préflight de publication avec `FLUX_GITHUB_RELEASE_PREVIEW=true` pour une recette hors réseau. Un futur appel automatique en écriture exige **également** `FLUX_GITHUB_RELEASE_AUTOMATION_ENABLED=true` et `FLUX_GITHUB_ENCRYPTED_RELEASE_ENABLED=true` ; ces drapeaux sont désactivés par défaut et ne doivent être activés qu'après une recette autorisée de la destination. Le jeton de catalogue, Stripe et autres secrets ne sont pas transmis à l'enfant Node. Le registre ne déclenche aucune publication commerciale de fiche, ni offre ni paiement. Les archives légitimes et les fichiers existants restent intacts. Le format de manifeste actuel est borné à 10 000 candidats dans un lot ; à grande échelle, le catalogue et les manifestes doivent être partitionnés, plutôt que dépasser les limites GitHub.

## Qualification et capacité du catalogue (V18, recette locale)

Les archives sont inspectées avant qualification, sans extraction ni
exécution : compatibilité des chemins Windows, collisions de casse/Unicode,
liens et fichiers spéciaux, CRC, SHA calculé sur le même fichier ouvert et
détection des remplacements. Le contrôle lexical des données inspecte aussi
les ZIP imbriqués dans des limites globales (10 000 membres, 100 Mo, deux
niveaux imbriqués). Une absence de résultat lexical ne constitue pas un
audit exhaustif de confidentialité, ni une licence. Les formats d'archive
imbriquée non pris en charge sont refusés.

La publication historique par GitHub Contents conserve les métadonnées
et les SHA existants, et ne modifie aucun droit d'achat. Elle s'arrête avant
900 000 octets UTF-8 : pas de PUT ni de perte d'ancien catalogue au-delà
de cette limite. Ce plafond protège la compatibilité avec la lecture
GitHub Contents; il ne représente pas une réduction de l'objectif industriel.
Il reste nécessaire de raccorder la publication qualifiée au catalogue
segmenté ou à l'API paginée existante; aucun million de références réelles
n'a été publié.

`catalogue_scale_v18.sql` ajoute des index de pagination par SKU/famille/
métier/gamme sur la table déjà prévue par `schema.sql`. Cette migration
n'est pas lancée automatiquement sur une base commerciale active. Le test
PostgreSQL crée 100 000 lignes **synthétiques** dans un schéma jetable et
vérifie la pagination, les filtres et le plan de lecture. Il n'est pas
remplacé par un test simulé si la base test est absente.

## Reprise et unicité du cycle V19
Le point d’entrée Python de TITAN utilise un verrou système exclusif par répertoire de données, sans suppression du fichier cycle.lock. Une seconde instance reçoit code 75 sans écrire de faux rapport de succès ; un processus terminé libère le verrou système. Le répertoire est local Windows/Linux. Le verrou protège les versions mises à jour seulement ; la migration depuis un ancien processus ou les synchronisations concurrentes des sources nécessitent encore un arrêt contrôlé. La validation Windows doit être exécutée en CI puis sur le PC. Les contrôles ZIP restent intégrés à factory.py, qui est déjà synchronisé par START.bat historique. Le raccord commercial nécessite le checkout complet ou isolé /flux, et non le téléchargement de quelques scripts historiques.

## Raccord reçu Release → registre de livraison test

`createTestReleaseRegistry({mode:'test',db,owner,repo}).registerReceipt(receipt)` accepte le reçu exact produit par `publish_encrypted_cli_v16.mjs` dans le registre privé, avec le tarif existant et `paymentEnabled:false`. Le SKU/version/SHA doit déjà être qualifié dans la base de test. L'adaptateur sans jeton relit l'appartenance de l'asset à la Release et ses métadonnées, puis télécharge et hache indépendamment le ciphertext avec le transport V16 avant l'inscription immuable. Rejouer le même reçu est idempotent; un prix incorrect, un autre dépôt, un asset différent ou corrompu est refusé. Ne jamais rendre le dossier de reçus privé public. Cette interface n'ouvre aucune route publique et n'active ni produit ni paiement; une véritable archive TITAN publiée et la base de recette dédiée restent nécessaires.
