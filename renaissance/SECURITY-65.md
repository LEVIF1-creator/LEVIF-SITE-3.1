# RENAISSANCE 65 — Sécurité

## Constats vérifiés
- commande.html contient une URL de webhook Make côté navigateur. Ne pas reproduire cette URL dans les rapports.
- commande.html et contact.html chargent chacun un script externe.
- admin-preview.html et finance-preview.html ont noindex, sans stockage navigateur détecté. Noindex ne protège pas les accès.
- Aucun fichier .env ou fichier explicitement nommé secret/credential dans les chemins de l'arbre inspecté ; ce contrôle ne constitue pas une recherche exhaustive de secrets.

## Conditions de mise en production
1. Remplacer l'appel direct Make par un endpoint serveur de même origine ; conserver le webhook dans une variable serveur, valider le schéma et les tailles, limiter les requêtes et gérer les doublons. Faire tourner l'ancienne URL après migration et recette.
2. Héberger l'administration séparément, derrière authentification et autorisation serveur. Exclure les données, journaux et bases privées du dépôt et du répertoire publié.
3. Vérifier les dépendances externes et les politiques CSP, Referrer-Policy et Permissions-Policy sur l'hébergeur réel avant activation.
4. Définir les informations de confidentialité, durées de conservation et modalités d'exercice des droits selon les traitements réels.

Aucun webhook appelé, aucun secret renouvelé, aucune configuration de production modifiée. Ne pas fusionner les prototypes administratifs dans un déploiement public opérationnel sans revue.
