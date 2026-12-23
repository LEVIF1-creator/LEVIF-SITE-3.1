import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import factory_control as control
import node_runtime as n

class NodeRuntimeTests(unittest.TestCase):
    def make_archive(self,root,exe=b"fixture-node-binary"):
        archive=root/"fixture.zip"
        prefix="node-"+n.VERSION+"-win-x64/"
        with zipfile.ZipFile(archive,"w") as z:
            z.writestr(prefix+"node.exe",exe)
            z.writestr(prefix+"LICENSE","fixture license")
            z.writestr("../never-extracted","not an allowed entry")
        return archive,(hashlib.sha256(archive.read_bytes()).hexdigest(),hashlib.sha256(exe).hexdigest())
    def test_exact_pinned_install_only_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve(); archive,hashes=self.make_archive(root)
            with patch.dict(n.RELEASES,{"x64":hashes}):
                dest=n.extract_verified(archive,root/"runtime","x64")
                self.assertEqual((dest/"node.exe").read_bytes(),b"fixture-node-binary")
                self.assertTrue((dest/"LICENSE").is_file())
                self.assertEqual(sorted(p.name for p in dest.iterdir()),["LICENSE","node.exe"])
                self.assertEqual(n.extract_verified(archive,root/"runtime","x64"),dest)
                (dest/"node.exe").write_bytes(b"existing-invalid")
                with self.assertRaises(ValueError):n.extract_verified(archive,root/"runtime","x64")
                self.assertEqual((dest/"node.exe").read_bytes(),b"existing-invalid")
    def test_bad_zip_hash_or_binary_hash_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();archive,hashes=self.make_archive(root)
            for bad in (("0"*64,hashes[1]),(hashes[0],"0"*64)):
                with patch.dict(n.RELEASES,{"x64":bad}):
                    with self.assertRaises(ValueError):n.extract_verified(archive,root/"runtime","x64")
                    self.assertFalse(n.install_directory(root/"runtime","x64").exists())
    def test_path_present_never_downloads(self):
        with tempfile.TemporaryDirectory() as d,patch.object(n.shutil,"which",return_value="existing-node"),patch.object(n,"download") as download:
            root=Path(d).resolve()
            self.assertEqual(n.prepare(root,root/"checkout",control.defaults(),windows=True),"runtime_path_available")
            self.assertEqual(n.finish_preparation(root,root/"checkout",control.defaults(),"runtime_path_available"),None)
            download.assert_not_called()
    def test_missing_runtime_only_provisions_after_cycle_and_retries_bounded(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve(); checkout=root/"checkout"; checkout.mkdir()
            state=root/"state";state.mkdir()
            with patch.dict(os.environ,{},clear=True),patch.object(n.shutil,"which",return_value=None),patch.object(n,"architecture",return_value="x64"),patch.object(n,"provision") as provision:
                n.prepare(state,checkout,control.defaults(),windows=False)
                provision.assert_not_called()
                self.assertEqual(n.prepare(state,checkout,control.defaults(),windows=True),"runtime_pending")
                provision.assert_not_called()
                n.finish_preparation(state,checkout,dict(control.defaults(),paused=True),"runtime_pending")
                provision.assert_not_called()
                n.finish_preparation(state,checkout,control.defaults(),"runtime_pending")
                provision.assert_called_once()
                self.assertEqual(n.prepare(state,checkout,control.defaults(),windows=True),"runtime_retry_pending")
                n.finish_preparation(state,checkout,control.defaults(),"runtime_pending")
                provision.assert_called_once()
    def test_resume_exact_completed_download(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve(); archive,hashes=self.make_archive(root)
            runtime=root/"runtime";runtime.mkdir();state=root/"state";state.mkdir()
            tmp=runtime/(".download-"+n.VERSION+"-x64");tmp.mkdir()
            (tmp/".flux-runtime-download").write_text(n.VERSION+" x64",encoding="ascii")
            (tmp/"node.zip").write_bytes(archive.read_bytes())
            with patch.dict(n.RELEASES,{"x64":hashes}),patch.object(n,"download") as dl:
                n.provision(state,runtime,"x64",123)
                dl.assert_not_called()
                self.assertTrue(n.verified_node(n.install_directory(runtime,"x64")/"node.exe","x64"))
                self.assertFalse(tmp.exists())
                self.assertEqual(json.loads((state/"node-runtime-status.json").read_text())["status"],"runtime_verified")

if __name__=="__main__":unittest.main()
