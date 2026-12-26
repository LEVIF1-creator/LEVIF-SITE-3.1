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

## Basculement contrôlé
Le script install-isolated-runner.ps1 sans argument vérifie seulement le clone. Avec -Activate, il exige que la tâche principale soit Ready, que le watchdog soit Disabled et que le verrou soit libre. Il conserve le lanceur original et modifie uniquement l'action de la tâche existante. Réactiver le watchdog et démarrer la tâche après le basculement. Pour revenir en arrière, rétablir l'action vers run-factory.ps1 lors d'un arrêt contrôlé. Ne jamais lancer deux moteurs.
Le lanceur isolé actualise runner-status.json toutes les 15 secondes et signale une absence de progression de 90 minutes, sans tuer un traitement potentiellement légitime. Les sous-processus de fabrication conservent leurs délais existants. Un blocage réel doit encore être diagnostiqué; aucun arrêt forcé automatique.
Le raccourci historique peut continuer à lire les mêmes données mais reste lié à l'ancien checkout. Sa migration est distincte.

La détection distingue désormais la durée de l'étape et l'âge de la dernière progression observée dans la conception ou la fabrication. Les rapports secondaires doivent correspondre au PID et à l'étape en cours. Un signal de blocage reste une suspicion, jamais une autorisation de tuer le moteur.

Une synchronisation qui ne change pas l'arbre Git `flux/` conserve la révision active (`unchanged`). Les changements des autres sites ne déclenchent donc pas de mise à jour du runtime. La récupération de métadonnées Git du dépôt commun reste possible. L'ancien lanceur Windows doit toujours être migré lors d'un arrêt contrôlé ; une fusion GitHub seule ne modifie pas une tâche déjà installée.
