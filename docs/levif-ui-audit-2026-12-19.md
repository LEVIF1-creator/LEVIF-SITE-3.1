# LEVIF — audit de finition du 19 décembre 2026

Périmètre : 36 pages publiques principales (portail, 14 CariCkat, BÉB, YOSSY, 15 FLUX, 3 collections YOSSY et catalogue historique). Les milliers de fiches et prototypes générés ne sont pas individuellement qualifiés par cet audit.

## Constats et corrections
- Navigation mobile FLUX : bouton de menu sous le logo, cibles tactiles et gestion du focus; guide compact.
- CariCkat : navigation horizontale lisible, chargement différé de 41 images hors première image principale et décodage asynchrone; sources, liens, dessins et prix inchangés.
- Transition : budget de cellules réduit sur mobile, phase de jonction binaire/encre, contrôle de mouvement réduit, ajout des routes industrielle et téléchargements.
- Accessibilité : lien d'accès au contenu sur les pages équipées du moteur, contrôle clavier, YOSSY vidéo suspendue quand les effets sont désactivés ou l'onglet masqué.
- Sitemap : 35 URL, orthographe YOSSY et adresse canonique FLUX.
- Aucun changement des fichiers de paiement, des archives, des images originales, des produits ni des tarifs. Les liens commerciaux des pages auditées ont été conservés.

## Anomalies non corrigées
Les fichiers racine galerie-4.jpg, galerie-5.jpg, apropos-1.jpg, apropos-2.jpg, apropos-3.jpg, logo-caricature.jpg et logo-heros.jpg sont référencés mais absents de l'inventaire GitHub; la recherche par chemin dans l'historique ne retourne aucun commit. Ne pas substituer d'autres œuvres sans validation de l'artiste.
Les fiches FLUX générées individuellement ne sont pas toutes raccordées au moteur; leur intégration doit passer par les générateurs, sans réécriture massive de fichiers.
Le contrôle du domaine public direct n'est pas accessible depuis l'environnement de travail. Le statut Vercel est vérifié séparément.
Les tests de navigation sont locaux, sans requêtes externes, sans API et sans transaction. Ils ne constituent pas une mesure Lighthouse ni une validation visuelle exhaustive.

## Tests reproductibles
- python scripts/levif_ui_static.py
- python scripts/levif_ui_browser.py (Playwright et Chrome nécessaires)
- Workflow LEVIF public UI regression, lecture seule.
