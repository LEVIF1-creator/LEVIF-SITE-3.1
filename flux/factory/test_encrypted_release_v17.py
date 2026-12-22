import json,os,shutil,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import factory

@unittest.skipUnless(shutil.which('node'),'Node required for bridge')
class ReleaseBridgeTests(unittest.TestCase):
    def fixture(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        staging=root/'commerce-staging'
        (staging/'archive-tmp').mkdir(parents=True)
        self.env={'FLUX_ENCRYPTED_STAGING_ENABLED':'true','FLUX_ARCHIVE_MASTER_HEX':'a'*64,
                  'FLUX_GITHUB_RELEASE_OWNER':'example','FLUX_GITHUB_RELEASE_REPO':'flux','FLUX_GITHUB_RELEASE_ID':'9',
                  'FLUX_GITHUB_RELEASE_TOKEN':'fixture-not-real','FLUX_CATALOG_TOKEN':'other-fixture',
                  'STRIPE_SECRET_KEY':'other-fixture'}
        self.staging={'local_staging_root':str(staging)}
        self.encrypted={'status':'local_preparation_complete'}
    def test_default_and_partial_activation_never_invoke_cli(self):
        self.fixture()
        for extra in ({},{'FLUX_GITHUB_ENCRYPTED_RELEASE_ENABLED':'true'},{'FLUX_GITHUB_RELEASE_AUTOMATION_ENABLED':'true'}):
            with patch.dict(os.environ,{**self.env,**extra},clear=True),patch('factory.subprocess.run') as call:
                self.assertEqual(factory.encrypted_release_preflight(self.staging,self.encrypted)['status'],'disabled')
                call.assert_not_called()
    def test_preview_has_no_token_or_apply_and_only_counts(self):
        self.fixture()
        report={'status':'preview','counts':{'ready':1},'selected':1,'verified':0,'uploaded':0,'paymentEnabled':False,'catalogueChanged':False}
        with patch.dict(os.environ,{**self.env,'FLUX_GITHUB_RELEASE_PREVIEW':'true'}),patch('factory.subprocess.run',return_value=SimpleNamespace(stdout=json.dumps(report).encode())) as call:
            self.assertEqual(factory.encrypted_release_preflight(self.staging,self.encrypted)['status'],'preview')
            args=call.call_args.args[0];env=call.call_args.kwargs['env']
            self.assertNotIn('--apply',args);self.assertNotIn('FLUX_GITHUB_RELEASE_TOKEN',env)
            self.assertNotIn('FLUX_CATALOG_TOKEN',env);self.assertNotIn('STRIPE_SECRET_KEY',env)
    def test_two_flags_and_dedicated_token_required_for_apply(self):
        self.fixture()
        report={'status':'verified_encrypted_assets','counts':{'ready':1},'selected':1,'verified':1,'uploaded':0,'paymentEnabled':False,'catalogueChanged':False}
        with patch.dict(os.environ,{**self.env,'FLUX_GITHUB_ENCRYPTED_RELEASE_ENABLED':'true','FLUX_GITHUB_RELEASE_AUTOMATION_ENABLED':'true'}),patch('factory.subprocess.run',return_value=SimpleNamespace(stdout=json.dumps(report).encode())) as call:
            result=factory.encrypted_release_preflight(self.staging,self.encrypted)
            self.assertEqual(result['verified'],1);self.assertFalse(result['payment_enabled'])
            self.assertIn('--apply',call.call_args.args[0]);self.assertEqual(call.call_args.kwargs['env']['FLUX_GITHUB_RELEASE_TOKEN'],self.env['FLUX_GITHUB_RELEASE_TOKEN'])
            self.assertNotIn('FLUX_CATALOG_TOKEN',call.call_args.kwargs['env'])
    def test_unsafe_report_and_missing_credentials_defer(self):
        self.fixture()
        with patch.dict(os.environ,{**self.env,'FLUX_GITHUB_ENCRYPTED_RELEASE_ENABLED':'true','FLUX_GITHUB_RELEASE_AUTOMATION_ENABLED':'true','FLUX_GITHUB_RELEASE_TOKEN':''}),patch('factory.subprocess.run') as call:
            self.assertEqual(factory.encrypted_release_preflight(self.staging,self.encrypted)['status'],'awaiting_release_credentials');call.assert_not_called()
        with patch.dict(os.environ,{**self.env,'FLUX_GITHUB_RELEASE_PREVIEW':'true'}),patch('factory.subprocess.run',return_value=SimpleNamespace(stdout=b'{"status":"preview","paymentEnabled":true}')):
            self.assertEqual(factory.encrypted_release_preflight(self.staging,self.encrypted)['status'],'release_preflight_deferred')
