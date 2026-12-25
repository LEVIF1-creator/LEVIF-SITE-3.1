"""Requalification of explicitly approved, recovered FLUX métier modules.

No duplicate manufacturing: extract exact source members from an existing archive.
The original archive remains immutable. No commercial availability is implied.
"""
import io,json,os,subprocess,sys,tempfile,time,zipfile
from pathlib import Path
import heritage_recovery as recovery
import heritage_baseline as baseline
import heritage_qualification as deep
import metier_deep_workloads as workloads
import heritage_failure as failure

PROFILES={
 'location':{'id':'METIER-FLUX-METIERS-LOT-09-LOCATION-RC2','sha':'1b845aa9abbb5bdc2fdb415bd83f9ea98d56be6cf6b7c5af59db8aa88bbb5687','metier':'D1234','name':'Contrôle des réservations et du parc de location','members':{'FLUX_LOCATION_D1234/rapprochement.py':'382c3f9f501b59d81c3dd8f4d0d9d42d650efd754053e75c1e5100e10b9b328a'},'labels':['Registre parc CSV','Réservations CSV','Horodatage AAAA-MM-JJTHH:MM','Rapport CSV (nouveau)'],'args':['--parc','{0}','--reservations','{1}','--le','{2}','--rapport','{3}']},
 'fonds':{'id':'METIER-FLUX-METIERS-LOT-13-DOCUMENTALISTE-RC1','sha':'766278f4c0771c5560f86719d7671f82e0b4f536f1969723e87b9d4470f357ef','metier':'K1601','name':'Contrôle des relations entre notices documentaires','members':{'fonds.py':'58646ffe5641ca6487b2130b7a64a2a5ca89a200fa103c457c92975039b2a5c6'},'labels':['Registre notices CSV','Relations CSV','Rapport CSV (nouveau)'],'args':['{0}','{1}','--rapport','{2}']},
 'accueil':{'id':'METIER-FLUX-METIERS-LOT-21-ACCUEIL-LOISIRS-RC1','sha':'c84e0100d2b91aaf295cd8200b0d52caf1d37f220cc117cca5dd2ff0b3dc297c','metier':'G1414','name':'Couverture des guichets d’accueil par créneau','members':{'couverture_accueil.py':'38fb48b2d719f51f4a46627abfe6f1db719b22431d7314af6ec238fa47f57869','loisirs.py':'266a338e81b9ee04d39f759fbff0df86edcb5b0c131f2f7080a2460f56f98125','REGLES.json':'fbbc684d79e99307ba4c92c3c17214f2db124e9395298e6f7e6ff1cff472222c'},'labels':['Objectifs guichets CSV','Affectations déclarées CSV','Rapport CSV (nouveau)'],'args':['{0}','{1}','--rapport','{2}']},
}
PROFILES.update({
 'remises':{'id':'METIER-FLUX-METIERS-LOT-15-BIJOUTERIE-RC1','sha':'52ec90b2287b627e35d3d21e62bc9cf1c72acbab2989a8af46ebdb2018e24428','metier':'B1605','name':'Contrôle du cycle dépôt-atelier-remise en bijouterie','members':{'remises.py':'6d71f749aa46261d2a04b81e7cf23c9c3738d115145f2413b13802217f72c935','bijouterie.py':'9f5e5fb3a82bd6c4e540ac011af46a94b6f0dfd814a46e41379ee37580297e3f','REGLES.json':'9eafc5bd7f89ded23315e57101c61c795f614f47d29d1abb886e0ea3f77c597b'},'labels':['Registre des dépôts CSV','Mouvements CSV','Date de revue AAAA-MM-JJ','Rapport CSV (nouveau)'],'args':['{0}','{1}','--date','{2}','--rapport','{3}']},
 'photo':{'id':'METIER-FLUX-METIERS-LOT-18-STUDIO-PHOTO-RC1','sha':'f0cec66e19f0ddde7069fe8c2149863e15899a4a0cd8e6c2bd811d7cb09727b4','metier':'E1208','name':'Contrôle des dernières versions et quotas de livrables photo','members':{'livrables.py':'bdf15dadd3262e8f3da083a4a8f4661fe15a50b5fe17d0487126821c3275fba6','dossiers.py':'56624f1cb5915461f567a3399a95c55de3e65a6bc46ebe9728b794cc933ab6ff','REGLES.json':'fb530505b4d70c8ea77d1510267405f1a564d8294fc2a279d962b44024d356e8'},'labels':['Plan des séries CSV','Inventaire des prises CSV','Rapport CSV (nouveau)'],'args':['{0}','{1}','--rapport','{2}']},
 'bat':{'id':'METIER-FLUX-METIERS-LOT-17-GRAPHIQUE-RC1','sha':'081865c595dd57d9d2c9a8b4fc706fa76c50c7956f432697145b1c31ebeab0e3','metier':'E1308','name':'Contrôle cryptographique des PDF avant diffusion','members':{'FLUX_INDUSTRIES_GRAPHIQUES_E1308/revue_bat.py':'879a5406f0085ba34ba0c3eb3a640e5a06c843d42b436fa632eff1d6315c7c5b'},'labels':['Registre des versions approuvées CSV','Dossier de PDF à contrôler','Rapport CSV (nouveau)'],'args':['{0}','{1}','--rapport','{2}']},
})
PROFILES.update({'architecte': {'id': 'METIER-FLUX-METIERS-LOT-12-ARCHITECTURE-RC1',
                'sha': '84320477eb3aea58bfdef5a5118e078dda638f084b39dc70493541c73171836e',
                'metier': 'F1101',
                'name': 'Contrôle du registre documentaire avant remise de '
                        'plans',
                'members': {'FLUX_ARCHITECTE_F1101/avant_diffusion.py': 'edc140bb5250775f80f5df18507848460302960d091fdc1decf7c6853fd4a54f'},
                'labels': ['Registre documentaire CSV',
                           'Projet de remise CSV',
                           'Rapport CSV (nouveau)'],
                'args': ['{0}', '{1}', '{2}']},
 'service': {'id': 'METIER-FLUX-METIERS-LOT-16-RESTAURATION-AMBULANTE-RC1',
             'sha': '1f45e0203674fdee35d44a22ea530efc098bb2e5feaf8fc94c439c16bc972348',
             'metier': 'G1613',
             'name': 'Rapprochement des confirmations de service et portions '
                     'prévues',
             'members': {'service.py': '647ebe60412a09a2eab495968c3696d27d05ec5d3c950db759298e2ff90a475f',
                         'evenements.py': 'de3cdf9f87072dd6b8b6df1b8cc67e9ff1118b55ec1571b9734922e5661d6909',
                         'REGLES.json': 'adaea4cd669ba4986d3b92a64627e8134409a23cc6348e5aa6408f6f1624a9de'},
             'labels': ['Programme événementiel CSV',
                        'Confirmations CSV',
                        'Début AAAA-MM-JJ',
                        'Fin AAAA-MM-JJ',
                        'Rapport CSV (nouveau)'],
             'args': ['{0}',
                      '{1}',
                      '--debut',
                      '{2}',
                      '--fin',
                      '{3}',
                      '--rapport',
                      '{4}']},
 'projection': {'id': 'METIER-FLUX-METIERS-LOT-20-PROJECTION-RC1',
                'sha': 'd36a622074d62eedc3b4580abf348b7e0e6e230da819ea1ca5585b6d1f7ba8ed',
                'metier': 'E1213',
                'name': 'Contrôle des versions de projection, audio et '
                        'sous-titres',
                'members': {'versions_seances.py': '6bb20c8d42cde993fad0c7e55fc0442f88d1d0009e46f0bc623d6e3d04054db2',
                            'projection.py': '72c884d3e5e8fba3d0bb61530532db2fa91cde8955c0f0978dbdbf8f9323d048',
                            'REGLES.json': 'b8c4cb7cacfa46cc3bba9d75f1da5cc1caf844e40c80073d592ceca08b670a1f'},
                'labels': ['Planning des séances CSV',
                           'Catalogue des supports CSV',
                           'Rapport CSV (nouveau)'],
                'args': ['{0}', '{1}', '--rapport', '{2}']}})
