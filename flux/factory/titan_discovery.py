"""Discover catalogue-derived needs, not proof of market demand."""
import hashlib,json,sqlite3
from pathlib import Path

def discover(db,root,limit=250):
    source=Path(root)/"flux/metiers/systems.json"
    if not source.is_file():return {"source_missing":True}
    raw=source.read_bytes()
    revision=hashlib.sha256(raw).hexdigest()
    data=json.loads(raw)
    db.execute("CREATE TABLE IF NOT EXISTS discovery_needs(id TEXT PRIMARY KEY, occupation TEXT, title TEXT, benefit TEXT, source_revision TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS discovery_progress(revision TEXT PRIMARY KEY, position INTEGER)")
    row=db.execute("SELECT position FROM discovery_progress WHERE revision=?",(revision,)).fetchone()
    start=row[0] if row else 0
    entries=[(job,item) for job,items in sorted(data.items()) for item in items]
    added=0
    with db:
        for job,item in entries[start:start+limit]:
            title=item.get("title","").strip()
            benefit=item.get("benefit","").strip()
            if not title or not benefit:continue
            key=hashlib.sha256(json.dumps([job,title,benefit],ensure_ascii=False).encode()).hexdigest()
            added+=db.execute("INSERT OR IGNORE INTO discovery_needs VALUES(?,?,?,?,?)",(key,job,title,benefit,revision)).rowcount
        end=min(len(entries),start+limit)
        db.execute("INSERT OR REPLACE INTO discovery_progress VALUES(?,?)",(revision,end))
    return {"source_descriptions":len(entries),"processed":end,"new_candidates":added,"complete":end==len(entries),"market_demand_verified":False}

def classify(db,limit=250):
    """Route descriptions to design families; do not infer missing data contracts."""
    import re,unicodedata
    db.execute("CREATE TABLE IF NOT EXISTS discovery_triage(id TEXT PRIMARY KEY, family TEXT NOT NULL, state TEXT NOT NULL)")
    rows=db.execute("""SELECT n.id,n.title,n.benefit FROM discovery_needs n
        LEFT JOIN discovery_triage t ON t.id=n.id WHERE t.id IS NULL
        ORDER BY n.id LIMIT ?""",(min(1000,max(1,limit)),)).fetchall()
    counts={}
    with db:
        for key,title,benefit in rows:
            text=unicodedata.normalize("NFKD",title+" "+benefit).encode("ascii","ignore").decode().lower()
            if re.search(r"\b(doublon|duplicat)\w*",text):family="deduplication"
            elif re.search(r"\b(completude|manquant|renseigne)\w*",text):family="completeness"
            elif re.search(r"\b(retard|echeance|expiration)\w*",text):family="deadline"
            elif re.search(r"\b(comparer|seuil|cible|ecart)\w*",text):family="comparison"
            else:family="unclassified"
            db.execute("INSERT OR IGNORE INTO discovery_triage VALUES(?,?,?)",(key,family,"schema_required"))
            counts[family]=counts.get(family,0)+1
    return counts

def design_backlog(db,limit=20):
    """Rank unresolved functional families by catalogue coverage, not market demand."""
    import titan_innovation
    titan_innovation.init(db)
    rows=db.execute("""SELECT t.family,count(*),count(DISTINCT n.occupation)
        FROM discovery_triage t JOIN discovery_needs n ON n.id=t.id
        WHERE t.state='schema_required'
        AND NOT EXISTS (SELECT 1 FROM discovery_contract_links l JOIN innovation_needs i ON i.id=l.contract_id
            WHERE l.need_id=n.id AND i.status='design_approved')
        GROUP BY t.family ORDER BY count(DISTINCT n.occupation) DESC,t.family LIMIT ?""",
        (min(100,max(1,limit)),)).fetchall()
    return [{"family":family,"descriptions":count,"occupations":jobs,
             "market_demand_verified":False} for family,count,jobs in rows]

