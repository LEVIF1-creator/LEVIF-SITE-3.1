
import unittest
from unittest.mock import patch
from pathlib import Path
import archive_key_windows as m
KEY="ab"*32
class KeyTests(unittest.TestCase):
    def test_explicit_legacy(self):
        self.assertEqual(m.resolve_key(Path("/x"),Path("/y"),{},False),("disabled",None))
        self.assertEqual(m.resolve_key(Path("/x"),Path("/y"),{m.FLAG:"true", m.MASTER: KEY},False),("ready",KEY))
    def test_encryptor_environment_excludes_other_keys_and_preload_flags(self):
        import os
        with patch.dict(os.environ,{"FLUX_CATALOG_TOKEN":"not-a-real-token","STRIPE_SECRET_KEY":"fixture","NODE_OPTIONS":"--require=fixture.js","PATH":"fixture-path"}):
            env=m.crypto_child_env(KEY,Path("/fixture/tmp"))
        self.assertEqual(env[m.MASTER],KEY)
        self.assertEqual(env[m.FLAG],"true")
        self.assertEqual(env["TMPDIR"],str(Path("/fixture/tmp")))
        for k in ("FLUX_CATALOG_TOKEN","STRIPE_SECRET_KEY","NODE_OPTIONS"):
            self.assertNotIn(k,env)
    def test_bad_legacy(self):
        self.assertEqual(m.resolve_key(Path("/x"),Path("/y"),{m.FLAG:"true",m.MASTER:"oops"},False),("awaiting_master_key",None))
    def test_local_ready_and_conflict(self):
        secret,marker=Path("/fixture/master"),Path("/fixture/enabled")
        with patch.object(m,"paths",return_value=(secret,marker)),patch.object(Path,"exists",return_value=True),patch.object(m,"bounded",side_effect=[b"enabled-v1\n",b"fixture"]),patch.object(m,"dpapi",return_value=KEY.encode()),patch.object(m,"validate_binding") as validate:
            self.assertEqual(m.resolve_key(Path("/x"),Path("/y"),{},True),("ready",KEY))
            validate.assert_called_once_with(Path("/y"),KEY)
        with patch.object(m,"paths",return_value=(secret,marker)),patch.object(Path,"exists",return_value=True),patch.object(m,"bounded",side_effect=[b"enabled-v1\n",b"fixture"]),patch.object(m,"dpapi",return_value=KEY.encode()):
            self.assertEqual(m.resolve_key(Path("/x"),Path("/y"),{m.FLAG:"true",m.MASTER:"cd"*32},True),("archive_key_conflict",None))
    def test_dpapi_failure_no_master(self):
        secret,marker=Path("/fixture/master"),Path("/fixture/enabled")
        with patch.object(m,"paths",return_value=(secret,marker)),patch.object(Path,"exists",return_value=True),patch.object(m,"bounded",side_effect=[b"enabled-v1\n",b"fixture"]),patch.object(m,"dpapi",side_effect=ValueError("test")):
            self.assertEqual(m.resolve_key(Path("/x"),Path("/y"),{},True),("awaiting_dpapi_recovery",None))
    def test_bad_binding_no_master(self):
        secret,marker=Path("/fixture/master"),Path("/fixture/enabled")
        with patch.object(m,"paths",return_value=(secret,marker)),patch.object(Path,"exists",return_value=True),patch.object(m,"bounded",side_effect=[b"enabled-v1\n",b"fixture"]),patch.object(m,"dpapi",return_value=KEY.encode()),patch.object(m,"validate_binding",side_effect=ValueError("test")):
            self.assertEqual(m.resolve_key(Path("/x"),Path("/y"),{},True),("awaiting_dpapi_recovery",None))
    def test_partial_config_cannot_activate_via_env(self):
        secret,marker=Path("/fixture/master"),Path("/fixture/enabled")
        with patch.object(m,"paths",return_value=(secret,marker)),patch.object(Path,"exists",new=lambda p:p==secret):
            self.assertEqual(m.resolve_key(Path("/x"),Path("/y"),{m.FLAG:"true",m.MASTER:KEY},True),("awaiting_dpapi_activation",None))
    @unittest.skipUnless(m.os.name=="nt","DPAPI CurrentUser requires Windows")
    def test_real_dpapi_current_user_synthetic(self):
        raw=bytes(range(32))
        protected=m.dpapi(raw,True)
        self.assertNotEqual(protected,raw)
        self.assertEqual(m.dpapi(protected,False),raw)
        tampered=protected[:-1]+bytes([protected[-1]^1])
        with self.assertRaises(ValueError): m.dpapi(tampered,False)
if __name__=="__main__":unittest.main()
