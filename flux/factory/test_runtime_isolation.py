import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import runtime_isolation as iso

class RuntimeIsolationTest(unittest.TestCase):
    def test_isolated_checkout_and_updates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            source.mkdir()
            iso.git(["init", "-b", "main"], source)
            iso.git(["config", "user.email", "test@example.invalid"], source)
            iso.git(["config", "user.name", "Test"], source)
            iso.git(["config", "uploadpack.allowFilter", "true"], source)
            iso.git(["config", "uploadpack.allowAnySHA1InWant", "true"], source)
            factory = source / "flux/factory"
            factory.mkdir(parents=True)
            (factory / "factory.py").write_text("print(1)\n", encoding="utf-8")
            (source / "images").mkdir()
            (source / "images/carickat.txt").write_text("art", encoding="utf-8")
            (source / "index.html").write_text("site", encoding="utf-8")
            iso.git(["add", "."], source)
            iso.git(["commit", "-m", "initial"], source)
            target = root / "isolated"
            first = iso.prepare(target, source.as_uri())
            self.assertEqual({".git", "flux"}, {p.name for p in target.iterdir()})
            self.assertEqual(iso.verify(target), first)
            with self.assertRaises(FileExistsError):
                iso.prepare(target, source.as_uri())
            # Another project can change without advancing the active FLUX runtime.
            (source / "yossy").mkdir()
            (source / "yossy/index.html").write_text("unrelated", encoding="utf-8")
            iso.git(["add", "."], source)
            iso.git(["commit", "-m", "unrelated website update"], source)
            self.assertEqual(iso.sync(target), {"revision": first, "sync": "unchanged"})
            self.assertEqual(iso.verify(target), first)
            self.assertFalse((target / "yossy").exists())
            (factory / "factory.py").write_text("print(2)\n", encoding="utf-8")
            (source / "images/carickat.txt").write_text("updated", encoding="utf-8")
            iso.git(["add", "."], source)
            iso.git(["commit", "-m", "update"], source)
            result = iso.sync(target)
            self.assertNotEqual(first, result["revision"])
            self.assertEqual((target / "flux/factory/factory.py").read_text().strip(), "print(2)")
            self.assertFalse((target / "images").exists())
            self.assertTrue((source / "images/carickat.txt").exists())
            # Simulate unavailable remote; last verified clean checkout remains usable.
            original = iso.git
            def unavailable(args, *a, **kw):
                if args[0] == "fetch":
                    raise subprocess.TimeoutExpired("git", 180)
                return original(args, *a, **kw)
            with patch.object(iso, "git", side_effect=unavailable):
                self.assertEqual(iso.sync(target)["sync"], "offline_cached")
            (target / "flux/factory/factory.py").write_text("local edit", encoding="utf-8")
            with self.assertRaises(ValueError):
                iso.sync(target)

if __name__ == "__main__":
    unittest.main()