# Conservative, versioned routing. A route is coverage, not another product or
# proof that a fictional catalogue description corresponds to market demand.
ROUTER_REVISION=1
# Exact existing occupation need identities; never infer a product from a job label.
# The same contract can serve several genuine needs, but is manufactured only once.
SPECIFIC_NEEDS=(
    ("D1438","Commande payée non préparée","Paiement confirmé, préparation non commencée et délai franchi.","ECOM-PAID-ORDER-PREPARATION"),
    ("D1438","Contrôle du total de panier","Somme articles + port + taxes moins remise comparée au total source.","ECOM-BASKET-LINE-RECONCILIATION"),
    ("D1438","Stock réellement disponible","Stock physique hors réserves et allocations inférieur à l’affichage public.","ECOM-SELLABLE-STOCK-RECONCILIATION"),
    ("N1209","Seuils reappro","Lors de la revue stock : consommation, délai, tampon, disponible, arrivages à temps, multiple.","LOGISTICS-NET-REPLENISHMENT"),
    ("N1209","Conflits quais","Avant la journée : ordonner les fenêtres par quai et identifier un rendez-vous témoin par chevauchement.","LOGISTICS-DOCK-OVERLAP"),
    ("N1209","Bilan otif","À la revue des expéditions échues : dénominateur et numérateurs à temps / complet / les deux, par transporteur.","LOGISTICS-OTIF-BY-CARRIER"),
    ("D1438","Contrôle de remboursement","Déjà remboursé + prévu > payé, ou retour non confirmé selon la procédure saisie.","ECOM-REFUND-REVIEW"),
    ("N1209","Rapprocher asn","À réception : comparer l’avis d’expédition et les scans distincts par ligne, référence, unité et lot ; lister écarts et inconnus.","LOGISTICS-ASN-SCAN-RECONCILIATION"),
    ("D1438","Conversion boutique en recul","Volumes suffisants et écart de taux supérieur à la tolérance en points de base.","ECOM-CONVERSION-DROP"),
    ('N1209', 'Stocks dormants', 'À la revue périodique : produire les positions positives sans mouvement récent ou sans date fiable.', 'LOGISTICS-DORMANT-STOCK'),
    ('D1438', 'Promesse de livraison à risque', 'Colis non livré et date estimée après la promesse, ou promesse déjà dépassée.', 'ECOM-DELIVERY-PROMISE-RISK'),
    ('D1438', 'Motif retour récurrent', 'Volume minimal atteint et ratio de retours du motif au-dessus du seuil.', 'ECOM-RETURN-REASON-RATE'),
    ('D1438', 'Promotion sous le seuil', 'Recette après réduction et frais moins le coût direct comparée au seuil de marge demandé.', 'ECOM-PROMOTION-MARGIN'),
    ('E1120', 'Parite variables', 'Avant intégration, comparer les occurrences des variables `{nom}`, `%s`, `%d` et formes printf positionnées simples.', 'TRANSLATION-PLACEHOLDER-PARITY'),
    ('E1120', 'Controle nombres', 'Comparer les chaînes numériques ASCII exactes et leur multiplicité entre source et cible.', 'TRANSLATION-NUMBER-PARITY'),
    ('E1120', 'Coherence repetitions', 'Au contrôle d’un lot, regrouper répétitions par langue cible, domaine, source normalisée ; détecter cibles différentes.', 'TRANSLATION-REPETITION-CONSISTENCY'),
    ('D1502', 'Volumes jour comparable', 'À clôture, médiane basse des volumes de même jour de semaine, sur 16 semaines hors opération atypique ou rupture déclarée.', 'RETAIL-COMPARABLE-WEEKDAY-MEDIAN'),
    ('E1120', 'Planning inverse', "À réception d'une échéance : remonter par phases, week-ends et fermetures explicitement déclarées.", 'TRANSLATION-REVERSE-WORKDAY-SCHEDULE'),
    ('D1502', 'Audit lineaire', 'Avant implantation, calcule l’empreinte horizontale des facings et l’excès éventuel.', 'RETAIL-SHELF-FACING-CAPACITY'),
    ('N1209', 'Vagues picking', 'Avant une série de préparations : groupement des ordres par secteur et date, selon plafond de lignes/vagues.', 'LOGISTICS-PICK-WAVE-CAPACITY'),
    ('E1308', 'Densité d’image effective à vérifier', 'Comparer pixels par pouce d’après pixels source et largeur imprimée déclarée à la cible du dossier.', 'PRINT-EFFECTIVE-IMAGE-DENSITY'),
    ('D1401', 'Comparatif versions devis', "À édition d'une nouvelle version ; montre ce qui change ligne à ligne, total net de chaque ligne en centimes et différence.", 'SALES-QUOTE-LINE-VERSION-DIFF'),
    ('D1225', 'Créneau compatible avec la liste d’attente', 'Durée disponible couvre le besoin du créneau demandé et correspondance validée, avec autorisation.', 'SERVICE-WAITLIST-SLOT-MATCH'),
    ('D1401','Affectation portefeuilles',"À l'import des demandes ; propose une affectation dans le secteur et la capacité déclarés, les plus anciennes d'abord.",'SALES-SECTOR-PORTFOLIO-ALLOCATION'),
    ('D1225','Tampon entre deux prestations','Écart entre fin et début comparé au tampon opérationnel saisi.','SERVICE-CABIN-BUFFER-AUDIT'),
    ('D1401','Relances brouillons','Relecture quotidienne des devis envoyés ; délais de grâce, plafond de tentatives et réponse reçue ; brouillon par ID.','SALES-FOLLOWUP-DRAFT-SCHEDULE'),
    ('N1209','Preselection cartons','À la mise en colis : présélectionner au plus petit volume un contenant selon dimensions, catégorie, masse.','LOGISTICS-CARTON-DIMENSION-MATCH'),
    ('E1120','Controle balises','Avant recette, comparer les suites de balises simples et l’imbrication en source/cible.','TRANSLATION-SIMPLE-TAG-STRUCTURE'),
    ('N1209','Comptages tournants','Au lancement de la ronde : fréquence par classe A/B/C, date du dernier comptage, capacité déclarée.','LOGISTICS-CYCLE-COUNT-ROUND'),
    ('N1209','Lots fefo',"À la préparation d'un lot : épuiser d'abord la date limite la plus proche après la date d’utilisation, pour lots déclarés libérés et unités identiques.",'LOGISTICS-FEFO-LOT-ALLOCATION'),
    ('E1120','Memoire approuvee','Pendant la préparation, retrouver la même source normalisée dans les segments approuvés de la paire.','TRANSLATION-APPROVED-MEMORY'),
    ('D1401','Controle devis commande','Au bon client reçu ; rapproche références, quantités, prix, devises et lignes présentes ; signale les divergences.','SALES-QUOTE-ORDER-RECONCILIATION'),
    ('N1209', 'Soldes supports', 'À la revue des échanges palettes/supports : partir d’un solde par partenaire et appliquer les mouvements postérieurs.', 'LOGISTICS-RETURNABLE-SUPPORT-LEDGER'),
    ('E1120', 'Couverture linguistique', 'Après import des livrables par langue, comparer chaque paire source/locale à la liste prévue.', 'TRANSLATION-LINGUISTIC-COVERAGE'),
    ('E1308', 'Besoin support contre réserve disponible', 'Feuilles prévues et marge préparatoire comparées au lot de support disponible.', 'PRINT-SHEET-RESERVE-ALLOCATION'),
    ('D1234', 'Capacité d’une location groupe', 'Matériel du même type et équipes de remise comparés à la demande saisie.', 'RENTAL-GROUP-DUAL-CAPACITY'),
    ('F1205', 'Projection budget lots', 'À revue des coûts, additionner payé, engagé impayé et reste non engagé, puis comparer au budget du lot.', 'CONSTRUCTION-LOT-COST-PROJECTION'),
    ('F1101', 'Offres à rendre comparables', 'Même périmètre confirmé et lignes chiffrées présentes pour chaque offre.', 'ARCHITECTURE-OFFER-SCOPE-COMPARABILITY'),
    ('G1411','Écart de pickup sur une date d’arrivée','Le nombre de réservations nettes d’une même date doit évoluer au-delà de la cible saisie.','HOTEL-DAILY-PICKUP-MONITOR'),
    ('E1109','Circuit de validation incomplet','En comité : compter les avis enregistrés qui manquent par rapport au circuit déclaré, sans approuver ni bloquer une diffusion.','COMMUNICATION-REVISION-REVIEW-CIRCUIT'),
    ('D1502','Bilan demarque','En revue, calcule les parts identifiée et inconnue sur un périmètre fixé.','RETAIL-SHRINKAGE-ATTRIBUTION'),
    ('H1403','Dépendance amont non clôturée','Ordre aval déclaré au calendrier et opération amont non signalée terminée.','MANUFACTURING-OPERATION-DEPENDENCY-AUDIT'),
    ('N1301','Dispersion delais','Affiche minimum et p90 de délais déclarés si taille minimale.','LOGISTICS-TRANSIT-DELAY-DISPERSION'),
    ('N1301','Seuil egalite scenarios','Compare les coûts fixes et unitaires à un volume donné, et résout l’égalité exacte.','LOGISTICS-SCENARIO-COST-CROSSOVER'),
    ('E1308','Occupation de la feuille incohérente','Le produit des poses horizontal et vertical ne peut dépasser la capacité déclarée.','PRINT-IMPOSITION-GEOMETRY-AUDIT'),
    ('G1305','Chevauchements saisons','Repère les intervalles en conflit par produit.','TRAVEL-SEASON-COVERAGE-MAP'),
    ('G1411','Besoin logistique en linge','Comparer capacité déclarée avec départs et recouches pondérés selon règles internes.','HOTEL-LINEN-DEMAND-CAPACITY'),
    ('D1213', 'Minimum de commande grossiste', 'Comparer quantité à un minimum interne déclaré.', 'WHOLESALE-MINIMUM-PACK-FEASIBILITY'),
    ('N1301', 'Concentration prestataires', 'Calcule la somme des carrés de parts de volume par région et unité.', 'LOGISTICS-PROVIDER-VOLUME-CONCENTRATION'),
    ('F1106', 'Simulation option', 'Affiche base et scénario activé sans modifier un document commercial.', 'ESTIMATE-ACTIVATED-OPTION-SCENARIO'),
    ('N1209','Proposer transferts','Quand un site exprime un besoin : répartir sur sites éligibles, selon surplus et date de besoin.','LOGISTICS-ELIGIBLE-STOCK-TRANSFER-PLAN'),
    ('N1301','Biais previsions','Agrège prévision/réel par famille et unité et distingue biais signé et erreur absolue.','LOGISTICS-FORECAST-BIAS-ABSOLUTE-ERROR'),
    ('G1411','Charge d’accueil par tranche','Nombre d’arrivées et durée moyenne de prise en charge comparés à la capacité déclarée.','HOTEL-ARRIVAL-WINDOW-WORKLOAD'),
)
# A researched occupational need, not part of the old 500-job catalogue and
# not evidence of paying demand. Keep it separate from source catalogue rows.
RESEARCHED_NEEDS=(
    ('N4105','Ordre de tournée avec créneaux','Avec une matrice de temps déclarée, maximiser les visites réalisables et minimiser le retour à la base sans dépasser les horaires.','DELIVERY-EXACT-TIME-WINDOW-ROUTE'),
    ('H2206','Débit linéaire optimisé en atelier','Minimiser le nombre de barres identiques pour un petit lot de pièces avec marge aux extrémités et perte par pièce, signaler celles trop longues.','WOOD-LINEAR-CUT-PLAN-EXACT'),
    ('N1303','Plan de commandes à coût minimal','Planifier les commandes et stocks par périodes à partir de demandes connues et de coûts fixes de commande et de stockage par unité.','LOGISTICS-EXACT-LOT-COST-PLAN'),
    ('H1403','Ordonnancement des commandes à retard pondéré','Calculer la séquence de commandes prêtes sur une même ressource pour minimiser leurs pénalités de retard déclarées.','WORKSHOP-EXACT-WEIGHTED-TARDINESS'),
    ('D1204','Affectation du parc aux réservations simultanées','Maximiser les réservations servies parmi les paires équipement-demande compatibles puis minimiser leurs coûts additionnels déclarés.','RENTAL-EXACT-ASSET-ASSIGNMENT'),
    ('M1203','Rapprochement unique d’un règlement groupé','Rechercher une combinaison exacte de soldes de factures d’un même périmètre et d’une devise, sans affectation en cas d’ambiguïté.','ACCOUNTING-EXACT-PAYMENT-INVOICE-SUBSET'),
    ('H1502','Alignement des traces de processus','Comparer les événements ordonnés à un modèle de transitions explicite et minimiser les événements manquants ou supplémentaires à examiner.','QUALITY-EXACT-PROCESS-ALIGNMENT'),
    ('E1308','Optimisation des poses en bandes','Maximiser les poses identiques compatibles avec les marges, gouttières et rotation autorisée, dans une disposition de bandes horizontales ou verticales.','PRINT-EXACT-STRIP-IMPOSITION'),
    ('I1401','Mesure des délais de support en heures ouvrées','Calculer les minutes ouvrées nettes des tickets selon un calendrier hebdomadaire, les fermetures et pauses explicites.','SUPPORT-EXACT-BUSINESS-SLA'),
    ('H2502','Décomposition des pertes de rendement par poste','Calculer le TRS mono-produit et les pertes d’arrêt, vitesse et qualité à partir des événements et quantités déclarés sans double compte.','MANUFACTURING-EXACT-SHIFT-OEE'),
    ('E1107','Dimensionnement du parc de salles interchangeables','Affecter les réservations fixes avec préparation et remise en état, calculer le minimum de salles et signaler la pénurie par groupe.','EVENT-EXACT-ROOM-POOL'),
    ('M1101','Répartition des achats avec paliers de prix','Minimiser le coût complet pour un article à quantités entières, paliers de prix sur toutes les unités, conditionnements, frais fixes et excédent autorisé.','PROCUREMENT-EXACT-SUPPLIER-TIERS'),
    ('I1102','Analyse des pics de puissance sur relevés énergétiques','Calculer le maximum de puissance moyenne à fenêtre glissante sur les relevés contigus, suivant une interpolation constante par intervalle, et signaler les lacunes.','ENERGY-EXACT-ROLLING-PEAK'),
    ('H1502','Analyse statistique des proportions non conformes','Repérer les échantillons hors limite à trois écarts-types avec référence séparée et tailles variables, signaler les références et effectifs insuffisants.','QUALITY-EXACT-PCHART-REVIEW'),
    ('G1602','Achats consolidés pour recettes et portions prévues','Additionner les besoins bruts exacts de plusieurs recettes selon rendements déclarés, déduire le stock utilisable et déterminer les conditionnements à prévoir.','CATERING-EXACT-MENU-PURCHASE'),
    ('D1408','Dimensionnement indicatif de files d’appels homogènes','Estimer les effectifs minimaux du modèle stationnaire à partir des volumes, durées, objectif de service, occupation et indisponibilité, signaler les limites.','CONTACT-CENTER-QUEUE-STAFFING'),
    ('I1103','Planification indicative de l’énergie d’une flotte','Comparer les affectations d’énergie selon les capacités, disponibilités et tarifs déclarés, maximiser les besoins couverts puis minimiser le coût variable.','FLEET-EXACT-ENERGY-ALLOCATION'),
    ('N1303','Prévision de demande intermittente par article','Comparer des modèles simples et intermittents sur des périodes historiques complètes, mesurer les erreurs chronologiques et signaler les données insuffisantes.','SUPPLY-INTERMITTENT-DEMAND-BACKTEST'),
    ('H1502','Analyse de durées de vie observées avec censure à droite','Estimer une courbe empirique par cohortes indépendantes, des quantiles et une durée moyenne restreinte à un horizon déclaré, signaler les observations insuffisantes.','QUALITY-EXACT-RIGHT-CENSORED-RELIABILITY'),
    ('M1101','Rapprochement contrôlé des libellés de références fournisseurs','Comparer les libellés de produits par familles déclarées, retourner un candidat textuel seulement si unique au seuil et signaler les ambiguïtés sans achat ni fusion.','PROCUREMENT-EXACT-LABEL-REVIEW'),
    ('H1502','Analyse des accords entre deux évaluations nominales','Comparer deux catégories déclarées indépendamment par échantillon, détailler les cellules de désaccord et le kappa de Cohen exact sans décision de conformité.','QUALITY-EXACT-ATTRIBUTE-AGREEMENT'),
)
RESEARCHED_REVISION='research:'+hashlib.sha256(b'France Travail N4105 conducteur-livreur; H2206 menuiserie; N1303 approvisionnement; independent fixed time matrix, bounded linear cut, exact lot cost, weighted tardiness and D1204 rental assignment and M1203 exact payment subset and H1502 process alignment and E1308 strip imposition and I1401 business SLA and H2502 shift OEE and E1107 event room partition and M1101 supplier tier allocation and I1102 rolling peak and H1502 variable subgroup p chart and consolidated menu procurement and D1408 stationary queue staffing and I1103 fleet energy allocation and N1303 intermittent demand backtest and H1502 right censored reliability and M1101 catalogue label review and paired nominal agreement v21').hexdigest()
def register_researched_needs(db):
    db.execute("CREATE TABLE IF NOT EXISTS discovery_needs(id TEXT PRIMARY KEY, occupation TEXT, title TEXT, benefit TEXT, source_revision TEXT)")
    added=0
    with db:
        for job,title,benefit,workflow in RESEARCHED_NEEDS:
            key=hashlib.sha256(json.dumps([job,title,benefit],ensure_ascii=False).encode()).hexdigest()
            added+=db.execute("INSERT OR IGNORE INTO discovery_needs VALUES(?,?,?,?,?)",(key,job,title,benefit,RESEARCHED_REVISION)).rowcount
    return {"new_candidates":added,"source_kind":"researched_occupation_need","market_demand_verified":False}