PROFILES.update({'sav_accessoires': {'id': 'METIER-FLUX-METIERS-LOT-22-SAV-PHOTO-RC1',
                     'sha': '7d027d3235847e07b945501ca2bcb8e35a3240ab852c68a3b2df857a8a48f3b4',
                     'metier': 'I1408',
                     'name': 'Rapprochement des accessoires déposés et '
                             'restitués',
                     'members': {'restitution.py': '5a3afc346345e087f87fd1eec2b13b87196cb25794aa278a2834e717c8d47547'},
                     'labels': ['Premier registre CSV',
                                'Second registre CSV',
                                'Rapport JSON (nouveau)'],
                     'args': ['{0}', '{1}', '--sortie', '{2}']},
 'transmissions': {'id': 'METIER-FLUX-METIERS-LOT-23-TRANSMISSIONS-MENUISERIE-RC1',
                   'sha': '7b87aea6bf0936701df738340dea9dd9299d7f62f99f5644e3bd38c327ba5383',
                   'metier': 'F1607',
                   'name': 'Contrôle des accusés de réception par révision et '
                           'service',
                   'members': {'transmissions.py': 'baa9ee3c11f255a86e56ec87a361fe89041edff22f55e87b8ed62d4e5e938e2a'},
                   'labels': ['Premier registre CSV',
                              'Second registre CSV',
                              'Rapport JSON (nouveau)'],
                   'args': ['{0}', '{1}', '--sortie', '{2}']},
 'catalogue_canaux': {'id': 'METIER-FLUX-METIERS-LOT-24-CATALOGUE-AMEUBLEMENT-RC1',
                      'sha': '8e27f4694d2ea74008e07553de74def2b698f5e14d5d63a3e5c005c024f6c573',
                      'metier': 'H2219',
                      'name': 'Contrôle des variantes de mobilier diffusées '
                              'par canal',
                      'members': {'catalogue.py': '491982b5d917a5d67f05377b241d57e4b459cc0ccad224e724b9bd980987742f'},
                      'labels': ['Premier registre CSV',
                                 'Second registre CSV',
                                 'Rapport JSON (nouveau)'],
                      'args': ['{0}', '{1}', '--sortie', '{2}']}})
PROFILES.update({'portfolio_motion': {'id': 'METIER-FLUX-METIERS-LOT-25-PILOTAGE-VENTES-RC1',
                      'sha': '8084ad6a4e8f476fa210f35249de4cae940a9556911fff0867da71a7a0ab5c7f',
                      'metier': 'D1417',
                      'name': 'Analyse des mouvements du portefeuille '
                              'commercial',
                      'members': {'portefeuille.py': '2fcc652e9319a7342cc4889a93f0c552944900a6e73b86f6f4371fd2133a03c5'},
                      'labels': ['Instantané JSON antérieur',
                                 'Instantané JSON récent',
                                 'Rapport JSON (nouveau)'],
                      'args': ['{0}', '{1}', '--sortie', '{2}']},
 'correction_history': {'id': 'METIER-FLUX-METIERS-LOT-27-REVUE-CORRECTIONS-PELLICULAGE',
                        'sha': '69d0c5de61491be221193ef95579692b38ce151df617fe63899e2b1fb21edb9a',
                        'metier': 'E1314',
                        'name': 'Suivi des corrections documentaires par lot '
                                'et échéance',
                        'members': {'corrections.py': 'd0e77281e6cfb19e19cf26671169db8be4f93fe9b1ea4faf862db302427ceaf1'},
                        'labels': ['Registre corrections CSV',
                                   'Journal des événements CSV',
                                   'Date de revue AAAA-MM-JJ',
                                   'Rapport JSON (nouveau)'],
                        'args': ['--corrections',
                                 '{0}',
                                 '--journal',
                                 '{1}',
                                 '--au',
                                 '{2}',
                                 '--rapport',
                                 '{3}']},
 'campaign_visas': {'id': 'METIER-FLUX-METIERS-LOT-28-REVUE-CAMPAGNE',
                    'sha': 'bf091ae959218eb93fb2cec2c784fa4443dce3055c490d114a75942d0046a38b',
                    'metier': 'E1109',
                    'name': 'Contrôle des visas et créneaux de campagnes',
                    'members': {'campagne.py': '554862bbbc40d03aa27c8b021344f91c383eabd488007cc49dfac9ba5e734bf3'},
                    'labels': ['Planning CSV',
                               'Registre des visas CSV',
                               'Rapport JSON (nouveau)'],
                    'args': ['--planning',
                             '{0}',
                             '--visas',
                             '{1}',
                             '--rapport',
                             '{2}']}})
