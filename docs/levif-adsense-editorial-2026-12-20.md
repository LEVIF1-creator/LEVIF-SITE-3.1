# LEVIF — traitement du refus AdSense : contenu à faible valeur informative
## Sources officielles
- https://support.google.com/adsense/answer/81904 : contenu original, navigation, éviter les pages générées ou inachevées pour les annonces.
- https://support.google.com/adsense/answer/7299563 : utilité, expérience, originalité.
- https://support.google.com/adsense/answer/10502938 : inventaire publicitaire, contenu pauvre ou en construction, propriété intellectuelle, confidentialité.
- https://support.google.com/adsense/answer/48182 : règles du programme.
## Observations avant correction
- Le portail était principalement un choix de deux liens. Les univers ont des pages éditoriales et commerciales, mais YOSSY et BÉB décrivent aussi des projets en construction.
- Le catalogue TITAN affiche des milliers de liens de qualification. Trois fiches contrôlées (unpaid_total, median_wait, refund_reconcile) comportent déjà noindex et un statut interne ; elles ne sont pas des offres commercialisables. L'index de qualification ne doit pas être promu comme contenu éditorial.
- Sept images artistiques historiques sont manquantes selon l'audit précédent ; attendre les originaux de l'artiste.
- Le chargeur AdSense et ads.txt sont présents ; cela ne prouve ni l'approbation du compte ni la diffusion.
## Livraison
Quatre guides originaux, reliés aux pages d'accueil, une page de présentation LEVIF, sitemap mis à jour. Exemples fictifs clairement signalés, aucun résultat client inventé. Aucune modification de prix, de paiement, de produit ou de fichier artistique. Les guides sont initialement sans chargeur publicitaire supplémentaire ; l'intégration existante est conservée.
## Contrôle industriel
Le workflow inventorie tous les HTML suivis, y compris les archives et fiches générées. Il mesure les textes courts (seuil interne, pas une règle Google), doublons exacts, titres, canonicals, noindex, marqueurs de qualification, liens et images manquants et pages avec chargeur AdSense à revoir. Les résultats distinguent les anomalies historiques des tests bloquants de la nouvelle livraison. Aucun clic, impression artificielle ni appel au réseau publicitaire.
## Avant réexamen
Analyser les résultats du rapport et traiter les pages réellement publiques ; confirmer les mentions légales et la politique de confidentialité à partir des informations réelles de l'éditeur, les droits sur les médias et les liens ; vérifier la CMP certifiée Google et les exclusions de pages pauvres, de contact, de compte ou en construction dans AdSense. Vérifier la diffusion et les impressions seulement après approbation. Aucun réexamen demandé, aucune garantie d'acceptation. Le compte Google et Search Console ne sont pas contrôlés par ce workflow.

## Résultats du premier inventaire (run 50624352109)
4 974 HTML suivis ; 577 textes courts potentiellement indexables, 30 groupes de titres identiques, 7 images manquantes, aucun lien local manquant détecté par le contrôle statique. Les 4 135 HTML TITAN et les 180 HTML web-library sont des inventaires et prototypes, pas des articles éditoriaux. Le prototype TITAN complément 01-01 ne contient qu'un titre, une phrase et un lien. La configuration Vercel applique noindex, follow à ces deux répertoires techniques, sans bloquer leur accès, supprimer de fiche, modifier le catalogue ni empêcher le contrôle Google. Cela n'est pas une garantie d'acceptation AdSense ; l'enrichissement des fiches commercialisables et leur promotion vers des URL éditoriales restent nécessaires. Le rapport suivant distingue les directives HTML et les en-têtes configurés.
## Seconde passe
Le run 50624465808 a confirmé 9 pages courtes indexables (contre 577), aucun groupe de doublons exacts de titres ou textes signalé, et 7 images manquantes. La page portail comporte désormais une orientation éditoriale visible, les quatre démonstrations YOSSY une méthode spécifique de préparation des contenus et des métadonnées, et le suivi industriel FLUX une explication de la lecture des compteurs. Les cinq routes techniques génériques (commande, produit dynamique, inventaire web, cockpit et catalogue de planification) reçoivent noindex, follow ; leur fonctionnement, leurs liens et leurs scripts sont conservés. Les pages d'offres et fiches métiers ne sont pas déclassées. 
## Points bloquants à confirmer avant réexamen
- Sept images originales attendues de l'artiste ; aucune substitution.
- Informations légales réelles de l'éditeur (identité professionnelle, coordonnées publiables, immatriculation applicable, hébergeur et conditions de vente) à vérifier avant publication. Ne pas inventer d'identifiant ou d'adresse.
- Dans AdSense, vérifier la CMP certifiée et son message européen, les choix de consentement et les exclusions des pages non éditoriales. Le code public ne permet pas de confirmer l'état du compte ni les paramètres de diffusion automatique. 
- Les pages courtes restantes sont imprimées dans les journaux et conservées dans le rapport JSON. Un seuil de mots n'est pas un critère d'acceptation Google ; évaluer l'utilité réelle.
Aucun réexamen demandé, aucun changement de paiement, de code AdSense ou de produit.

## Troisième contrôle
Le run 50631885721 sur 74b8525 confirme zéro page courte indexable signalée, zéro doublon exact et zéro page avec chargeur AdSense signalée par les heuristiques. Sept images manquantes demeurent. Le test navigateur historique attendait cinq portraits au premier plan, alors que la refonte demandée les a déplacés dans le fond. Le test est aligné sur le dessin original du carnet, sa visionneuse, son intégrité visuelle, le clavier et les trois tailles d'écran ; aucune modification de l'interface ni des œuvres. Les mentions légales et le consentement certifié restent à vérifier avec les données réelles et le compte Google. Aucun réexamen demandé.
