"""Publish only exact independently qualified historical products through the existing feed.
The original archive identity is preserved. No new edition count, price, purchase or ZIP.
"""
import json
from pathlib import Path
import archive_key_windows as keys
import factory_control as control
import heritage_recovery as recovery
import heritage_qualification as deep
import heritage_extended as extended
import heritage_baseline as baseline
import metier_deep

# Exact inner archive stems, titles and synthetic verification scope from recovered source.
PROFILES={
 'DUREES-LOCATION-V1':('FLUX-DUREES-V1','Durées de location attestées et immobilisations',5000,1000,2500,'deep'),
 'DEVIS-LIGNES-V1':('FLUX-DEVIS-LIGNES-V1','Devis révisés et acceptations partielles',5000,3000,2000,'deep'),
 'RETOURS-RAPPROCHER-V1':('FLUX-RETOURS-RAPPROCHER-V1','Retours fractionnés et remboursements à rapprocher',5000,1000,500,'deep'),
 'CADRAN-REPARTI-V1':('FLUX-CADRAN-REPARTI-V1','Cadran réparti — reconstitution des relevés',10001,5000,0,'extended'),
 'COUVERTURE-ARCHIVES-V1':('FLUX-COUVERTURE-ARCHIVES-V1','Couverture d’une recherche en archives',5000,1000,1000,'extended'),
 'ZONES-EXPEDITION-V1':('FLUX-ZONES-EXPEDITION-V1','Vérification des zones et promesses d’expédition',5000,3000,2000,'extended'),
 'ORDRE-RAYONNAGE-V1':('FLUX-ORDRE-RAYONNAGE-V1','Replacer le minimum d’exemplaires en rayon',5000,5000,1000,'extended'),
 'CAPACITE-NETTE-V1':('FLUX-CAPACITE-NETTE-V1','Capacité nette des machines et charge déclarée',5000,1000,333,'extended'),
 'ACOMPTES-COMMANDES-V1':('FLUX-ACOMPTES-COMMANDES-V1','Acomptes affectés aux commandes',5000,1000,500,'extended'),
 'INVENTAIRE-DECALE-V1':('FLUX-INVENTAIRE-DECALE-V1','Rapprochement des inventaires à horaires décalés',5000,2000,1500,'extended'),
 'REGLES-OPTIONS-V1':('FLUX-REGLES-OPTIONS-V1','Contrôle des règles de compatibilité des options',8,50,1,'extended'),
 'SORTIES-FIFO-V1':('FLUX-FIFO-V1','Contrôle de l’ordre FIFO des sorties de stock',5000,5000,500,'extended'),
 'KITS-COMPLETS-V1':('FLUX-KITS-V1','Préparation de kits complets avec substitutions',5000,1000,500,'extended'),
}
PROFILES.update(metier_deep.public_profiles())

# Customer copy is independently curated from the exact recovered product source.
# No technical receipts, internal filenames or system metrics in these descriptions.
DESCRIPTIONS={
 'FLUX-CAPACITE-NETTE-V1':'Calcule les périodes d’ouverture réellement disponibles après les interruptions déclarées. Compare la capacité nette à la charge prévue en évitant les doubles déductions.',
 'FLUX-ACOMPTES-COMMANDES-V1':'Reconstitue les affectations d’acomptes, libérations et commandes annulées. Signale les incohérences et distingue le disponible confirmé des montants à vérifier, sans effectuer de paiement.',
 'FLUX-INVENTAIRE-DECALE-V1':'Ramène des comptages réalisés à des horaires différents à un arrêté commun grâce aux mouvements déclarés. Identifie les quantités à rapprocher et les mouvements sans justificatif.',
 'FLUX-REGLES-OPTIONS-V1':'Analyse les combinaisons d’options selon les contraintes explicites de configuration. Identifie les options inaccessibles, les combinaisons compatibles et des exemples de choix possibles.',
 'FLUX-FIFO-V1':'Reconstitue les lots disponibles et bloqués à partir du journal de stock, puis compare les prélèvements déclarés à l’ordre des lots les plus anciens. Ne modifie pas les stocks.',
 'FLUX-KITS-V1':'Simule la préparation complète des kits selon leur priorité, leurs besoins et leurs substitutions autorisées. Évite de réserver virtuellement un kit incomplet et présente les manques.'
}