# Research-backed functional need deliberately NOT pre-routed/approved:
# the local planner must select it; the reviewer and independent compiler gate
# remain mandatory. A publication title or market-demand guarantee is not evidence.
AUTONOMOUS_RESEARCHED_NEEDS=(
    ('D1401', 'Site web de vitrine avec configurateur de demande d’estimation', 'Configurer localement les prestations, leurs tarifs unitaires et quantités maximales ; produire un site web où le visiteur calcule un montant indicatif exact et télécharge une demande JSON non transmise, sans paiement ni devis contractuel.', 'quote_site'),
    ('M1402', 'Application locale interactive de checklist de clôture et passation', 'Créer des contrôles de livraison avec références de justificatifs requises, motifs de blocage et réouverture, suivre leur état dans une interface interactive locale, reprendre le dossier et exporter/importer une sauvegarde JSON sans décision de clôture automatique.', 'handover_app'),
    ('H1502', 'Histogramme de fréquences des mesures de contrôle', 'Pour chaque cohorte de mesures homogènes, déclarer les bornes supérieures des classes et les mesures entières non négatives avec identifiants uniques. Calculer les effectifs par classe et cumulés, conserver les classes vides et la classe de dépassement, sans décision de conformité.', 'histogram'),
)
AUTONOMOUS_RESEARCHED_REVISION='research:'+hashlib.sha256(b'NIST SEMATECH e-Handbook 1.3.3.14 Histogram; Microsoft Excel Histogram; France Travail H1502; declared integer class distribution v1; Microsoft Planner task checklist and Atlassian project closure; M1402 interactive local handover v2; WooCommerce product options and Wix quote forms; D1401 configurable indicative estimation site v3').hexdigest()
def register_autonomous_needs(db):
    db.execute("CREATE TABLE IF NOT EXISTS discovery_needs(id TEXT PRIMARY KEY, occupation TEXT, title TEXT, benefit TEXT, source_revision TEXT)")
    added=0
    with db:
        for job,title,benefit,_kind in AUTONOMOUS_RESEARCHED_NEEDS:
            key=hashlib.sha256(json.dumps([job,title,benefit],ensure_ascii=False).encode()).hexdigest()
            added+=db.execute("INSERT OR IGNORE INTO discovery_needs VALUES(?,?,?,?,?)",(key,job,title,benefit,AUTONOMOUS_RESEARCHED_REVISION)).rowcount
    return {"new_candidates":added,"market_demand_verified":False,"advisory_review_required":True}

