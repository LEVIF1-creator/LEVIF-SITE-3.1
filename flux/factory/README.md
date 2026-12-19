# FLUX TITAN FACTORY — LEVIF

Windows : cloner le dépôt complet, installer Python 3.11+, ouvrir flux/factory/START.bat. Le superviseur contrôle les ZIP toutes les cinq minutes et conserve son rapport dans %LOCALAPPDATA%/LEVIF/TITAN. Aucun paiement ni publication automatique. Les moteurs historiques restent indépendants jusqu'à qualification de leurs interfaces.

## FLUX TITAN - Factory : cockpit Windows
Le cycle progressif crée automatiquement un raccourci FLUX TITAN - Factory sur le bureau du compte Windows qui exécute l'usine. Il utilise pythonw.exe et le répertoire FLUX_TITAN_DATA réellement utilisé par ce cycle. Aucun second moteur, aucun démarrage/arrêt depuis le cockpit. Fermer la fenêtre ne ferme pas l'usine. Les rapports sont lus toutes les 10 secondes ; une donnée absente reste inconnue et la fraîcheur ne garantit pas la présence du processus. Les prototypes et archives restent locaux. Aucun accès aux jetons ou activation commerciale.

Si le raccourci n'apparaît pas, dans le dépôt réellement utilisé : py -3.12 flux/factory/factory_desktop.py --data "D:\LEVIF-SITE-3.1-main\TITAN-DATA" --install-shortcut (adapter le chemin au répertoire de données réel). Un raccourci existant n'est pas écrasé. Pour ouvrir directement, omettre --install-shortcut. Python Windows doit inclure Tkinter.
