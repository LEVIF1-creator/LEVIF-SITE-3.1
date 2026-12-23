
import unittest
from unittest.mock import patch
from pathlib import Path
import archive_key_windows as m
KEY="ab"*32
class KeyTests(unittest.TestCase):
    def test_confirmed_ui_key_requires_exact_recovery(self):
        self.assertEqual(m.confirmed_key(KEY.upper(),KEY),KEY)
        for a,b in [(KEY,"cd"*32),("not hex","not hex"),(None,KEY),(KEY,None)]:
            with self.assertRaises(ValueError):m.confirmed_key(a,b)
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
    @unittest.skipUnless(m.os.name=="nt","DPAPI CurrentUser requires Windows")
    def test_pending_enrollment_at_cycle_boundary_real_dpapi(self):
        import tempfile,os
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/"state";state.mkdir()
            (state/"commerce-staging").mkdir()
            checkout=Path(m.__file__).resolve().parents[2]
            profile=root/"profile";profile.mkdir()
            with patch.dict(os.environ,{"LOCALAPPDATA":str(profile)}):
                with self.assertRaises(ValueError):m.stage_enable_confirmed(state,checkout,KEY,"cd"*32)
                self.assertFalse(m.pending_path(state).exists())
                self.assertEqual(m.stage_enable_confirmed(state,checkout,KEY.upper(),KEY),"pending_enrollment")
                key,marker=m.paths(state)
                pending=m.pending_path(state)
                self.assertTrue(pending.is_file())
                self.assertNotEqual(pending.read_bytes(),KEY.encode("ascii"))
                self.assertFalse(key.exists());self.assertFalse(marker.exists())
                self.assertEqual(m.resolve_key(state,state/"commerce-staging"),("disabled",None))
                self.assertEqual(m.apply_pending(state,checkout),"archive_key_enrolled")
                self.assertEqual(m.resolve_key(state,state/"commerce-staging"),("ready",KEY))
                self.assertFalse(pending.exists())
                self.assertEqual(m.apply_pending(state,checkout),"no_pending_enrollment")
                with self.assertRaises(ValueError):m.stage_enable(state,checkout)
    @unittest.skipUnless(m.os.name=="nt","DPAPI CurrentUser requires Windows")
    def test_pending_key_conflict_preserves_active_key(self):
        import tempfile,os
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/"state";state.mkdir();target=state/"commerce-staging";target.mkdir()
            profile=root/"profile";profile.mkdir()
            checkout=Path(m.__file__).resolve().parents[2]
            with patch.dict(os.environ,{"LOCALAPPDATA":str(profile)}):
                with patch.object(m,"read_backed_up_key",return_value=KEY):m.stage_enable(state,checkout)
                pending=m.pending_path(state);original=pending.read_bytes()
                with patch.object(m,"read_backed_up_key",return_value="cd"*32):
                    with self.assertRaises(ValueError):m.stage_enable(state,checkout)
                self.assertEqual(pending.read_bytes(),original)
                # Existing archive binding to another key: no activation nor overwrite.
                (target/".archive-master-id").write_text(m.fingerprint("cd"*32)+"\\n",encoding="ascii")
                self.assertEqual(m.apply_pending(state,checkout),"archive_key_enrollment_deferred")
                self.assertTrue(pending.is_file())
                key,marker=m.paths(state);self.assertFalse(key.exists());self.assertFalse(marker.exists())

if __name__=="__main__":unittest.main()
