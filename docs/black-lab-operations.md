# YOSSY BLACK LAB — exploitation

- Vercel > projet levif-art > Settings > Environment Variables : ajouter YOSSY_BLACK_LAB_CODE (Production), phrase secrète aléatoire de 20 caractères minimum. Ne jamais la committer ni la transmettre dans les URL. Redéployer.
- Configurer une règle Vercel Firewall de limitation de débit sur POST /api/black-lab si disponible sur le plan. Sans règle externe, aucune limitation persistante n'est garantie.
- Vérifier sur /index-yossi.html : cinq clics rapides sur le logo, code erroné refusé, code valide accepté, fermeture puis réouverture de l'onglet, verrouillage manuel, expiration après 15 minutes, mobile et clavier.
- API : GET 405, POST non JSON 415, POST JSON sans secret configuré 503, mauvais code 403, bon code 200. Ne pas journaliser les codes.
- Le dépôt est public : aucun contenu confidentiel ne doit être ajouté aux sources, même dans une route API. Les descriptions sont publiques dans le dépôt. Le verrouillage actuel protège uniquement l'affichage normal du laboratoire.
- Aucun accès aux robots, comptes de trading ou ordres réels.