PROFILES.update({'campaign_metrics': {'id': 'METIER-FLUX-METIERS-LOT-30-M1716',
                      'sha': 'eaafb5ce2f49382324280042cc12414f6bb0b4d2bb37cb966c67ea18602e784e',
                      'metier': 'M1716',
                      'name': 'Contrôle du périmètre et des compteurs de '
                              'campagne',
                      'members': {'mesures.py': '163de6b1ad5848130d81fc8fe2ba88d399d00cabfb0e6203376b0a3c92f98ea1',
                                  'importer.py': '9188634d40e57158e7ce48d9d33d5a2202ced7442f6e72e9c770ba0f6d4ab798'},
                      'labels': ['Plan CSV',
                                 'Relevé CSV',
                                 'Rapport JSON (nouveau)'],
                      'args': ['--plan',
                               '{0}',
                               '--releve',
                               '{1}',
                               '--rapport',
                               '{2}']},
 'acceptance_coverage': {'id': 'METIER-FLUX-METIERS-LOT-31-M1881',
                         'sha': 'cad1e0d5fc10dc91614f87e3125956ba3c1a83ec500831bc9505e0435a04a903',
                         'metier': 'M1881',
                         'name': 'Couverture de recette fonctionnelle par '
                                 'exigence et révision',
                         'members': {'recette_produit.py': 'a8ae8ff174dcbc93eeef479ecaa1f341f0485df309a3349c05b178d5481f0afc',
                                     'importer.py': '9188634d40e57158e7ce48d9d33d5a2202ced7442f6e72e9c770ba0f6d4ab798'},
                         'labels': ['Plan CSV',
                                    'Relevé CSV',
                                    'Rapport JSON (nouveau)'],
                         'args': ['--plan',
                                  '{0}',
                                  '--releve',
                                  '{1}',
                                  '--rapport',
                                  '{2}']},
 'timing_sequences': {'id': 'METIER-FLUX-METIERS-LOT-33-L1304',
                      'sha': 'fa6299de31a8b7a51fb835bea1a2158291a64e4ab72e4d4cf08e673eb11de6a9',
                      'metier': 'L1304',
                      'name': 'Contrôle des minutages déclarés par séquence',
                      'members': {'minutage.py': '34618bc3cf59e5e7d3c988e776367d925d70d13343ef7d356c1cfac693082df4',
                                  'importer.py': '9188634d40e57158e7ce48d9d33d5a2202ced7442f6e72e9c770ba0f6d4ab798'},
                      'labels': ['Plan CSV',
                                 'Relevé CSV',
                                 'Rapport JSON (nouveau)'],
                      'args': ['--plan',
                               '{0}',
                               '--releve',
                               '{1}',
                               '--rapport',
                               '{2}']}})
COMMA_REPORTS=('sav_accessoires','transmissions','catalogue_canaux')
PROFILES.update({'document_reviews': {'id': 'METIER-FLUX-METIERS-LOT-32-H1227',
                      'sha': '3a6a9b9a48924f40b000ce8db4b5d1b06d5c5464e336191cf7acaa6f917467fd',
                      'metier': 'H1227',
                      'name': 'Suivi des avis de lecteurs par version '
                              'documentaire',
                      'members': {'revues.py': 'eb8036eef18b47df7014ed2da8219139f7d3c7ed68e9abc9e19b44b1e2d1a358',
                                  'importer.py': '9188634d40e57158e7ce48d9d33d5a2202ced7442f6e72e9c770ba0f6d4ab798'},
                      'labels': ['Plan des lecteurs CSV',
                                 'Registre des avis CSV',
                                 'Rapport JSON (nouveau)'],
                      'args': ['--plan',
                               '{0}',
                               '--releve',
                               '{1}',
                               '--rapport',
                               '{2}']},
 'transfer_receipts': {'id': 'METIER-FLUX-METIERS-LOT-32-I1303',
                       'sha': 'b973a81541f3431e8075203f1172ee419aa7596979cebe3d601cc5593d27770a',
                       'metier': 'I1303',
                       'name': 'Contrôle des réceptions de transferts par site',
                       'members': {'transferts.py': '3e9d5145733c97fffd48cdfe0d4b4e98d54f5c8a7394ba82ae94433c2248c7d8',
                                   'importer.py': '9188634d40e57158e7ce48d9d33d5a2202ced7442f6e72e9c770ba0f6d4ab798'},
                       'labels': ['Bordereaux de départ CSV',
                                  'Réceptions déclarées CSV',
                                  'Rapport JSON (nouveau)'],
                       'args': ['--plan',
                                '{0}',
                                '--releve',
                                '{1}',
                                '--rapport',
                                '{2}']},
 'return_appointments': {'id': 'METIER-FLUX-METIERS-LOT-32-I1637',
                         'sha': '1ad5335a1f6e6f54470d4e84e4ad82826e76e55614a79d43d45fc10289256c71',
                         'metier': 'I1637',
                         'name': 'Contrôle des dates de restitution annoncées '
                                 'et confirmées',
                         'members': {'rendezvous.py': 'dba9315ff32b719ed5322df2d07e5e65c719dccd9fd2344c3a213408815152c5',
                                     'importer.py': '9188634d40e57158e7ce48d9d33d5a2202ced7442f6e72e9c770ba0f6d4ab798'},
                         'labels': ['Engagements de restitution CSV',
                                    'Confirmations CSV',
                                    'Rapport JSON (nouveau)'],
                         'args': ['--plan',
                                  '{0}',
                                  '--releve',
                                  '{1}',
                                  '--rapport',
                                  '{2}']}})
