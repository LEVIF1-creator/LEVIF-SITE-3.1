# Audit 53

Arbre Git récursif non tronqué : 220 entrées. 622 occurrences locales détectées dans 19 pages racine (dont sauvegarde legacy), 23 dans les autres pages inspectées. Analyse statique des attributs href/src, hors références dynamiques et CSS. Aucun fragment absent détecté dans le premier lot. 212 occurrences externes exclues du premier lot, non testées.

## Médias absents
- a-propos.html : apropos-1.jpg, apropos-2.jpg, apropos-3.jpg
- caricatures.html : logo-caricature.jpg
- galerie.html : galerie-4.jpg, galerie-5.jpg
- heros.html : logo-heros.jpg

Le signalement boutond est un faux positif du premier parseur : l'attribut src est entre guillemets doubles et contient une apostrophe ; le fichier boutond'aceuill-beb.png existe dans l'arbre. Aucun changement de cette référence nécessaire.

Ne pas substituer des œuvres sans validation. Présence Git ne garantit ni décodage ni disponibilité HTTP. Les liens externes, URL CSS, références dynamiques et fragments du deuxième lot restent à vérifier. Aucun déploiement.
