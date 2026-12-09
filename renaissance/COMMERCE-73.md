# Architecture FLUX à grande échelle

Objectif annoncé : 20 000 produits supplémentaires, 500 métiers, potentiellement 60 000 variantes. Les données réelles ne sont pas encore importées.

Catalogue canonique : identifiant stable produit, métiers multiples, catégorie, version, livrables, licence, statut, variantes, prix final validé, identifiant Stripe, preuve de recette. Index par métier, recherche paginée et fiches générées depuis les données ; ne pas charger tout le catalogue dans chaque page. Paiement : résolution serveur du prix par identifiant de variante, contrôle de disponibilité, session Stripe, confirmation par webhook signé, livraison idempotente et lien temporaire. Aucun prix transmis par le navigateur ne fait autorité. Les neuf outils existants restent distincts jusqu'à dédoublonnage.

Test synthétique de capacité de l'index en mémoire (pas un benchmark navigateur ou serveur) : {"syntheticProducts":20000,"trades":500,"all40":true,"draftBlocked":true,"duplicateBlocked":true}

Aucun produit réel importé, aucun paiement créé. La fonction checkoutReady est un filtre préparatoire, pas une preuve de sécurité ou de disponibilité.