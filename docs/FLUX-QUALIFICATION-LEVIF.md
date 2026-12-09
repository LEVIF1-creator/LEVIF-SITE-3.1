# LEVIF PRODUCTION — Protocole de qualification FLUX v1
Applicable à FLUX historique et FLUX Métiers, indépendamment de la cadence d'arrivée. Une fiche ou un test fictif ne constitue pas un produit vendable.
## Passes obligatoires, par SKU et par version
0. Inventaire : source, propriétaire, licence, version, empreinte SHA-256, métier, besoin, dépendances, doublons.
1. Valeur métier : démontrer un workflow complet avec entrées réelles représentatives anonymisées, résultats exploitables, actions utiles et limites. Regrouper les micro-contrôles redondants plutôt que vendre artificiellement des variantes.
2. Ingénierie : validation des entrées, erreurs explicites, idempotence, reprise, logs sans secrets, configuration, sauvegarde, mode simulation, autorisations minimales.
3. Python : environnement propre, dépendances verrouillées, installation et lancement Windows, tests unitaires/intégration/échec, désinstallation. Linux/macOS uniquement si vérifiés.
4. Make : blueprint réellement importable, connexions documentées, exécution contrôlée sur compte test, erreurs, retries, anti-doublons, coût par exécution. Un script local n'est pas un blueprint validé.
5. Sécurité et conformité : secrets hors code, données minimisées, licences, aucune action sensible autonome sans garde-fou, revue des activités réglementées.
6. UX : parcours débutant, exemples, messages d'erreur, guide illustré, configuration accessible, identité LEVIF cohérente.
7. Performance : mesurer durée, volume, mémoire et coût; seuils adaptés au métier et résultats consignés; pas de promesses non mesurées.
8. Packaging : ZIP versionné, README FR, licence, changelog, configuration exemple, tests, données fictives, manifeste et empreinte. Aucun secret.
9. Commerce : fiche fidèle aux fonctionnalités, prix justifié, SKU stable, conditions, fiscalité vérifiée, annonce Stripe sans doublon. Paiement fermé tant que livraison non validée.
10. Livraison : paiement test, webhook signé côté serveur, événement idempotent, lien privé expirant, contrôle des droits, facture, remboursement et support testés.
11. Recette indépendante : preuves horodatées, version et environnement, résultats attendus/obtenus, défauts résolus, validation de non-régression.
## États
REFERENCE → SOURCE_VERIFIEE → AMELIOREE → TESTEE_NATIVE → PACKAGEE → LIVRAISON_TESTEE → VENDABLE.
BLOQUE à toute étape si preuve absente ou test critique échoué. Statuts distincts Python/Make. Aucune certification par héritage d'un autre SKU. VENDABLE exige toutes les passes et preuve de fiscalité applicable. Les paiements restent fermés par défaut.
## Registre
Chaque SKU : id, métier, variante, version, source, hash, état, preuves par passe, défauts, prix, stripe_product_id, stripe_price_id, stripe_link_id, package privé, date et responsable de revue. Pas de secrets ni de données clients dans Git.
## Priorité
Un premier workflow complet de bout en bout, puis lots homogènes avec tests automatisés et revue métier. Ne pas modifier les lots entrants de Francis sans vérifier leur version. Ne jamais annoncer une quantité de produits vendables à partir du nombre de fiches.
