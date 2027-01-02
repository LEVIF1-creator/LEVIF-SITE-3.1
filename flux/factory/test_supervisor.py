import os, tempfile, unittest, sys
from pathlib import Path
from unittest.mock import patch
import supervisor, factory_control, factory_desktop, python_runtime

class StartTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.data=Path(self.temp.name).resolve()
        self.exe=Path(sys.executable).resolve().with_name("python.exe")
        self.addCleanup(patch.stopall)
        patch.object(supervisor,"windows",return_value=True).start()
        patch.object(supervisor,"local_runtime",return_value=self.exe).start()

    def start(self):
        return supervisor.main(["--data",str(self.data)])

    def test_existing_task_delegation_no_state_change(self):
        factory_control.save(self.data,factory_control.defaults())
        before=(self.data/"factory-control.json").read_bytes()
        with patch.object(factory_desktop,"start_registered_factory",return_value="start_requested") as start,patch.object(supervisor.subprocess,"call") as child:
            self.assertEqual(self.start(),0)
            start.assert_called_once_with(self.data,strict=True);child.assert_not_called()
        self.assertEqual((self.data/"factory-control.json").read_bytes(),before)
        self.assertEqual(list(self.data.iterdir()),[self.data/"factory-control.json"])

    def test_pause_invalid_missing_and_refusal(self):
        for result in ("task_missing","task_identity_mismatch","runtime_unverified","runner_unverified","scheduler_error"):
            with patch.object(factory_desktop,"start_registered_factory",return_value=result):
                self.assertEqual(self.start(),75)
        with patch.object(factory_desktop,"start_registered_factory") as start:
            factory_control.save(self.data,{**factory_control.defaults(),"paused":True})
            self.assertEqual(self.start(),75);start.assert_not_called()
            self.assertTrue(factory_control.load(self.data)["paused"])
            (self.data/"factory-control.json").write_text("{")
            self.assertEqual(self.start(),75);start.assert_not_called()
        with patch.object(factory_desktop,"start_registered_factory") as start:
            self.assertEqual(supervisor.main(["--data",str(self.data/"absent")]),75)
            self.assertFalse((self.data/"absent").exists());start.assert_not_called()

    def test_bootstrap_existing_verified_runtime_only(self):
        other=self.data/"flux-python"/"python.exe"
        with patch.object(supervisor,"local_runtime",return_value=other),patch.object(supervisor.subprocess,"call",return_value=0) as child,patch.object(python_runtime,"handoff") as handoff,patch.object(python_runtime,"ensure") as provision:
            self.assertEqual(self.start(),0)
            self.assertEqual(child.call_args.args[0][0],str(other))
            handoff.assert_not_called();provision.assert_not_called()
        with patch.object(supervisor,"local_runtime",return_value=None),patch.object(supervisor.subprocess,"call") as child:
            self.assertEqual(self.start(),75);child.assert_not_called()

    def test_batch_does_not_redirect_data_or_create_temp(self):
        text=Path(supervisor.__file__).with_name("START.bat").read_text().lower()
        self.assertNotIn("set \"flux_titan_data=",text)
        self.assertNotIn("mkdir ",text)

if __name__=="__main__":unittest.main()
