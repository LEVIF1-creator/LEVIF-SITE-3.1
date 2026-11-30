# Socle administratif

Moteur de chiffrage interne en centimes, marge sur prix de vente, TVA configurable sans présumer du régime fiscal, acompte et solde. Tests Node fournis, non exécutés à ce stade.

Modèle cible : organisation, utilisateur, client, prospect, prestation, projet, devis versionné, acceptation, acompte, facture, avoir, paiement, temps, dépenses, documents et journal d'audit. Séparer coûts internes et documents commerciaux. Numérotation des factures et mentions légales à valider selon statut et régime fiscal. Aucun document fiscal émis par le prototype.

Backend privé obligatoire : authentification, contrôle des droits côté serveur, sauvegardes, chiffrement en transit, politique de conservation et journalisation. Ne jamais placer de données clients ni de secrets dans GitHub ou le site statique. Raccordement prospection via import validé et identifiants idempotents ; aucun appel Make pendant le développement. Aucun paiement réel. Prochaine étape : interface locale de simulation puis choix du backend et tests d'intégration.