AUTONOMOUS_ROUTE_IDS={hashlib.sha256(json.dumps([job,title,benefit],ensure_ascii=False).encode()).hexdigest():(job,kind)
                      for job,title,benefit,kind in AUTONOMOUS_RESEARCHED_NEEDS}
# Exact previously observed no-fit public catalogue record. Do not insert or
# manufacture a duplicate research need for this already indexed task.
PUBLIC_SEQUENCE_NEED=("H1228","Trou revision dossier","Liste les indices omis entre les versions déclarées.","sequence_gap")
PUBLIC_SEQUENCE_NEEDS=(PUBLIC_SEQUENCE_NEED,("I1633","Suite révisions","Liste les numéros manquants dans la séquence de versions.","sequence_gap"))
PUBLIC_SEQUENCE_IDS={hashlib.sha256(json.dumps(list(row[:3]),ensure_ascii=False).encode()).hexdigest():row for row in PUBLIC_SEQUENCE_NEEDS}
PUBLIC_SEQUENCE_ID=next(iter(PUBLIC_SEQUENCE_IDS))
PUBLIC_SEQUENCE_SOURCE_REVISIONS=frozenset(("eb78ec32b4f7e18234d21f0804582a6ff9c99ec4fde907b959d39d89e28c5640","a3ce0bc5dbee15a88e15003579f2f7505fae6f6ee6e700625969b57ea47adb1a"))
AUTONOMOUS_ROUTE_IDS.update({key:(row[0],row[-1]) for key,row in PUBLIC_SEQUENCE_IDS.items()})
def exact_sequence_source(db,key):
    expected=PUBLIC_SEQUENCE_IDS.get(key)
    if expected is None:return False
    if "source_revision" not in {r[1] for r in db.execute("PRAGMA table_info(discovery_needs)")}:return False
    row=db.execute("SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?",(key,)).fetchone()
    return bool(row and row[:3]==expected[:3] and row[3] in PUBLIC_SEQUENCE_SOURCE_REVISIONS)