SEMICOLON_REPORTS=('correction_history','campaign_visas','campaign_metrics','acceptance_coverage','timing_sequences','document_reviews','transfer_receipts','return_appointments')
JSON_REPORTS=COMMA_REPORTS+('portfolio_motion',)+SEMICOLON_REPORTS
REV='metier-deep1'
# These exact helpers wrote csv.writer CRLF through text-mode default newline
# translation, which adds a second CR on Windows. The source archives and
# earlier candidates remain immutable; only the affected helpers are revised.
NEWLINE_FIXES={
 'accueil':('loisirs.py','0f4759eefa3fe3478480bf4050516863834fe0eb747a35f30a51bdef928d5ed3'),
 'remises':('bijouterie.py','3438e0b54956078a043068245ada573de4836cc2c655fc073fa1f80ece05fa0b'),
 'photo':('dossiers.py','ebc3410fb9a3109d208140f7e5782e488fa341792d95c7d16a01fecfa3238248'),
 'service':('evenements.py','66c51c7d9eba24a9d3b535f6a91b00ffa09757b60e6a5dafdf8b7bf0900cb420'),
 'projection':('projection.py','0450b30f24ec5360e0e2e946b4dcb79b53325598b8faaac3bff4b5ad805d21f2'),
}
OLD_NEWLINE=b'encoding="utf-8",delete=False'
NEW_NEWLINE=b'encoding="utf-8",newline="",delete=False'
def revision(name):return 'metier-deep2' if name in NEWLINE_FIXES else REV

def fix_member(name,filename,data):
    fix=NEWLINE_FIXES.get(name)
    if fix is None or filename!=fix[0]:return data
    if data.count(OLD_NEWLINE)!=1:raise ValueError('unexpected newline patch source')
    result=data.replace(OLD_NEWLINE,NEW_NEWLINE)
    if recovery.sha(result)!=fix[1]:raise ValueError('newline patch integrity')
    return result

def candidate_members(name):
    approved={Path(n).name:h for n,h in PROFILES[name]['members'].items()}
    if name in NEWLINE_FIXES:
        filename,digest=NEWLINE_FIXES[name]
        if filename not in approved:raise ValueError('newline patch source missing')
        approved[filename]=digest
    return approved

SKUS={'location':'FLUX-METIER-D1234-PARC-RESERVATIONS-V1',
      'fonds':'FLUX-METIER-K1601-RELATIONS-NOTICES-V1',
      'accueil':'FLUX-METIER-G1414-COUVERTURE-GUICHETS-V1','remises':'FLUX-METIER-B1605-CYCLE-REMISES-V1','photo':'FLUX-METIER-E1208-LIVRABLES-PHOTO-V1','bat':'FLUX-METIER-E1308-EMPREINTES-PDF-V1'}
