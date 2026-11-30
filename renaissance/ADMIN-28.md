# Qualification administrative

Module local lead-import.mjs : validation des identifiants, branche et statut A_VALIDER, déduplication par couple source/identifiant, rejet indexé. Seuls les champs autorisés sont retournés. Aucun stockage, envoi ni connexion Make. Les identifiants doivent être opaques, sans données personnelles. Le registre persistant et la validation humaine restent à implémenter côté privé.

Tests exécutés sur données fictives : {"accepted":true,"rejected":true,"privacy":true,"existing":true}

Le calculateur admin-core.mjs reste un outil de simulation, non un générateur de devis ou factures légales.