# RENAISSANCE 70 — Porte de mise en production

Décision : NO-GO pour le déploiement des nouveaux composants de sécurité.
Sept fichiers de référence retrouvés sur renaissance. Bilan historique : 11 contrôles passerelle simulés, 10 autorisation, 6 conservation, tous réussis. Pas de nouvelle exécution native.

## Critères bloquants
- [ ] Identifier l'hébergement serveur et son runtime ; exclure les modules privés de la racine publique.
- [ ] Exécuter node --test renaissance/gateway-core.test.mjs sur Node compatible.
- [ ] Configurer un limiteur distribué, protection anti-abus, idempotence persistante et identité réseau fiable.
- [ ] Tester le contrat Make avec données fictives et endpoint de recette.
- [ ] Configurer authentification réelle, MFA, sessions révocables et contrôle des objets administratifs.
- [ ] Valider le registre des traitements, mentions, durées et procédures.
- [ ] Tester navigateur, erreurs, délais, double soumission et retour arrière.
- [ ] Migrer le formulaire vers la passerelle, renouveler le webhook exposé après recette et vérifier la réception.
- [ ] Autorisation explicite de déploiement.

## Retour arrière
Conserver une version publique connue fonctionnelle. Ne jamais restaurer une URL webhook compromise ; utiliser un endpoint serveur de secours ou suspendre temporairement le formulaire avec un contact alternatif validé. Ne pas journaliser les corps de requête ni les secrets.

Aucun changement de production, aucun appel Make, aucune donnée réelle. Le chantier de conception est documenté ; la recette opérationnelle demeure ouverte.