SKUS.update({'architecte':'FLUX-METIER-F1101-REGISTRE-REMISE-V1','service':'FLUX-METIER-G1613-ACCORDS-SERVICE-V1','projection':'FLUX-METIER-E1213-VERSIONS-SEANCES-V1'})
SKUS.update({'sav_accessoires': 'FLUX-METIER-I1408-ACCESSOIRES-SAV-V1', 'transmissions': 'FLUX-METIER-F1607-ACCUSES-SERVICES-V1', 'catalogue_canaux': 'FLUX-METIER-H2219-CATALOGUE-CANAUX-V1'})
DESCRIPTIONS={'sav_accessoires': 'Compare les accessoires déposés et restitués par ticket. Détecte les manques, excédents et reçus attribués à plusieurs dossiers.', 'transmissions': 'Rapproche les révisions attendues des derniers accusés de réception de chaque service, et repère les accusés retirés, manquants ou associés à une autre version.', 'catalogue_canaux': 'Compare le plan de diffusion du mobilier aux exports par canal. Signale les références absentes, retirées mais encore présentes et les révisions divergentes.'}
SKUS.update({'portfolio_motion': 'FLUX-METIER-D1417-MOUVEMENTS-PORTEFEUILLE-V1', 'correction_history': 'FLUX-METIER-E1314-CORRECTIONS-LOTS-V1', 'campaign_visas': 'FLUX-METIER-E1109-VISAS-CRENEAUX-V1'})
DESCRIPTIONS.update({'portfolio_motion': 'Compare deux instantanés de portefeuille commercial, distingue les clôtures, réouvertures, changements d’étape et références absentes du second export sans les interpréter comme des ventes.', 'correction_history': 'Reconstitue l’état des corrections documentaires à une date choisie, repère celles rouvertes ou en retard, les clôtures hors délai et les événements sans dossier.', 'campaign_visas': 'Compare le planning de campagne aux versions et fenêtres de validation autorisées par support et canal. Identifie les visas absents, expirés, divergents et les conflits de créneaux sans publier.'})
SKUS.update({'campaign_metrics': 'FLUX-METIER-M1716-COMPTEURS-CAMPAGNE-V1', 'acceptance_coverage': 'FLUX-METIER-M1881-COUVERTURE-RECETTE-V1', 'timing_sequences': 'FLUX-METIER-L1304-MINUTAGE-SEQUENCES-V1'})
DESCRIPTIONS.update({'campaign_metrics': 'Rapproche les fenêtres de mesure prévues et les compteurs relevés par campagne et canal. Identifie les mesures absentes, incohérentes et hors périmètre avant de présenter un taux comparable.', 'acceptance_coverage': 'Rapproche les cas de recette prévus et leurs résultats déclarés : cas non exécutés, versions obsolètes, échecs et cas hors périmètre sont distingués avant toute validation.', 'timing_sequences': 'Compare les intervalles prévus aux minutages effectivement relevés par séquence. Repère les débuts trop précoces, fins tardives et séquences absentes ou hors feuille.'})
SKUS.update({'document_reviews': 'FLUX-METIER-H1227-AVIS-LECTEURS-V1', 'transfer_receipts': 'FLUX-METIER-I1303-RECEPTIONS-SITES-V1', 'return_appointments': 'FLUX-METIER-I1637-CONFIRMATIONS-RESTITUTION-V1'})
DESCRIPTIONS.update({'document_reviews': 'Compare les lecteurs attendus, la révision du document et les avis déclarés. Distingue les retours manquants, les réserves, les demandes de relecture et les avis sur une version obsolète.', 'transfer_receipts': 'Rapproche les bordereaux de transfert des réceptions déclarées. Signale la réception absente, le site divergent, les dates incohérentes et les réceptions non référencées.', 'return_appointments': 'Compare les engagements de restitution et les confirmations déclarées. Distingue les dates avancées ou repoussées, les propositions, les annulations et les révisions obsolètes.'})
LAUNCHER='''import subprocess,sys
from pathlib import Path
LABELS={labels!r}
ARGS={args!r}
ENTRY={entry!r}
def main():
    try:
        values=[input(label+" : ").strip().strip('"') for label in LABELS]
        if not all(values):return 2
        if not Path(values[0]).is_file() or not Path(values[1]).is_file():return 2
        dest=Path(values[-1])
        if dest.exists() or dest.is_symlink():return 2
        cmd=[sys.executable,"-X","utf8","-B",str(Path(__file__).resolve().parent/ENTRY),*[s.format(*values) for s in ARGS]]
        return subprocess.run(cmd,check=False).returncode
    except (OSError,ValueError,EOFError):
        print("Vérifiez les fichiers et le nom du nouveau rapport.",file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
'''
JSON_LAUNCHER=LAUNCHER.replace('dest=Path(values[-1])','if any(Path(v).stat().st_size>8*1024*1024 for v in values[:2]):return 2\n        dest=Path(values[-1])')
DIRECTORY_LAUNCHER=LAUNCHER.replace('not Path(values[1]).is_file()','not Path(values[1]).is_dir()')
GUIDES={
 'location':('materiel;disponibilite','dossier;materiel;debut;fin;etat;kit_pret','Données déclarées : disponibilite=disponible/indisponible ; etat=reserve/sorti/rendu/annule ; kit_pret=oui/non. Dates locales au même fuseau, pas de modification de réservation.'),
 'fonds':('notice','source;cible;relation','Relations : cite, annexe, remplace. Un identifiant stable par notice. Le rapport ne lit pas les documents et n’effectue aucune modification.'),
 'accueil':('jour;guichet;debut;fin;objectif','jour;guichet;debut;fin;equipe_id','Dates AAAA-MM-JJ, horaires HH:MM même journée, effectif anonymisé stable. La couverture est une revue administrative des tableaux déclarés, pas une décision de sécurité ni de capacité.'),
}
GUIDES.update({
 'remises':('dossier;depot;echeance;recepisse','mouvement;dossier;etape;date;bordereau','Étapes vers_atelier, retour_atelier, remis. Un mouvement unique par référence ; date civile et identifiants anonymes. Le rapport n’authentifie ni ne valorise aucun bijou.'),
 'photo':('seance;serie;minimum','seance;serie;prise;revision;etat','Dernière révision par prise ; etat=livree, retenue, a_revoir, ecartee. Contrôle déclaratif des identifiants et minimum à livrer ; aucune image lue ni droit constaté.'),
 'bat':('dossier;piece;indice;sha256','', 'Le second chemin est un dossier de PDF nommé dossier--piece--indice.pdf, pas un CSV. SHA256 des versions approuvées obtenu au préalable ; contrôle des octets uniquement, aucune inspection visuelle ni validation du BAT.'),
})
GUIDES.update({
 'architecte':('reference;indice_attendu;relecture_exigee','reference;indice_propose;indice_relu;bordereau','Les identifiants sont déclaratifs. Relecture exigée oui/non, indice relu et bordereau facultatifs. Ne valide aucun plan, ne diffuse aucun fichier.'),
 'service':('evenement;date;indice;convives;programme','evenement;date;indice;portions;accord','Dates de période civiles incluses ; programme prevu/annule ; accord confirme/provisoire. Revue des déclarations, ne passe aucune commande et ne garantit pas des quantités alimentaires.'),
 'projection':('seance;film;support;indice;audio;sous_titres','support;film;indice;audio;sous_titres;disponibilite','Langues ISO/BCP47 simples, sous-titres aucun/inconnu, disponibilité declare_disponible/indisponible/inconnue. Ne lit ni ne transmet aucun fichier audiovisuel.'),
})
GUIDES.update({'sav_accessoires': ('ticket,code,quantite',
                     'ticket,code,quantite,recu',
                     'Identifiants anonymes en majuscules, quantité entière de '
                     '1 à 9999 ; un reçu peut concerner un seul ticket. '
                     'Vérifie uniquement les déclarations, sans diagnostic ni '
                     'décision de garantie.'),
 'transmissions': ('dossier,document,service,revision',
                   'dossier,document,service,revision,sequence,statut',
                   'Codes anonymes en majuscules ; statut ACCUSE ou RETIRE ; '
                   'séquence positive unique par remise. Contrôle les '
                   'déclarations, sans transmission ni validation technique.'),
 'catalogue_canaux': ('collection,variante,canal,etat,revision',
                      'collection,variante,canal,revision',
                      'Codes anonymes en majuscules ; plan ACTIF ou RETIRE, '
                      'une seule ligne par collection/variante/canal. Revue '
                      'des déclarations ; aucune modification de catalogue ni '
                      'diffusion.')})
GUIDES.update({'portfolio_motion': ('',
                      '',
                      'Même périmètre anonyme et dates distinctes croissantes. '
                      'États OUVERT/GAGNE/PERDU ; étapes '
                      'DECOUVERTE/PROPOSITION/NEGOCIATION uniquement pour les '
                      'dossiers ouverts. Aucune action sur les personnes ou le '
                      'CRM.'),
 'correction_history': ('correction;lot;echeance',
                        'correction;date;sequence;etat',
                        'Dates civiles, événements avec séquence et état '
                        'ouverte/close/rouverte. Revue à date déclarée, '
                        'événements ultérieurs ignorés. Aucun contrôle '
                        'technique du procédé ni action sur le lot.'),
 'campaign_visas': ('publication;support;canal;version;creneau',
                    'support;canal;version;debut;fin',
                    'Horodatages UTC AAAA-MM-JJTHH:MMZ, fenêtre début inclus '
                    'et fin exclue. Un visa par support et canal ; contrôle '
                    'déclaratif des versions et conflits de créneaux sans '
                    'aucune diffusion.')})
