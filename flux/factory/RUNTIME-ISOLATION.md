# FLUX TITAN — isolation du runtime Windows

Phase de préparation, sans migration automatique. Le dépôt LEVIF et TITAN-DATA restent intacts.
Le clone dédié utilise Git partial clone (blob:none) et sparse checkout non-cone /flux/.
Git peut encore récupérer les commits et arbres du dépôt commun; les fichiers CariCkat, YOSSY et BÉB ne sont pas matérialisés. Ce n'est pas un dépôt Git indépendant. Un serveur qui ignore le filtre peut transférer davantage d'objets.

Préparation, après validation et fusion, depuis le dépôt existant :
```powershell
py -3.12 flux/factory/runtime_isolation.py prepare D:\FLUX-TITAN-RUNTIME
py -3.12 flux/factory/runtime_isolation.py verify D:\FLUX-TITAN-RUNTIME
```

Ne pas lancer une seconde usine. Le clone n'est pas activé par ces commandes. Les tâches existantes, les archives, le jeton DPAPI et les raccourcis ne sont pas modifiés.
Le basculement du lanceur doit être testé séparément, avec arrêt contrôlé entre cycles et conservation du verrou existant. En cas d'échec de synchronisation réseau, sync retourne offline_cached uniquement si le checkout reste propre et identique; un conflit de fusion bloque la mise à jour. Aucun paiement, transfert de ZIP ou modification des autres univers.