PUBLIC_TERMINOLOGY_NEED=("E1120","Controle termes","Après traduction, signaler si un terme source recensé n’a pas son équivalent standard dans la cible.","terminology")
PUBLIC_TERMINOLOGY_ID=hashlib.sha256(json.dumps(list(PUBLIC_TERMINOLOGY_NEED[:3]),ensure_ascii=False).encode()).hexdigest()
AUTONOMOUS_ROUTE_IDS[PUBLIC_TERMINOLOGY_ID]=(PUBLIC_TERMINOLOGY_NEED[0],PUBLIC_TERMINOLOGY_NEED[-1])
def exact_terminology_source(db,key):
    if key!=PUBLIC_TERMINOLOGY_ID or "source_revision" not in {r[1] for r in db.execute("PRAGMA table_info(discovery_needs)")}:return False
    row=db.execute("SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?",(key,)).fetchone()
    return bool(row and row[:3]==PUBLIC_TERMINOLOGY_NEED[:3] and row[3] in PUBLIC_SEQUENCE_SOURCE_REVISIONS)

PUBLIC_CAPACITY_NEED=("E1120","Affectation linguistes","À la répartition des lots, filtrer paire et habilitation déclarée, réduire la capacité virtuelle sans dépassement.","capacity_assignment")
PUBLIC_CAPACITY_ID=hashlib.sha256(json.dumps(list(PUBLIC_CAPACITY_NEED[:3]),ensure_ascii=False).encode()).hexdigest()
AUTONOMOUS_ROUTE_IDS[PUBLIC_CAPACITY_ID]=(PUBLIC_CAPACITY_NEED[0],PUBLIC_CAPACITY_NEED[-1])
def exact_capacity_source(db,key):
    if key!=PUBLIC_CAPACITY_ID or "source_revision" not in {r[1] for r in db.execute("PRAGMA table_info(discovery_needs)")}:return False
    row=db.execute("SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?",(key,)).fetchone()
    return bool(row and row[:3]==PUBLIC_CAPACITY_NEED[:3] and row[3] in PUBLIC_SEQUENCE_SOURCE_REVISIONS)

PUBLIC_ERROR_BUDGET_NEED=("M1826","Budget erreurs","Compare minutes d’échec au budget déduit d’un objectif déclaré et d’une durée observée.","error_budget")
PUBLIC_ERROR_BUDGET_ID=hashlib.sha256(json.dumps(list(PUBLIC_ERROR_BUDGET_NEED[:3]),ensure_ascii=False).encode()).hexdigest()
AUTONOMOUS_ROUTE_IDS[PUBLIC_ERROR_BUDGET_ID]=(PUBLIC_ERROR_BUDGET_NEED[0],PUBLIC_ERROR_BUDGET_NEED[-1])
def exact_error_budget_source(db,key):
    if key!=PUBLIC_ERROR_BUDGET_ID or "source_revision" not in {r[1] for r in db.execute("PRAGMA table_info(discovery_needs)")}:return False
    row=db.execute("SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?",(key,)).fetchone()
    return bool(row and row[:3]==PUBLIC_ERROR_BUDGET_NEED[:3] and row[3] in PUBLIC_SEQUENCE_SOURCE_REVISIONS)

PUBLIC_RESTORE_EVIDENCE_NEED=("M1826","Preuves restauration","Rapproche le registre des sauvegardes et comptes rendus de recettes positives.","restore_evidence")
PUBLIC_RESTORE_EVIDENCE_ID=hashlib.sha256(json.dumps(list(PUBLIC_RESTORE_EVIDENCE_NEED[:3]),ensure_ascii=False).encode()).hexdigest()
AUTONOMOUS_ROUTE_IDS[PUBLIC_RESTORE_EVIDENCE_ID]=(PUBLIC_RESTORE_EVIDENCE_NEED[0],PUBLIC_RESTORE_EVIDENCE_NEED[-1])
def exact_restore_evidence_source(db,key):
    if key!=PUBLIC_RESTORE_EVIDENCE_ID or "source_revision" not in {r[1] for r in db.execute("PRAGMA table_info(discovery_needs)")}:return False
    row=db.execute("SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?",(key,)).fetchone()
    return bool(row and row[:3]==PUBLIC_RESTORE_EVIDENCE_NEED[:3] and row[3] in PUBLIC_SEQUENCE_SOURCE_REVISIONS)

PUBLIC_TICKET_CLASSIFIER_NEED=("I1206","Tri tickets ml","Apprend tri administratif affichage, stocks, documentation depuis exemples étiquetés.","ticket_classifier")
PUBLIC_TICKET_CLASSIFIER_ID=hashlib.sha256(json.dumps(list(PUBLIC_TICKET_CLASSIFIER_NEED[:3]),ensure_ascii=False).encode()).hexdigest()
AUTONOMOUS_ROUTE_IDS[PUBLIC_TICKET_CLASSIFIER_ID]=(PUBLIC_TICKET_CLASSIFIER_NEED[0],PUBLIC_TICKET_CLASSIFIER_NEED[-1])
def exact_ticket_classifier_source(db,key):
    if key!=PUBLIC_TICKET_CLASSIFIER_ID or "source_revision" not in {r[1] for r in db.execute("PRAGMA table_info(discovery_needs)")}:return False
    row=db.execute("SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?",(key,)).fetchone()
    return bool(row and row[:3]==PUBLIC_TICKET_CLASSIFIER_NEED[:3] and row[3] in PUBLIC_SEQUENCE_SOURCE_REVISIONS)