GUIDES.update({'campaign_metrics': ('campagne;canal;date_debut;date_fin',
                      'campagne;canal;date_debut;date_fin;expositions;clics',
                      'Dates AAAA-MM-JJ, compteurs entiers déclarés, un couple '
                      'campagne/canal unique. Le ratio clics/expositions en '
                      'points de base n’est calculé que pour une période '
                      'comparable et des compteurs cohérents. Aucune connexion '
                      'publicitaire ni estimation.'),
 'acceptance_coverage': ('exigence;cas;revision',
                         'exigence;cas;revision;resultat',
                         'Un couple exigence/cas unique. Résultat '
                         'reussi/echoue/bloque. Vérifie les preuves de recette '
                         'déclarées et la version, sans exécuter ni certifier '
                         'les tests.'),
 'timing_sequences': ('sequence;debut_min_s;fin_max_s',
                      'sequence;debut_releve_s;fin_releve_s',
                      'Bornes en secondes entières de même origine temporelle. '
                      'Un identifiant de séquence unique, début strictement '
                      'inférieur à fin. Ne lit ni ne modifie les médias.')})
GUIDES.update({'document_reviews': ('document;lecteur;revision',
                      'document;lecteur;revision;avis',
                      'Un couple document/lecteur unique. Avis '
                      'lu/reserve/relecture, version attendue exacte. Le '
                      'rapport récapitule la couverture sans envoyer ni '
                      'valider de documents.'),
 'transfer_receipts': ('transfert;source;site_attendu;date_depart',
                       'transfert;site_recepteur;date_recue',
                       'Un identifiant de transfert unique, sites distincts et '
                       'dates AAAA-MM-JJ. Écarts déclarés, sans transfert de '
                       'matériel ni modification de stock.'),
 'return_appointments': ('dossier;date_annoncee;revision_engagement',
                         'dossier;date_confirmee;revision_engagement;confirmation',
                         'Dates AAAA-MM-JJ, dossier unique, confirmation '
                         'confirmee/proposee/annulee. Aucun rendez-vous n’est '
                         'créé, modifié ou envoyé.')})
