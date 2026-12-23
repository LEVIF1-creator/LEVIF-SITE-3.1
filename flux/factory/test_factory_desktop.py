import json, tempfile, unittest, os
from pathlib import Path
from unittest.mock import patch
import factory_desktop as desktop

class DesktopTests(unittest.TestCase):
    def test_reads_real_reports_and_never_invents_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp)
            self.assertEqual(desktop.summary(desktop.snapshot(data))["manufactured"],"—")
            (data/"metrics.json").write_text(json.dumps({"timestamp":1000,"unique_archives":347,"commercially_qualified":0}),encoding="utf-8")
            (data/"titan-plan.json").write_text(json.dumps({"innovation":{"manufactured_products":1,"needs":{"design_approved":8}}}),encoding="utf-8")
            result=desktop.summary(desktop.snapshot(data),now=1100)
            self.assertEqual(result["archives"],"347")
            self.assertEqual(result["manufactured"],"1")
            self.assertEqual(result["commercial"],"0")
            self.assertEqual(result["freshness"],"Rapport récent")
            self.assertIn("ancien",desktop.summary(desktop.snapshot(data),now=3000)["freshness"])
            self.assertFalse((data/"output").exists())

    def test_invalid_report_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp)
            (data/"metrics.json").write_text("{")
            self.assertIsNone(desktop.read_report(data,"metrics"))
            with self.assertRaises(ValueError):desktop.read_report(data,"catalog-token.dpapi")

    def test_powershell_quoting(self):
        self.assertEqual(desktop.ps_quote("D:\\O'Brien"),"'D:\\O''Brien'")

    @unittest.skipUnless(os.name=="nt","Windows shortcut integration")
    def test_windows_shortcut_idempotent(self):
        import tkinter
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            data=folder/"data with spaces"
            data.mkdir()
            self.assertEqual(desktop.install_shortcut(data,desktop=folder),"created")
            link=folder/(desktop.NAME+".lnk")
            self.assertTrue(link.is_file())
            original=link.read_bytes()
            self.assertEqual(desktop.install_shortcut(data,desktop=folder),"exists")
            self.assertEqual(link.read_bytes(),original)

    @unittest.skipUnless(os.name=="nt","Windows UI smoke test")
    def test_windows_cockpit_opens_and_closes(self):
        import tkinter
        with tempfile.TemporaryDirectory() as tmp:
            def run_once(root):
                root.update_idletasks()
                self.assertEqual(root.title(),desktop.NAME)
                root.destroy()
            with patch.object(tkinter.Tk,"mainloop",run_once):
                desktop.launch(Path(tmp))


class RunnerHealthTest(unittest.TestCase):
    def test_report_freshness_and_stall(self):
        from factory_desktop import runner_health
        from datetime import datetime, timezone
        stamp = datetime.fromtimestamp(100, timezone.utc).isoformat()
        report = {"utc": stamp, "phase": "running", "suspected_stall": True,
                  "stage": "production", "stage_age_seconds": 5500}
        self.assertEqual(runner_health(report, 110)[0], "Blocage suspecté")
        self.assertEqual(runner_health(report, 2000)[0], "Rapport ancien")
        self.assertEqual(runner_health({}, 110)[0], "Non confirmé")
        report["suspected_stall"] = False
        self.assertEqual(runner_health(report, 110)[0], "running")

    def test_key_enrollment_launch_is_explicit_and_never_takes_key(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(desktop.subprocess,"Popen") as start:
            data=Path(tmp).resolve()
            with self.assertRaises(OSError):desktop.launch_key_enrollment(data,windows=False)
            start.assert_not_called()
            desktop.launch_key_enrollment(data,windows=True)
            args=start.call_args.args[0]
            self.assertEqual(args[-3:],["--state",str(data),"--stage-enable"])
            self.assertEqual(len(args),5)
            self.assertNotIn("shell",start.call_args.kwargs)

if __name__=="__main__":unittest.main()