PUBLIC_PRICE_GRID_NEED=("N4201","Delta grilles tarifs","Compare versions, devise, unité et conditions avant de calculer l’écart de tarif.","price_grid")
PUBLIC_PRICE_GRID_ID=hashlib.sha256(json.dumps(list(PUBLIC_PRICE_GRID_NEED[:3]),ensure_ascii=False).encode()).hexdigest()
AUTONOMOUS_ROUTE_IDS[PUBLIC_PRICE_GRID_ID]=(PUBLIC_PRICE_GRID_NEED[0],PUBLIC_PRICE_GRID_NEED[-1])
def exact_price_grid_source(db,key):
    if key!=PUBLIC_PRICE_GRID_ID or "source_revision" not in {r[1] for r in db.execute("PRAGMA table_info(discovery_needs)")}:return False
    row=db.execute("SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?",(key,)).fetchone()
    return bool(row and row[:3]==PUBLIC_PRICE_GRID_NEED[:3] and row[3] in PUBLIC_SEQUENCE_SOURCE_REVISIONS)

PUBLIC_COMPLAINT_QUEUE_NEED=("D1401","Tri litiges","Analyse des réclamations ouvertes ; catégorie issue de l'opérateur, délai et file configurés.","complaint_queue")
PUBLIC_COMPLAINT_QUEUE_ID=hashlib.sha256(json.dumps(list(PUBLIC_COMPLAINT_QUEUE_NEED[:3]),ensure_ascii=False).encode()).hexdigest()
AUTONOMOUS_ROUTE_IDS[PUBLIC_COMPLAINT_QUEUE_ID]=(PUBLIC_COMPLAINT_QUEUE_NEED[0],PUBLIC_COMPLAINT_QUEUE_NEED[-1])
def exact_complaint_queue_source(db,key):
    if key!=PUBLIC_COMPLAINT_QUEUE_ID or "source_revision" not in {r[1] for r in db.execute("PRAGMA table_info(discovery_needs)")}:return False
    row=db.execute("SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?",(key,)).fetchone()
    return bool(row and row[:3]==PUBLIC_COMPLAINT_QUEUE_NEED[:3] and row[3] in PUBLIC_SEQUENCE_SOURCE_REVISIONS)

PUBLIC_RECIPE_COST_NEED=("G1402","Coût matière d’une recette","Comparer le coût matière à la cible propre à l’établissement.","recipe_cost")
PUBLIC_RECIPE_COST_ID=hashlib.sha256(json.dumps(list(PUBLIC_RECIPE_COST_NEED[:3]),ensure_ascii=False).encode()).hexdigest()
AUTONOMOUS_ROUTE_IDS[PUBLIC_RECIPE_COST_ID]=(PUBLIC_RECIPE_COST_NEED[0],PUBLIC_RECIPE_COST_NEED[-1])
def exact_recipe_cost_source(db,key):
    if key!=PUBLIC_RECIPE_COST_ID or "source_revision" not in {r[1] for r in db.execute("PRAGMA table_info(discovery_needs)")}:return False
    row=db.execute("SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?",(key,)).fetchone()
    return bool(row and row[:3]==PUBLIC_RECIPE_COST_NEED[:3] and row[3] in PUBLIC_SEQUENCE_SOURCE_REVISIONS)

PUBLIC_RENTAL_ROTATION_NEED=("D1234","Coût de rotation à analyser","Comparer frais de transport, remise en état et temps interne à un plafond déclaré.","rental_rotation")
PUBLIC_RENTAL_ROTATION_ID=hashlib.sha256(json.dumps(list(PUBLIC_RENTAL_ROTATION_NEED[:3]),ensure_ascii=False).encode()).hexdigest()
AUTONOMOUS_ROUTE_IDS[PUBLIC_RENTAL_ROTATION_ID]=(PUBLIC_RENTAL_ROTATION_NEED[0],PUBLIC_RENTAL_ROTATION_NEED[-1])
def exact_rental_rotation_source(db,key):
    if key!=PUBLIC_RENTAL_ROTATION_ID or "source_revision" not in {r[1] for r in db.execute("PRAGMA table_info(discovery_needs)")}:return False
    row=db.execute("SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?",(key,)).fetchone()
    return bool(row and row[:3]==PUBLIC_RENTAL_ROTATION_NEED[:3] and row[3] in PUBLIC_SEQUENCE_SOURCE_REVISIONS)

PUBLIC_CHANNEL_CONTRIBUTION_NEED=("D1252","Contribution canaux","Agrège les montants de vente moins coûts et frais déclarés, par canal/devise.","channel_contribution")
PUBLIC_CHANNEL_CONTRIBUTION_ID=hashlib.sha256(json.dumps(list(PUBLIC_CHANNEL_CONTRIBUTION_NEED[:3]),ensure_ascii=False).encode()).hexdigest()
AUTONOMOUS_ROUTE_IDS[PUBLIC_CHANNEL_CONTRIBUTION_ID]=(PUBLIC_CHANNEL_CONTRIBUTION_NEED[0],PUBLIC_CHANNEL_CONTRIBUTION_NEED[-1])
def exact_channel_contribution_source(db,key):
    if key!=PUBLIC_CHANNEL_CONTRIBUTION_ID or "source_revision" not in {r[1] for r in db.execute("PRAGMA table_info(discovery_needs)")}:return False
    row=db.execute("SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?",(key,)).fetchone()
    return bool(row and row[:3]==PUBLIC_CHANNEL_CONTRIBUTION_NEED[:3] and row[3] in PUBLIC_SEQUENCE_SOURCE_REVISIONS)

RESEARCHED_ROUTE_IDS={hashlib.sha256(json.dumps([job,title,benefit],ensure_ascii=False).encode()).hexdigest() for job,title,benefit,_ in RESEARCHED_NEEDS}
SPECIFIC_ROUTES={hashlib.sha256(json.dumps([job,title,benefit],ensure_ascii=False).encode()).hexdigest():workflow
                 for job,title,benefit,workflow in (*SPECIFIC_NEEDS,*RESEARCHED_NEEDS)}
SPECIFIC_OCCUPATIONS={hashlib.sha256(json.dumps([job,title,benefit],ensure_ascii=False).encode()).hexdigest():job
                       for job,title,benefit,workflow in (*SPECIFIC_NEEDS,*RESEARCHED_NEEDS)}