def build(raw,name,inspect,privacy):
    p=PROFILES[name]
    if recovery.sha(raw)!=p['sha']:raise ValueError('original SHA mismatch')
    approved=recovery.registry(Path(recovery.__file__).with_name('heritage-register.json'))
    if approved.get(p['id'])!=p['sha']:raise ValueError('original not registered')
    selected={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        inspect(z);privacy(z)
        if z.testzip():raise ValueError('original ZIP corrupt')
        for member,h in p['members'].items():
            data=z.read(member)
            if recovery.sha(data)!=h:raise ValueError('member SHA mismatch')
            n=Path(member).name
            if n in selected:raise ValueError('member collision')
            selected[n]=fix_member(name,n,data)
    guide=GUIDES[name]
    new={
      'FLUX-START-WINDOWS.bat':deep.START,
      'FLUX-LANCER.py':(DIRECTORY_LAUNCHER if name=='bat' else JSON_LAUNCHER if name in JSON_REPORTS else LAUNCHER).format(labels=p['labels'],args=p['args'],entry=next(iter(selected))).encode('utf8'),
      'FLUX-GUIDE-FR.txt':(p['name']+' — FLUX / '+p['metier']+'\nDécompresser. Ouvrir FLUX-START-WINDOWS.bat avec Python 3.12. Fournir deux exports CSV UTF-8 séparés par des points-virgules (voir les en-têtes modèles), puis un nom de rapport inédit. '+guide[2]+'\nLes sources restent inchangées. Aucun paiement, aucune action externe. Qualification technique, pas licence commerciale.\n').encode('utf8'),
      'MODELE-A.csv':(guide[0]+'\n').encode('utf-8-sig'),
      'MODELE-B.csv':(guide[1]+'\n').encode('utf-8-sig'),
      'FLUX-FILIATION.json':recovery.canonical({'id':p['id'],'metier':p['metier'],'revision':revision(name),'original_sha256':p['sha'],'original_members':p['members'],'payment_enabled':False}),
    }
    if name in NEWLINE_FIXES:
        new['FLUX-FILIATION.json']=recovery.canonical({'id':p['id'],'metier':p['metier'],'revision':revision(name),'original_sha256':p['sha'],'original_members':p['members'],'candidate_members':candidate_members(name),'payment_enabled':False})
        new['FLUX-GUIDE-FR.txt']=new['FLUX-GUIDE-FR.txt'].replace('Les sources restent inchangées.'.encode('utf8'),'L’archive d’origine reste inchangée.'.encode('utf8'))+('Révision 2 : fins de lignes CSV corrigées pour Windows, archive d’origine conservée.\n').encode('utf8')
    if name in COMMA_REPORTS:
        new['FLUX-GUIDE-FR.txt']=(p['name']+' — FLUX / '+p['metier']+'\nDécompresser. Ouvrir FLUX-START-WINDOWS.bat avec Python 3.12. Fournir deux exports CSV UTF-8 séparés par des virgules (8 Mio maximum chacun, 50 000 lignes par registre), puis le chemin d’un nouveau rapport JSON. '+guide[2]+'\nLes fichiers sources restent inchangés. Aucun paiement, aucune action externe. Qualification technique, pas licence commerciale.\n').encode('utf8')
    if name in SEMICOLON_REPORTS:
        new['FLUX-GUIDE-FR.txt']=(p['name']+' — FLUX / '+p['metier']+'\nDécompresser. Ouvrir FLUX-START-WINDOWS.bat avec Python 3.12. Fournir deux exports CSV UTF-8 séparés par des points-virgules (8 Mio maximum chacun, 100 000 lignes par registre), '+('une date de revue, ' if name=='correction_history' else '')+'puis le chemin d’un nouveau rapport JSON. '+guide[2]+'\nLes fichiers sources restent inchangés. Aucun paiement, aucune action externe. Qualification technique, pas licence commerciale.\n').encode('utf8')
    if name=='portfolio_motion':
        new['FLUX-GUIDE-FR.txt']=(p['name']+' — FLUX / '+p['metier']+'\nDécompresser. Ouvrir FLUX-START-WINDOWS.bat avec Python 3.12. Fournir deux instantanés JSON de 8 Mio maximum chacun (50 000 lignes par instantané), puis le chemin d’un nouveau rapport JSON. '+guide[2]+'\nLes fichiers sources restent inchangés. Aucun paiement, aucune action externe. Qualification technique, pas licence commerciale.\n').encode('utf8')
        for label,day,stage in [('A','2026-12-24','DECOUVERTE'),('B','2026-12-25','PROPOSITION')]:
            new.pop('MODELE-'+label+'.csv')
            new['MODELE-'+label+'.json']=recovery.canonical({'perimetre':'EXEMPLE','jour':day,'lignes':[{'id':'DOSSIER-1','etat':'OUVERT','etape':stage}]})
    if name=='bat':
        new['FLUX-GUIDE-FR.txt']=(p['name']+' — FLUX / '+p['metier']+'\nDécompresser. Ouvrir FLUX-START-WINDOWS.bat avec Python 3.12. Fournir le registre CSV UTF-8 séparé par des points-virgules, le dossier PDF puis un nom de rapport CSV inédit. '+guide[2]+'\nLe registre et les fichiers sources restent inchangés. Aucun paiement, aucune action externe. Qualification technique, pas licence commerciale.\n').encode('utf8')
        new.pop('MODELE-B.csv')
    if set(selected)&set(new):raise ValueError('candidate collision')
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for n,b in sorted({**selected,**new}.items()):
            info=zipfile.ZipInfo(n,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
    data=out.getvalue()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        inspect(z);privacy(z)
        if z.testzip() or any(z.read(n)!=b for n,b in selected.items()):raise ValueError('source changed')
    return data

def qualify(data,name,inspect,privacy):
    p=PROFILES[name]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d).resolve();work=root/'modules';work.mkdir();guard=root/'offline';guard.mkdir();(guard/'sitecustomize.py').write_bytes(baseline.GUARD)
        env=deep.child_env(root);env['PYTHONPATH']=str(guard)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            inspect(z);privacy(z);allowed=candidate_members(name)
            if z.testzip() or any(recovery.sha(z.read(n))!=h for n,h in allowed.items()):raise ValueError('source invalid')
            for n in z.namelist():
                if Path(n).name!=n:raise ValueError('unexpected path')
                (work/n).write_bytes(z.read(n))
        a,b,bad,args,validate,n,m=workloads.WORKLOADS[name](root)
        out=root/('rapport avec espaces.json' if name in JSON_REPORTS else 'rapport avec espaces.csv');invalid=root/('refus.json' if name in JSON_REPORTS else 'refus.csv');files=[a,bad,*work.iterdir(),*(list(b.iterdir()) if name=='bat' else [b])]
        before={x:recovery.sha(x.read_bytes()) for x in files}
        original_listing=set(b.iterdir()) if name=='bat' else None
        def run(bb,dst,first=a):
            vals=[str(first),str(bb)]
            if name=='location':vals.append('2026-01-01T12:00')
            if name=='remises':vals.append('2026-01-15')
            if name=='correction_history':vals.append('2026-12-25')
            if name=='service':vals.extend(('2026-01-01','2026-01-31'))
            vals.append(str(dst))
            return subprocess.run([sys.executable,'-X','utf8','-B',str(work/'FLUX-LANCER.py')],input='\n'.join(vals)+'\n',cwd=work,env=env,capture_output=True,encoding='utf8',timeout=30)
        t=time.perf_counter();r=run(b,out);ms=int((time.perf_counter()-t)*1000)
        if r.returncode or not out.is_file():raise failure.test_failure('launcher_failed',r.stderr)
        try:validate(out)
        except AssertionError:raise ValueError('independent report mismatch') from None
        h=recovery.sha(out.read_bytes())
        if run(b,out).returncode!=2 or recovery.sha(out.read_bytes())!=h:raise ValueError('overwrite guard')
        if (run(b,invalid,bad) if name=='bat' else run(bad,invalid)).returncode!=2 or invalid.exists():raise ValueError('invalid input')
        if any(recovery.sha(x.read_bytes())!=v for x,v in before.items()) or (original_listing is not None and set(b.iterdir())!=original_listing):raise ValueError('source input changed')
        return {'candidate_sha256':recovery.sha(data),'input_rows':n,'output_rows':m,'runtime_ms':ms,'checks':6,'windows':os.name=='nt','payment_enabled':False}

SPECS={'location':(5800,6134),'fonds':(12000,8000),'accueil':(4000,1665),'remises':(5200,3200),'photo':(5160,1320),'bat':(2533,1332)}
SPECS.update({'architecte':(3280,2080),'service':(3330,2580),'projection':(3300,2400)})
SPECS.update({'sav_accessoires':(5400,3000),'transmissions':(6000,2400),'catalogue_canaux':(5400,2400)})
SPECS.update({'portfolio_motion':(7000,3500),'correction_history':(6000,3000),'campaign_visas':(5000,3000)})
SPECS.update({'campaign_metrics':(5000,3000),'acceptance_coverage':(5000,3000),'timing_sequences':(4000,2500)})
SPECS.update({'document_reviews':(5000,3000),'transfer_receipts':(5000,3000),'return_appointments':(5600,3200)})
ALERT_COUNTS={name:spec[1] for name,spec in SPECS.items()}
ALERT_COUNTS.update({'photo':1080,'bat':1092,'service':2130,'projection':2100,'correction_history':2500,'campaign_visas':2000,'campaign_metrics':2500,'acceptance_coverage':2500,'timing_sequences':2000,'document_reviews':2500,'transfer_receipts':2500,'return_appointments':2800})

def records(state):
    p=Path(state)/'metier-deep-status.json'
    try:
        if p.is_symlink() or p.stat().st_size>max(10000,1500*len(PROFILES)):return {}
        doc=json.loads(p.read_bytes())
        return doc['products'] if doc.get('revision')==1 and isinstance(doc.get('products'),dict) else {}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return {}

def tick(state,checkout,settings,inspect,privacy):
    """One exact historical candidate, no additional workload outside the existing turn."""
    import factory_control as control
    import archive_key_windows as keys
    if os.name!='nt' or os.environ.get('GITHUB_ACTIONS')=='true' or not control.enabled(settings,'inventory_and_publication'):return False
    state=Path(state).resolve()
    snap=control.resource_snapshot(state)
    if (snap.get('available_memory_bytes') or 0)<3*control.GIB or snap.get('disk_free_bytes',0)<2*control.GIB:return False
    stage=keys.private_path(control.private_staging_root(state,checkout)[0].parent/'heritage-recovery')
    statuses=records(state)
    diagnostic=failure.diagnostic_candidate(statuses,PROFILES,int(time.time()))
    for name,p in sorted(PROFILES.items(),key=lambda x:(x[0]!=diagnostic,x[0] in statuses,statuses.get(x[0],{}).get('updated_at',0),x[0])):
        original=keys.private_path(stage/'originals'/(p['id']+'.zip'))
        candidate=keys.private_path(stage/'metier-deep'/(p['id']+'-'+revision(name)+'.zip'))
        if not original.is_file():continue
        prior=statuses.get(name,{});now=int(time.time())
        if name!=diagnostic and prior.get('status')=='review_required' and prior.get('candidate_revision',REV)==revision(name) and 0<=now-prior.get('updated_at',0)<86400:continue
        try:
            raw=keys.bounded(original,recovery.MAX)
            if recovery.sha(raw)!=p['sha']:raise ValueError('original SHA mismatch')
            if prior.get('status')=='technical_passed' and prior.get('original_sha256')==p['sha'] and candidate.is_file() and recovery.sha(keys.bounded(candidate,recovery.MAX))==prior.get('candidate_sha256'):continue
            data=build(raw,name,inspect,privacy);proof=qualify(data,name,inspect,privacy)
            if not proof['windows'] or (proof['input_rows'],proof['output_rows'])!=SPECS[name]:raise ValueError('Windows proof mismatch')
            if candidate.exists() and recovery.sha(keys.bounded(candidate,recovery.MAX))!=proof['candidate_sha256']:raise ValueError('candidate revision conflict')
            if not candidate.exists():
                try:keys.secure_create(candidate,data)
                except FileExistsError:pass
            if recovery.sha(keys.bounded(candidate,recovery.MAX))!=proof['candidate_sha256'] or recovery.sha(keys.bounded(original,recovery.MAX))!=p['sha']:raise ValueError('original or candidate changed')
            statuses[name]={'status':'technical_passed','original_sha256':p['sha'],'updated_at':now,'candidate_revision':revision(name),**proof}
        except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError) as e:
            statuses[name]={'status':'review_required','original_sha256':p['sha'],'updated_at':now,'candidate_revision':revision(name),'error':type(e).__name__,'reason':failure.reason(e),**failure.detail(e)}
        diagnostic_time=now if name==diagnostic else prior.get('diagnostic_rechecked_at')
        if type(diagnostic_time) is int:statuses[name]['diagnostic_rechecked_at']=diagnostic_time
        control.atomic_json(state/'metier-deep-status.json',{'revision':1,'products':statuses});return True
    return False

