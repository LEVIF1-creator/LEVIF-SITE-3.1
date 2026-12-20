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