SPECIFIC_ROUTE_REVISION=18
def route_title(title,benefit):
    import re,unicodedata
    norm=lambda text:unicodedata.normalize("NFKD",text).encode("ascii","ignore").decode().lower()
    t,b=norm(title),norm(benefit)
    s=t+" "+b
    if re.search(r"\b(contradict\w*|contradiction\w*)\b",s) and re.search(r"\b(mention\w*|declar\w*|reference\w*)\b",s):
        return "DECLARED-REFERENCE-CONFLICT"
    if re.search(r"\b(revision\w*|version\w*|indice\w*)\b",s) and re.search(r"\b(comparer|differ\w*|diverg\w*|ancien\w*|autre)\b",s):
        return "REGISTER-VERSION-CHECK"
    if "tolerance" in s and re.search(r"\b(montant\w*|budget\w*|centime\w*)\b",s):
        return "AMOUNT-TOLERANCE-RECONCILIATION"
    if re.search(r"\b(echeance\w*|jalon\w*|date\w*)\b",s) and re.search(r"\b(revue\w*|relecture\w*)\b",s) and re.search(r"\b(depass\w*|echu\w*|retard\w*|au-dela)\b",s):
        return "OPEN-REVIEW-DEADLINE"
    if re.search(r"\b(clos\w*|ferm\w*|transfer\w*|pret\w*)\b",s) and re.search(r"\b(sans|absence|manqu\w*)\b",s) and re.search(r"\b(trace\w*|preuve\w*|reference\w*|recapitulatif\w*|bordereau\w*)\b",s):
        return "CONDITIONAL-TRACE-CHECK"
    # Counts of register rows are not evidence of identifier-level membership.
    if re.search(r"\b(registre\w*|inventaire\w*)\b",s) and re.search(r"\b(identifiant\w*|reference\w*)\b",s) and re.search(r"\b(absent\w*|manquant\w*)\b",s) and "nombre" not in b:
        return "REGISTER-MEMBERSHIP-RECONCILIATION"
    return None

def route_contracts(db,limit=500):
    import titan_innovation
    titan_innovation.init(db)
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='discovery_needs'").fetchone():
        return {"processed":0,"linked":0,"new_contracts":0,"source_missing":True}
    db.execute("""CREATE TABLE IF NOT EXISTS discovery_routes(
        need_id TEXT PRIMARY KEY, revision INTEGER NOT NULL, workflow TEXT)""")
    db.commit()
    priority_ids=tuple(SPECIFIC_ROUTES)
    placeholders=",".join("?" for _ in priority_ids)
    import titan_profession_evidence
    remaining_clause=f"(r.need_id IS NULL OR r.revision<? OR (n.id IN ({placeholders}) AND r.revision<?)) {titan_profession_evidence.official_exclusion(db)}"
    remaining_args=(ROUTER_REVISION,*priority_ids,SPECIFIC_ROUTE_REVISION)
    rows=db.execute(f"""SELECT n.id,n.title,n.benefit FROM discovery_needs n
        LEFT JOIN discovery_routes r ON r.need_id=n.id
        WHERE {remaining_clause}
        ORDER BY CASE WHEN n.id IN ({placeholders}) THEN 0 ELSE 1 END,n.id LIMIT ?""",
        (*remaining_args,*priority_ids,min(2000,max(1,limit)))).fetchall()
    result={"processed":len(rows),"linked":0,"new_contracts":0}
    keys={}
    for key,title,benefit in rows:
        workflow=SPECIFIC_ROUTES.get(key) or route_title(title,benefit)
        if workflow and workflow not in keys:
            before=db.total_changes
            keys[workflow]=titan_innovation.intake(db,{"kind":"curated","workflow":workflow,"evidence":("Researched occupation route: " if key in RESEARCHED_ROUTE_IDS else "Deterministic catalogue route: ")+workflow})
            result["new_contracts"]+=int(db.total_changes>before)
        with db:
            if workflow:
                result["linked"]+=db.execute("INSERT OR IGNORE INTO discovery_contract_links VALUES(?,?)",(key,keys[workflow])).rowcount
            db.execute("INSERT OR REPLACE INTO discovery_routes VALUES(?,?,?)",(key,SPECIFIC_ROUTE_REVISION if key in SPECIFIC_ROUTES else ROUTER_REVISION,workflow))
    result["remaining"]=db.execute(f"""SELECT count(*) FROM discovery_needs n
        LEFT JOIN discovery_routes r ON r.need_id=n.id WHERE {remaining_clause}""",remaining_args).fetchone()[0]
    result["covered_needs"]=db.execute("SELECT count(DISTINCT need_id) FROM discovery_contract_links").fetchone()[0]
    return result


