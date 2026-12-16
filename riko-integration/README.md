# RIKO Brain — intégration YOSSY

Statut : préparation, usine non connectée.

Le hublot RIKO existant doit ouvrir le cockpit authentifié. Le dépôt public ne contient que l'interface et les contrats publics. Le moteur, les stratégies et les données restent dans un dépôt privé distinct. Ne jamais publier les secrets MT5, Telegram, tokens, fichiers .env, journaux privés ou historiques de compte.

Migration : inventorier les fichiers locaux et leurs versions, sauvegarder, scanner les secrets, importer le code existant dans le dépôt privé, vérifier les tests et la reprise Windows. Ne pas reconstruire les composants existants sans audit.

Connexion : agent local sortant via TLS, authentification serveur, autorisations par rôle, télémétrie horodatée, lecture seule initialement. Aucun ordre réel ni commande de trading depuis le site. Les données absentes doivent être affichées comme indisponibles, jamais simulées.

Avant publication : identifier le hublot existant, préserver les animations et les autres branches YOSSY, tester l'authentification et la déconnexion, vérifier le déploiement. Aucun changement de main avant validation.
