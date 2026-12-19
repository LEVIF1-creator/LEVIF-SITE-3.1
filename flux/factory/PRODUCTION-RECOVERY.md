# FLUX TITAN — correction de fabrication

Base: main c1c26c71fb578173e5a65c5ebe5d32c7f95753c1. Ne pas remplacer le dépôt local par la branche historique titan-industry : le lanceur Windows utilise flux/factory.

- Les archives existantes sont conservées. Les contrats approuvés déjà présents ne sont pas de nouveaux produits.
- Les compteurs de fabrication innovante et de prototypes vérifient les empreintes des archives. Une proposition du modèle déjà connue est classée duplicate, non accepted.
- Deux propositions locales par cycle au maximum ; les tentatives non traitées sont prioritaires. Le modèle reste sur l'instance FLUX locale existante.
- Les générateurs historiques restent exécutés par progressive() selon leurs empreintes ; pas de création artificielle de références. Les prototypes restent privés et les contrôles métier/commerciaux ne sont pas contournés.
- Le superviseur START.bat peut utiliser son runtime local en cas de panne réseau, sans appliquer de mise à jour partielle téléchargée.

## Validation avant déploiement
Attendre les tests GitHub et contrôler les éventuelles modifications locales. Sur le PC, dans le dépôt réellement utilisé par la tâche planifiée, vérifier git status et git branch --show-current. Après intégration validée sur main, git pull --ff-only ; le lanceur planifié récupère déjà main à chaque cycle. Ne pas démarrer un deuxième processus. Conserver TITAN-DATA et les credentials existants. Vérifier titan-plan.json, integrated-cycle.json et output/utilities ; les prototypes se trouvent dans experimental. Si le compteur de propositions reste à zéro, vérifier l'instance Ollama FLUX 127.0.0.1:11435 et le modèle qwen3:4b, sans modifier RIKO.

## First real new design
The curated STOCK-PRIORITY-ALLOCATION contract allocates a finite stock to prioritized requests and reports shortages and remaining stock. It goes through intake, six fixture checks, technical design approval, persistent queue and ZIP build. It is not marked commercially qualified and does not rely on Ollama or Make credits. Its end-to-end regression checks a real ZIP and the verified production counter.

## Production batch 02
Six distinct curated CSV workflows: stock movement ledger, merged machine downtime, invoice installment schedule, landed-cost supplier bid selection, lot traceability impact, project dependency scheduling. Each uses the existing six-check build pipeline and persistent queue. They are technical candidates only. The batch limit is 20 instead of 10; optional local model proposals run after the approved manufacturing batch, so slow or unavailable Ollama cannot delay that batch. The next cycle evaluates new proposals; unreviewed model proposals remain private. No commercial activation.
