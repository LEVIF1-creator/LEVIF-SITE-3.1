# Stockage administratif privé

Le schéma SQL est public mais ne contient aucune donnée. La base réelle doit être créée hors du dépôt et hors du répertoire servi par le site, sous un compte local dédié. SQLite ne chiffre pas les données par défaut : prévoir chiffrement du volume, permissions restrictives, sauvegardes chiffrées et test de restauration. Ne jamais exposer SQLite via HTTP.

Le registre financier est append-only au niveau des opérations ordinaires SQL ; ce n'est pas une garantie d'inaltérabilité légale. Le service privé devra contrôler les totaux, les transitions, les transactions atomiques et l'autorisation des utilisateurs. Les coordonnées, documents fiscaux et règles de conservation restent à concevoir. Aucun secret ni fichier de base dans GitHub.

Validation restante : exécuter le schéma avec SQLite, tester les contraintes et la restauration. Aucun stockage réel créé.