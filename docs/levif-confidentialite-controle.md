# LEVIF — contrôle de confidentialité avant réexamen AdSense
Document de travail technique, pas une politique de confidentialité publique validée.
## Constat vérifié dans le dépôt
- Le chargeur AdSense est conservé et ads.txt est présent. Les réglages du compte, la diffusion, le message européen et les partenaires publicitaires ne sont pas déductibles du HTML.
- Le contact central utilise atelier@levif-art.fr et prépare un courriel dans la messagerie de l'utilisateur.
- Le compteur CariCkat (trace.js et api/trace.js) utilise localStorage pour mémoriser un identifiant pseudonyme et un clic, et transmet au serveur le chemin, le user-agent et, lors du clic, l'identifiant. Le serveur relaie ces informations à Make. Le scénario Make, les destinataires ultérieurs, les durées de conservation et la base légale restent à vérifier. Ne pas qualifier ce compteur d'anonyme ni d'exempt de consentement sans analyse. Aucun appel de test au webhook ni consommation de crédits Make.
- L'hébergement est déployé via Vercel ; vérifier l'identité contractuelle de l'hébergeur et le rôle du prestataire de domaine.
- Aucun fichier de mentions légales, confidentialité ou CGV identifié par nom dans l'arborescence Git suivie. Cela ne démontre pas l'absence de toute mention dans les pages.
## Actions compte Google (propriétaire)
1. AdSense > Confidentialité et messages > Réglementations européennes. Vérifier si un message est publié pour levif-art.fr ; utiliser la CMP Google certifiée ou une CMP certifiée compatible TCF. Pas de bannière maison présentée comme certifiée.
2. Prévoir accepter, refuser et gérer les options, et un accès permanent à la révocation. Identifier les fournisseurs publicitaires réellement sélectionnés. Vérifier le comportement avant choix et après refus ; ne pas déclencher artificiellement d'impressions ni cliquer sur les annonces.
3. Dans Annonces > Par site, vérifier les exclusions des pages techniques, compte, commande, contact, redirections et pages en construction, et préserver le portail principal. Noindex ne constitue pas une exclusion publicitaire.
4. Avant réexamen, publier des mentions légales et une politique de confidentialité validées, puis vérifier leur accessibilité depuis les univers et renseigner l'URL de confidentialité dans le message Google.
## Informations à confirmer avec l'éditeur
Identité légale et statut réels, adresse professionnelle publiable, immatriculation applicable, responsable de publication, hébergeur et coordonnées, destinataires et sous-traitants, bases légales et durées de conservation par traitement, transferts éventuels, modalités d'exercice des droits et réclamation CNIL. Pour les ventes, vérifier séparément les conditions applicables. Ne pas inventer ni publier de données privées.
## Références officielles
- https://support.google.com/adsense/answer/13554116 (CMP certifiée)
- https://support.google.com/adsense/answer/11546682 (consentement, révocation, destinataires)
- https://support.google.com/adsense/answer/9804260 (intégration TCF)
- https://policies.google.com/technologies/partner-sites?hl=fr (utilisation des données par Google)
Aucun réexamen, aucun changement de compte, aucun changement de paiement, aucune modification du compteur existant. Cette liste ne vaut pas validation juridique.