def verified(state,checkout):
    """Verify local original and qualified revision, never trust a naked counter."""
    import factory_control as control
    import archive_key_windows as keys
    state=Path(state).resolve()
    stage=keys.private_path(control.private_staging_root(state,checkout)[0].parent/'heritage-recovery')
    rows=records(state);proofs=[]
    for name,p in PROFILES.items():
        rec=rows.get(name,{})
        try:
            if rec.get('status')!='technical_passed' or rec.get('candidate_revision',REV)!=revision(name) or rec.get('windows') is not True or rec.get('payment_enabled') is not False or rec.get('checks')!=6 or rec.get('original_sha256')!=p['sha']:continue
            if (rec.get('input_rows'),rec.get('output_rows'))!=SPECS[name] or type(rec.get('runtime_ms')) is not int or not 0<=rec['runtime_ms']<=1000000:continue
            original=keys.private_path(stage/'originals'/(p['id']+'.zip'));candidate=keys.private_path(stage/'metier-deep'/(p['id']+'-'+revision(name)+'.zip'))
            if recovery.sha(keys.bounded(original,recovery.MAX))!=p['sha'] or recovery.sha(keys.bounded(candidate,recovery.MAX))!=rec['candidate_sha256']:continue
            proofs.append([name,p['sha'],rec['candidate_sha256'],rec['input_rows'],rec['output_rows'],rec['runtime_ms'],rec['checks']])
        except (OSError,ValueError,TypeError,KeyError):continue
    return proofs

def snapshot(state,now):
    rows=records(state)
    if not rows:return None
    proofs=verified(state,Path(__file__).resolve().parents[2])
    return {'v':1,'kind':'metier_deep_qualification','t':int(now),'passed':len(proofs),'expected':len(PROFILES),'review':sum(isinstance(x,dict) and x.get('status')=='review_required' for x in rows.values()),'receipt':proofs[int(now//900)%len(proofs)] if proofs else None}

def public_profiles():
    return {p['id']:(SKUS[n],p['name'],SPECS[n][0],SPECS[n][1],ALERT_COUNTS[n],'metier_deep') for n,p in PROFILES.items()}

def public_metadata(state,checkout):
    """Public metadata only, for the verified physical archive and exact source."""
    output=[]
    for name,orig,digest,n,rows,ms,checks in verified(state,checkout):
        p=PROFILES[name]
        output.append({'sku':SKUS[name],'title':p['name'],'brand':'LEVIF FLUX','family':'Python','status':'fixture_tested',
                       'payment_enabled':False,'sha256':digest,'occupation_codes':[p['metier']],**({'description':DESCRIPTIONS[name]} if name in DESCRIPTIONS else {}),
                       'technical_evidence':{'kind':'independent_windows_fixture','checks':checks,'input_rows':n,'output_rows':rows,
                                             'alert_rows':ALERT_COUNTS[name],'runtime_ms':ms,'original_sha256':orig,'historical_revision':revision(name)}})
    return output