def public_specific_occupations(db):
    """Only exact public catalogue need/contract links; no private descriptions."""
    import titan_innovation
    titan_innovation.init(db)
    if "occupation" not in {r[1] for r in db.execute("PRAGMA table_info(discovery_needs)")}:return {}
    result={}
    for need,workflow in SPECIFIC_ROUTES.items():
        job=SPECIFIC_OCCUPATIONS[need]
        for contract,raw,occupation in db.execute("""SELECT i.id,i.contract,n.occupation
            FROM discovery_needs n JOIN discovery_contract_links l ON l.need_id=n.id
            JOIN innovation_needs i ON i.id=l.contract_id WHERE n.id=? AND i.status='design_approved'""",(need,)):
            if occupation!=job or json.loads(raw)!={"kind":"curated","workflow":workflow}:continue
            if contract!=hashlib.sha256(raw.encode()).hexdigest():continue
            result.setdefault("FLUX-PY-INNOV-"+contract.upper(),set()).add(job)
    for need,(job,kind) in AUTONOMOUS_ROUTE_IDS.items():
        if kind=="sequence_gap" and not exact_sequence_source(db,need):continue
        if kind=="terminology" and not exact_terminology_source(db,need):continue
        if kind=="capacity_assignment" and not exact_capacity_source(db,need):continue
        if kind=="error_budget" and not exact_error_budget_source(db,need):continue
        if kind=="restore_evidence" and not exact_restore_evidence_source(db,need):continue
        if kind=="ticket_classifier" and not exact_ticket_classifier_source(db,need):continue
        if kind=="price_grid" and not exact_price_grid_source(db,need):continue
        if kind=="complaint_queue" and not exact_complaint_queue_source(db,need):continue
        if kind=="channel_contribution" and not exact_channel_contribution_source(db,need):continue
        if kind=="rental_rotation" and not exact_rental_rotation_source(db,need):continue
        if kind=="recipe_cost" and not exact_recipe_cost_source(db,need):continue
        for contract,raw,occupation in db.execute("""SELECT i.id,i.contract,n.occupation
            FROM discovery_needs n JOIN discovery_contract_links l ON l.need_id=n.id
            JOIN innovation_needs i ON i.id=l.contract_id WHERE n.id=? AND i.status='design_approved'""",(need,)):
            spec=json.loads(raw)
            if occupation==job and spec=={"kind":kind} and contract==hashlib.sha256(raw.encode()).hexdigest() and titan_innovation.capability_verified(db,contract,spec):
                import format_registry as formats
                result.setdefault(formats.module(kind).SKU if kind in formats.KINDS else "FLUX-PY-INNOV-"+contract.upper(),set()).add(job)
    # Formal dataflow products: exact source, affirmative independent proof and
    # current verified technical certificate; no new SKU or inferred occupation.
    import titan_dataflow_source,titan_typed_ratio_source
    for contract,raw in db.execute("SELECT id,contract FROM innovation_needs WHERE status='design_approved'"):
        try:
            spec=json.loads(raw)
            if spec.get('kind') not in ('dataflow','typed_ratio') or not titan_innovation.capability_verified(db,contract,spec):continue
            codes=(titan_dataflow_source if spec['kind']=='dataflow' else titan_typed_ratio_source).verified_source_contexts(db,contract,spec)
            if codes:result.setdefault('FLUX-PY-INNOV-'+contract.upper(),set()).update(codes)
        except (ValueError,TypeError,AttributeError,KeyError):continue
    return {sku:sorted(codes) for sku,codes in result.items()}


def design_coverage(db):
    """Disjoint coverage counts; a linked proposal is not a fabricated product."""
    import titan_innovation
    titan_innovation.init(db)
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='discovery_needs'").fetchone():return {"source_missing":True}
    rows=db.execute("""SELECT state,count(*) FROM (
        SELECT CASE
          WHEN MAX(CASE WHEN i.status='design_approved' THEN 1 ELSE 0 END)=1 THEN 'technically_covered'
          WHEN MAX(CASE WHEN i.status IN ('review_required','fixture_passed') THEN 1 ELSE 0 END)=1 THEN 'evaluation_pending'
          WHEN MAX(CASE WHEN i.status='business_review_pending' THEN 1 ELSE 0 END)=1 THEN 'prototype_review'
          WHEN MAX(CASE WHEN i.status='fixture_failed' THEN 1 ELSE 0 END)=1 THEN 'failed_only'
          ELSE 'no_linked_contract' END AS state
        FROM discovery_needs n LEFT JOIN discovery_contract_links l ON l.need_id=n.id
        LEFT JOIN innovation_needs i ON i.id=l.contract_id GROUP BY n.id)
        GROUP BY state""").fetchall()
    counts={k:0 for k in ("technically_covered","evaluation_pending","prototype_review","failed_only","no_linked_contract")}
    counts.update(dict(rows))
    return {"indexed_needs":sum(counts.values()),"counts":counts,"unresolved_needs":sum(counts.values())-counts["technically_covered"],
            "market_demand_verified":False}


def discover_occupations(db,root,limit=250):
    """Ingest existing occupation descriptions as design prompts, not market observations."""
    source=Path(root)/"flux/metiers/lots.json"
    if not source.is_file():return {"source_missing":True}
    raw=source.read_bytes()
    if len(raw)>8*1024*1024:raise ValueError("occupation source exceeds safe bound")
    revision=hashlib.sha256(raw).hexdigest()
    data=json.loads(raw)
    if not isinstance(data,list) or any(not isinstance(group,list) for group in data):
        raise ValueError("invalid occupation catalogue")
    entries=[entry for group in data for entry in group]
    if len(entries)>100000:raise ValueError("too many occupation entries")
    if any(not isinstance(entry,list) or len(entry)!=3 or any(not isinstance(x,str) or not x.strip() or len(x)>1000 for x in entry) for entry in entries):
        raise ValueError("invalid occupation description")
    db.execute("CREATE TABLE IF NOT EXISTS discovery_needs(id TEXT PRIMARY KEY, occupation TEXT, title TEXT, benefit TEXT, source_revision TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS discovery_progress(revision TEXT PRIMARY KEY, position INTEGER)")
    db.execute("CREATE TABLE IF NOT EXISTS discovery_occupation_context(need_id TEXT PRIMARY KEY, occupation_code TEXT NOT NULL)")
    cursor="occupations:"+revision
    row=db.execute("SELECT position FROM discovery_progress WHERE revision=?",(cursor,)).fetchone()
    start=row[0] if row else 0
    end=min(len(entries),start+max(1,min(1000,int(limit))))
    added=0
    with db:
        for code,name,summary in entries[start:end]:
            code,name,summary=code.strip(),name.strip(),summary.strip()
            title="Activités métier — "+name
            # The exact source text is the design context. Do not invent extra tasks.
            key=hashlib.sha256(json.dumps([code,title,summary],ensure_ascii=False).encode()).hexdigest()
            added+=db.execute("INSERT OR IGNORE INTO discovery_needs VALUES(?,?,?,?,?)",(key,code,title,summary,revision)).rowcount
            db.execute("INSERT OR IGNORE INTO discovery_occupation_context VALUES(?,?)",(key,code))
        db.execute("INSERT OR REPLACE INTO discovery_progress VALUES(?,?)",(cursor,end))
    return {"source_descriptions":len(entries),"processed":end,"new_candidates":added,"complete":end==len(entries),
            "source_kind":"occupation_context","market_demand_verified":False}

def design_source_counts(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='discovery_needs'").fetchone():return {}
    total=db.execute("SELECT count(*) FROM discovery_needs").fetchone()[0]
    contextual=0
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='discovery_occupation_context'").fetchone():
        contextual=db.execute("SELECT count(*) FROM discovery_occupation_context c JOIN discovery_needs n ON n.id=c.need_id").fetchone()[0]
    research=db.execute("SELECT count(*) FROM discovery_needs WHERE source_revision LIKE 'research:%'").fetchone()[0]
    result={"occupation_contexts":contextual,"other_catalogue_descriptions":total-contextual-research}
    if research:result["researched_needs"]=research
    return result
