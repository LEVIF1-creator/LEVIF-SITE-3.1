# FLUX TITAN FACTORY — LEVIF

Windows : cloner le dépôt complet, installer Python 3.11+, ouvrir flux/factory/START.bat. Le superviseur contrôle les ZIP toutes les cinq minutes et conserve son rapport dans %LOCALAPPDATA%/LEVIF/TITAN. Aucun paiement ni publication automatique. Les moteurs historiques restent indépendants jusqu'à qualification de leurs interfaces.

## FLUX TITAN - Factory : cockpit Windows
Le cycle progressif crée automatiquement un raccourci FLUX TITAN - Factory sur le bureau du compte Windows qui exécute l'usine. Il utilise pythonw.exe et le répertoire FLUX_TITAN_DATA réellement utilisé par ce cycle. Aucun second moteur, aucun démarrage/arrêt depuis le cockpit. Fermer la fenêtre ne ferme pas l'usine. Les rapports sont lus toutes les 10 secondes ; une donnée absente reste inconnue et la fraîcheur ne garantit pas la présence du processus. Les prototypes et archives restent locaux. Aucun accès aux jetons ou activation commerciale.

Si le raccourci n'apparaît pas, dans le dépôt réellement utilisé : py -3.12 flux/factory/factory_desktop.py --data "D:\LEVIF-SITE-3.1-main\TITAN-DATA" --install-shortcut (adapter le chemin au répertoire de données réel). Un raccourci existant n'est pas écrasé. Pour ouvrir directement, omettre --install-shortcut. Python Windows doit inclure Tkinter.

## Cockpit V2 : commandes locales
Le fichier factory-control.json dans TITAN-DATA est la configuration opérateur. Les commandes sont relues entre étapes ; les sous-modules et limites sont pris en compte au début de leur lot. Pause globale coopérative : le superviseur continue ses synchronisations, aucune tâche en cours n'est tuée. Reprendre conserve les sélections individuelles. Les réglages sont atomiques et une configuration invalide bloque les étapes jusqu'à correction. Ollama auto préserve le comportement précédent, on/off le surcharge pour FLUX seulement. Les tests de sécurité restent obligatoires. La publication ne concerne que les métadonnées éligibles, jamais les ZIP privés ou Stripe. Les rapports d'activité indiquent l'état rapporté, pas une preuve de processus vivant. Les vérifications humaines et le stockage commercial restent nécessaires.

Quatre workflows techniques supplémentaires : rapprochement de paiements CSV, calcul de cartons par ligne, préparation de lots par ordre de date (sans décision sanitaire), conflits de rendez-vous. Ils passent par les mêmes tests et la file de fabrication persistante. Le cockpit s'ouvre maximisé sous Windows, avec défilement horizontal des tableaux et sous-étape TITAN rapportée.

### Flux de production V3
Les contrats du registre de confiance passent en priorité dans la file de tests, sans supprimer les autres besoins ni contourner les validations. Les commandes du cockpit sont relues entre sous-étapes TITAN. Ollama conserve le modèle au maximum 90 secondes entre deux requêtes du même lot et le libère à la dernière requête ; une panne du service conserve les résultats déjà enregistrés et ne pénalise pas le besoin en attente. Aucun changement de modèle ni de limites par défaut.