def expected_revision(ident,group):
    return deep.package_revision(ident) if group=='deep' else 'baseline'+str(baseline.expected_revision(ident))

def collect(state,checkout):
    """Only physical Windows proof with the exact source and immutable candidate."""
    stage=keys.private_path(control.private_staging_root(state,checkout)[0].parent/'heritage-recovery')
    approved=recovery.registry(Path(recovery.__file__).with_name('heritage-register.json'))
    records={'deep':deep.read_status(state),'extended':extended.read_status(state)}
    baseline_records=baseline.read_status(state)
    output=[]
    for ident,(sku,title,n,rows,alerts,group) in PROFILES.items():
        if group=='metier_deep':continue
        rec=records[group].get(ident,{})
        try:
            if rec.get('status')!=('technical_passed' if group=='deep' else 'independent_passed') or rec.get('windows') is not True or rec.get('checks')!=6 or rec.get('payment_enabled') is not False:continue
            if (rec.get('input_rows'),rec.get('output_rows'),rec.get('alert_rows'))!=(n,rows,alerts):continue
            source=keys.private_path(stage/'originals'/(ident+'.zip'))
            revision=expected_revision(ident,group)
            if group=='extended':
                number=baseline.expected_revision(ident);bd=baseline_records.get(ident,{})
                if rec.get('candidate_revision',1)!=number or bd.get('status')!='baseline_passed' or bd.get('windows') is not True or bd.get('candidate_revision',1)!=number or bd.get('original_sha256')!=rec.get('original_sha256') or bd.get('candidate_sha256')!=rec.get('candidate_sha256'):continue
                candidate=keys.private_path(baseline.revision_path(stage,ident,number))
            else:candidate=keys.private_path(stage/'qualified'/(ident+'-'+revision+'.zip'))
            raw=keys.bounded(source,recovery.MAX);data=keys.bounded(candidate,recovery.MAX)
            sha=recovery.sha(data);orig=recovery.sha(raw)
            if orig!=approved.get(ident) or rec.get('original_sha256')!=orig or rec.get('candidate_sha256')!=sha:continue
            if type(rec.get('runtime_ms')) is not int or rec['runtime_ms']<0 or rec['runtime_ms']>1000000:continue
            output.append({'sku':sku,'title':title,'brand':'LEVIF FLUX','family':'Python','status':'fixture_tested','payment_enabled':False,'sha256':sha,
                'technical_evidence':{'kind':'independent_windows_fixture','checks':6,'input_rows':n,'output_rows':rows,'alert_rows':alerts,'runtime_ms':rec['runtime_ms'],'original_sha256':orig,'historical_revision':revision},**({'description':DESCRIPTIONS[sku]} if sku in DESCRIPTIONS else {})})
        except (OSError,ValueError,TypeError,KeyError):continue
    output.extend(metier_deep.public_metadata(state,checkout))
    return output


def attach(products, historical):
    """Add only nonconflicting rows; preserve an extant exact identity and sale state."""
    rows={r['sku']:r for r in products}
    if len(rows)!=len(products):raise ValueError('duplicate current SKU')
    for r in historical:
        old=rows.get(r['sku'])
        if old is None:rows[r['sku']]=r
        elif old.get('sha256')==r.get('sha256') and old.get('payment_enabled') is False and old.get('status')=='fixture_tested':
            rows[r['sku']]={**old,'technical_evidence':r['technical_evidence']}
    return list(rows.values())
