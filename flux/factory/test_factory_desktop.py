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

    def test_runtime_identity_distinguishes_named_projects(self):
        for path in (r"D:\\CLABIEO_STUDIO_INSTALL\\python.exe",r"D:\\LABIEO\\venv\\Scripts\\pythonw.exe",r"D:\\RIKOBrain\\python.exe"):
            self.assertTrue(desktop.other_project_runtime(path,r"D:\\LEVIF-SITE-3.1-main\\flux\\factory\\factory_desktop.py"))
        self.assertFalse(desktop.other_project_runtime(r"C:\\Users\\rickr\\AppData\\Local\\Programs\\Python\\Python312\\pythonw.exe",r"D:\\LEVIF-SITE-3.1-main\\flux\\factory\\factory_desktop.py"))
    def test_runtime_categories_only(self):
        self.assertEqual(desktop.runtime_category(r"D:\\CLABIEO_STUDIO_INSTALL\\python.exe"),"labieo")
        self.assertEqual(desktop.runtime_category(r"D:\\RIKOBrain\\python.exe"),"riko")
        self.assertEqual(desktop.runtime_category(r"C:\\Users\\rickr\\AppData\\Local\\Programs\\Python\\Python312\\pythonw.exe"),"system")
        self.assertEqual(desktop.runtime_category(r"D:\\LEVIF-SITE-3.1-main\\flux\\factory\\factory_desktop.py"),"flux")
    @unittest.skipUnless(os.name=="nt","Windows shortcut repair integration")
    def test_verified_other_project_shortcut_repaired_without_touching_project(self):
        import sys,subprocess
        if desktop.runtime_category(sys.executable) not in ("system","flux") or not Path(sys.executable).with_name("pythonw.exe").is_file():
            self.skipTest("Independent Python 3.12 fixture unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();data=root/"data";data.mkdir();folder=root/"desktop";folder.mkdir()
            wrong=root/"CLABIEO_STUDIO_INSTALL";wrong.mkdir();fake=wrong/"pythonw.exe";from shutil import copy2;copy2(sys.executable,fake);original_fake=fake.stat().st_size
            self.assertEqual(desktop.install_shortcut(data,desktop=folder),"created")
            link=folder/(desktop.NAME+".lnk")
            desktop.native_shell_link(link,new_target=fake,new_workdir=wrong)
            self.assertEqual(desktop.runtime_category(desktop.native_shell_link(link)[0]),"labieo")
            report=desktop.runtime_isolation_check(data,desktop=folder)
            self.assertEqual(report["shortcut"],"labieo")
            self.assertTrue(report["shortcut_flux"]);self.assertEqual(report["repair"],"repaired");self.assertEqual(report["shortcut_workdir"],"labieo")
            self.assertEqual(fake.stat().st_size,original_fake)
            self.assertEqual(len(list(data.glob("flux-desktop-shortcut-*.lnk"))),1)
            again=desktop.runtime_isolation_check(data,desktop=folder)
            self.assertIn(again["shortcut"],("system","flux"));self.assertEqual(again["repair"],"not_required")
            self.assertTrue(desktop.native_shell_link(link)[1].startswith("-E -s -S -B "))
    @unittest.skipUnless(os.name=="nt","Windows parser only, no user process or task mutation")
    def test_runtime_probes_parse_without_touching_real_cockpit(self):
        import subprocess,base64,json
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            original=subprocess.run
            replies=[SimpleNamespace(stdout=json.dumps({"cockpit":[],"enrollment":[],"terminal_default":"unknown","parent_runner":"unknown","cockpit_refresh":"not_required"})),
                     SimpleNamespace(stdout=json.dumps({"labieo_15m_tasks":1,"labieo_15m_recent":True,"labieo_15m_install":True,"labieo_sync_present":True,"labieo_sync_enabled":True,"labieo_sync_console":True,"labieo_15m_console":True}))]
            with patch.object(desktop,"check_flux_shortcut",return_value={"shortcut":"flux","shortcut_flux":True,"repair":"not_required"}),patch.object(desktop.subprocess,"run",side_effect=replies) as run:
                result=desktop.runtime_isolation_check(root)
            self.assertTrue(result["labieo_periodic_checked"]);self.assertEqual(result["labieo_15m_tasks"],1)
            self.assertTrue(result["labieo_sync_present"]);self.assertTrue(result["labieo_15m_console"])
            self.assertEqual(len(run.call_args_list),2)
            for index,call in enumerate(run.call_args_list):
                raw=call.args[0][-1]
                self.assertLess(len(raw),30000)
                source=root/("probe-"+str(index)+".ps1");source.write_text(base64.b64decode(raw).decode("utf-16le"),encoding="utf-8-sig")
                parser="$s=Get-Content -LiteralPath '"+str(source).replace("'","''")+"' -Raw; $e=$null;$t=$null;[System.Management.Automation.Language.Parser]::ParseInput($s,[ref]$t,[ref]$e)|Out-Null;if($e.Count){$e|Out-String;exit 1}"
                res=original(["powershell.exe","-NoProfile","-NonInteractive","-EncodedCommand",base64.b64encode(parser.encode("utf-16le")).decode()],capture_output=True,timeout=20)
                self.assertEqual(res.returncode,0)
                if index==1:
                    fixture=r'''
function Get-ScheduledTask {
 @(
  @{TaskName='LABIEO-Synchronisation';State='Ready';Actions=@(@{Execute='C:\LABIEO\python.exe';Arguments='sync.py'});Triggers=@(@{Enabled=$true;Repetition=@{Interval='PT0H15M0S'}})},
  @{TaskName='Autre tâche';State='Ready';Actions=@(@{Execute='C:\other\python.exe'});Triggers=@(@{Enabled=$true;Repetition=@{Interval='PT15M'}})},
  @{TaskName='CLABIEO Studio Install';State='Disabled';Actions=@(@{Execute='powershell.exe'});Triggers=@(@{Enabled=$true;Repetition=@{Interval='PT15M'}})}
 )
}
function Get-ScheduledTaskInfo {param($TaskName,$TaskPath) @{LastRunTime=(Get-Date).AddSeconds(-30)}}
'''
                    source.write_text(fixture+"\n"+source.read_text(encoding="utf-8-sig"),encoding="utf-8-sig")
                    res=original(["powershell.exe","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",str(source)],capture_output=True,timeout=20)
                    self.assertEqual(res.returncode,0)
                    probe=json.loads(res.stdout)
                    self.assertEqual(probe["labieo_15m_tasks"],1)
                    self.assertTrue(probe["labieo_sync_present"]);self.assertTrue(probe["labieo_sync_console"])
                    self.assertTrue(probe["labieo_15m_recent"]);self.assertFalse(probe["labieo_15m_install"])
    @unittest.skipUnless(os.name=="nt","Real Windows cockpit refresh")
    def test_actualiser_reads_new_report_and_recovers_after_failure(self):
        import tkinter as tk
        import time
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp);root=tk.Tk()
            metrics=data/"metrics.json"
            metrics.write_text(json.dumps({"timestamp":time.time(),"unique_archives":412}))
            reads=[];check=[];actual_snapshot=desktop.snapshot
            def snapshot(path):
                reads.append(path)
                if len(reads)==2:raise OSError("fixture disk read error")
                return actual_snapshot(path)
            def walk(w):
                yield w
                for c in w.winfo_children():yield from walk(c)
            def poll():
                try:
                    widgets=list(walk(root))
                    texts=[]
                    for w in widgets:
                        if "textvariable" in w.keys() and w.cget("textvariable"):
                            texts.append(str(root.getvar(w.cget("textvariable"))))
                    label=next((v for v in texts if v.startswith(("Rapports actualisés","Actualisation incomplète"))),"")
                    button=next((w for w in widgets if "text" in w.keys() and w.cget("text")=="Actualiser"),None)
                    if not check and "Lecture n° 1" in label and button is not None:
                        check.append("412" in texts)
                        metrics.write_text(json.dumps({"timestamp":time.time(),"unique_archives":419}))
                        button.invoke()
                    elif len(check)==1 and label.startswith("Actualisation incomplète") and button is not None:
                        check.append(True);button.invoke()
                    elif len(check)==2 and "Lecture n° 2" in label:
                        check.append("419" in texts);root.destroy();return
                except Exception:
                    check.append(False);root.destroy();return
                root.after(100,poll)
            root.after(100,poll)
            root.after(7000,root.destroy)
            with patch.object(tk,"Tk",return_value=root),patch.object(desktop,"snapshot",side_effect=snapshot):
                desktop.launch(data)
            self.assertEqual(check,[True,True,True])
            self.assertEqual(len(reads),3)

    def test_operator_controls_keep_existing_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp);settings=desktop.control_api.defaults();settings["batch"]=37
            desktop.control_api.save(data,settings)
            self.assertEqual(desktop.operator_pause(data),"pause_requested")
            self.assertTrue(desktop.control_api.load(data)["paused"])
            with patch.object(desktop,"start_registered_factory",return_value="already_running") as start:
                self.assertEqual(desktop.operator_resume(data),"already_running")
                start.assert_called_once_with(data)
            self.assertFalse(desktop.control_api.load(data)["paused"])
            self.assertEqual(desktop.control_api.load(data)["batch"],37)
            (data/"factory-control.json").write_text("{")
            with patch.object(desktop,"start_registered_factory") as start:
                self.assertEqual(desktop.operator_resume(data),"configuration_invalid");start.assert_not_called()
            self.assertEqual(desktop.operator_pause(data),"configuration_invalid")
            self.assertEqual((data/"factory-control.json").read_text(),"{")

    @unittest.skipUnless(os.name=="nt","Real Windows PowerShell, mocked scheduler only")
    def test_start_guard_only_exact_ready_flux_task(self):
        import subprocess,base64,hashlib,python_runtime
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();exe=root/"flux-python-test"/"python.exe";exe.parent.mkdir();exe.write_bytes(b"fixture")
            runner=root/"run-factory.ps1"
            runner.write_text("& "+desktop.ps_quote(exe)+" -E -s -S -B flux/factory/factory.py --progressive")
            base={"data":str(root),"scripts":[str(runner)],"exe":str(exe)}
            cfg=base64.b64encode(json.dumps(base).encode()).decode()
            strict={**base,"strict":True,"runner_hashes":[{"path":str(runner),"sha256":hashlib.sha256(runner.read_bytes()).hexdigest()}]}
            strict_cfg=base64.b64encode(json.dumps(strict).encode()).decode()
            fixture=r"""
$me=[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$c=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($env:FLUX_OPERATOR_START))|ConvertFrom-Json
function Get-ScheduledTask {
 param($TaskName,$TaskPath,$ErrorAction)
 $state=if($env:FLUX_TEST_SCENARIO -eq 'running'){'Running'}elseif($env:FLUX_TEST_SCENARIO -eq 'disabled'){'Disabled'}else{'Ready'}
 $argsCorrect='-NoProfile -ExecutionPolicy Bypass -File "'+$c.scripts[0]+'"'
 if($env:FLUX_TEST_SCENARIO -eq 'wrong'){$argsCorrect+=' -Unexpected'}
 $execute=if($env:FLUX_TEST_SCENARIO -eq 'spoofed_exe'){'D:\fake\powershell.exe'}else{'powershell.exe'}
 $logon=if($env:FLUX_TEST_SCENARIO -eq 'wrong_logon'){'Password'}else{'Interactive'}
 @{State=$state;Settings=@{MultipleInstances='IgnoreNew'};Principal=@{UserId=$me;LogonType=$logon};Actions=@(@{Execute=$execute;Arguments=$argsCorrect;WorkingDirectory=''})}
}
function Get-CimInstance {
 param($ClassName,$Filter,$OperationTimeoutSec,$ErrorAction)
 if($env:FLUX_TEST_SCENARIO -eq 'worker'){@{CommandLine='D:\FLUX\flux\factory\factory.py --progressive'}}
}
function Start-ScheduledTask {
 param($InputObject,$ErrorAction)
 if ($env:FLUX_TEST_SCENARIO -ne 'ready') {throw 'Unexpected start'}
}
"""
            source=root/"start-fixture.ps1";source.write_text(fixture+"\n"+desktop._START_FACTORY_PS,encoding="utf-8-sig")
            for scenario,expected in (("ready","start_requested"),("running","already_running"),("disabled","task_not_ready"),("wrong","task_identity_mismatch"),("worker","worker_present")):
                env=dict(python_runtime.clean_environment(True),FLUX_OPERATOR_START=cfg,FLUX_TEST_SCENARIO=scenario)
                proc=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",str(source)],env=env,capture_output=True,text=True,timeout=20)
                self.assertEqual(proc.stdout.strip(),expected,scenario)

            for scenario,expected in (("ready","start_requested"),("running","already_running"),("wrong","task_identity_mismatch"),("spoofed_exe","task_identity_mismatch"),("wrong_logon","task_identity_mismatch"),("worker","worker_present")):
                env=dict(python_runtime.clean_environment(True),FLUX_OPERATOR_START=strict_cfg,FLUX_TEST_SCENARIO=scenario)
                proc=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",str(source)],env=env,capture_output=True,text=True,timeout=20)
                self.assertEqual(proc.stdout.strip(),expected,scenario)
            runner.write_text("changed after receipt")
            env=dict(python_runtime.clean_environment(True),FLUX_OPERATOR_START=strict_cfg,FLUX_TEST_SCENARIO="ready")
            proc=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",str(source)],env=env,capture_output=True,text=True,timeout=20)
            self.assertEqual(proc.stdout.strip(),"runner_unverified")

    @unittest.skipUnless(os.name=="nt","Real Windows cockpit control buttons")
    def test_main_pause_and_start_buttons_write_real_local_settings(self):
        import tkinter as tk
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp);root=tk.Tk();checks=[]
            def walk(w):
                yield w
                for c in w.winfo_children():yield from walk(c)
            def poll():
                try:
                    widgets=list(walk(root))
                    if not checks:
                        pause=next(w for w in widgets if "text" in w.keys() and w.cget("text")=="PAUSE")
                        start=next(w for w in widgets if "text" in w.keys() and w.cget("text")=="DÉMARRER / REPRENDRE")
                        pause.invoke();checks.append(desktop.control_api.load(data)["paused"])
                        start.invoke()
                    elif not desktop.control_api.load(data)["paused"] and invoked:
                        checks.append(True);root.destroy();return
                except Exception:
                    checks.append(False);root.destroy();return
                root.after(100,poll)
            invoked=[]
            def fake_start(path):invoked.append(path);return "already_running"
            root.after(100,poll);root.after(7000,root.destroy)
            with patch.object(tk,"Tk",return_value=root),patch.object(desktop,"start_registered_factory",side_effect=fake_start):
                desktop.launch(data)
            self.assertEqual(checks,[True,True]);self.assertEqual(invoked,[data.resolve()])

    def test_key_input_normalization(self):
        for candidate in ("", "ab"*31, "gg"*32, "ab"*33, "ab"*16+" "+"ab"*16, None):
            self.assertIsNone(desktop.normalize_key_input(candidate))
        self.assertEqual(desktop.normalize_key_input("  "+("aB"*32)+"\r\n"),"aB"*32)

    @unittest.skipUnless(os.name=="nt","Real Windows masked Tk dialog")
    def test_masked_dialog_native_keyboard_and_context_menu_paste(self):
        import tkinter as tk
        root=tk.Tk();root.geometry("280x160");root.update();fake="aB"*32
        checks=[]
        try:
            root.clipboard_clear();root.clipboard_append(fake);root.update()
            def walk(w):
                yield w
                for c in w.winfo_children():yield from walk(c)
            def choose():
                dialogs=[c for c in root.winfo_children() if isinstance(c,tk.Toplevel)]
                if not dialogs:
                    root.after(100,choose);return
                dlg=dialogs[0]
                if not dlg.winfo_viewable():
                    root.after(100,choose);return
                try:
                    widgets=list(walk(dlg))
                    entry=next(w for w in widgets if isinstance(w,tk.Entry))
                    checks.append(entry.get()=="" and entry.cget("show")=="*")
                    entry.focus_force();root.update()
                    entry.event_generate("<<Paste>>",when="tail");root.update()
                    checks.append(entry.get()==fake and entry.cget("show")=="*")
                    entry.delete(0,tk.END)
                    entry.event_generate("<Control-KeyPress-v>",when="tail");root.update()
                    checks.append(entry.get()==fake)
                    entry.delete(0,tk.END)
                    dlg.paste_menu.invoke(0)
                    checks.append(entry.get()==fake and entry.cget("show")=="*")
                    dlg.ok()
                except Exception:
                    checks.append(False);dlg.cancel()
            root.after(100,choose)
            result=desktop.ask_key_masked(root,"Clé fictive de recette")
            self.assertEqual(checks,[True,True,True,True]);self.assertEqual(result,fake)
            root.after(100,lambda: next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel)).cancel())
            self.assertIsNone(desktop.ask_key_masked(root,"Deuxième clé fictive"))
        finally:
            root.clipboard_clear();root.destroy()

    def test_key_enrollment_is_in_process_and_refuses_unrelated_state(self):
        import sqlite3,importlib.util
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as tmp,patch.object(desktop.subprocess,"Popen") as start,patch.object(desktop.subprocess,"run") as run:
            data=Path(tmp).resolve()
            read=Mock(side_effect=["ab"*32,"ab"*32])
            with self.assertRaises(OSError):desktop.enroll_key_in_dashboard(data,read,windows=False)
            with patch.object(desktop,"other_project_runtime",return_value=True):
                with self.assertRaises(ValueError):desktop.enroll_key_in_dashboard(data,read,windows=True)
            with self.assertRaises(ValueError):desktop.enroll_key_in_dashboard(data,read,windows=True)
            read.assert_not_called()
            from contextlib import closing
            with closing(sqlite3.connect(data/"titan-queue.db")) as db:
                db.execute("CREATE TABLE titan_tasks(id TEXT)");db.execute("CREATE TABLE innovation_needs(id TEXT)");db.commit()
            module=Mock()
            module.stage_enable_confirmed.return_value="pending_enrollment"
            spec=Mock()
            with patch.object(importlib.util,"spec_from_file_location",return_value=spec) as locate,patch.object(importlib.util,"module_from_spec",return_value=module):
                self.assertEqual(desktop.enroll_key_in_dashboard(data,read,windows=True),"pending_enrollment")
                source=Path(desktop.__file__).resolve().with_name("archive_key_windows.py")
                self.assertEqual(locate.call_args.args[1],source)
                module.stage_enable_confirmed.assert_called_once_with(data,source.parents[2],"ab"*32,"ab"*32)
                read.reset_mock(side_effect=True);read.side_effect=[None]
                module.stage_enable_confirmed.reset_mock()
                self.assertEqual(desktop.enroll_key_in_dashboard(data,read,windows=True),"cancelled")
                module.stage_enable_confirmed.assert_not_called()
                read.side_effect=["ab"*32,None]
                self.assertEqual(desktop.enroll_key_in_dashboard(data,read,windows=True),"cancelled")
                module.stage_enable_confirmed.assert_not_called()
            start.assert_not_called();run.assert_not_called()

if __name__=="__main__":unittest.main()


class CommerceCockpitTests(unittest.TestCase):
    def records(self):
        sku="FLUX-PY-TEST"
        sha="a"*64
        return {"catalog-candidates":{"products":[{"sku":sku,"status":"functional_candidate_business_review_required","variants":[{"sha256":sha}]}]},
                "public-catalog":{"products":[{"sku":sku,"sha256":sha,"brand":"LEVIF FLUX","family":"Python","title":"Contrôle des paniers","payment_enabled":False}]},
                "delivery-staging":{"items":[{"sku":sku,"sha256":sha,"status":"staged_exact_zip"}]}}
    def test_exact_join_and_filter(self):
        reports=self.records()
        rows,total=desktop.stock_rows(reports,"paniers","Python")
        self.assertEqual(total,1)
        self.assertEqual(rows[0][3:5],("ZIP privé vérifié","Métadonnée exportée"))
        self.assertEqual(desktop.stock_rows(reports,"paniers","Make"),([],0))
        reports["delivery-staging"]["items"][0]["sha256"]="b"*64
        rows,total=desktop.stock_rows(reports)
        self.assertEqual(rows[0][3],"Non confirmé")
        reports["public-catalog"]["products"][0]["sha256"]="b"*64
        self.assertEqual(desktop.stock_rows(reports)[0][0][4],"Non exportée / inconnue")
        reports["catalog-candidates"]["products"][0]["status"]="version_conflict"
        self.assertEqual(desktop.stock_rows(reports)[0][0][3],"Conflit de version")
    def test_freshness_stock_and_last_batch_are_distinct(self):
        empty=desktop.commerce_summary({},now=110)
        self.assertEqual(empty["staged"],"—");self.assertEqual(empty["public_count"],"—")
        self.assertEqual(empty["payment"],"Non confirmé — aucune activation depuis Factory")
        reports={"titan-plan":{"target":3500000,"innovation":{"manufactured_products":31}},
                 "throughput-status":{"updated_at":100,"cycles_without_growth":28,"manufactured_per_hour_observed":0},
                 "metrics":{"unique_skus":412,"commercially_qualified":0},
                 "sales-status":{"updated_at":100,"payment_enabled":False,"local_staging_counts":{"staged_exact_zip":140},
                   "encrypted_staging":{"status":"local_preparation_complete","counts":{"verified_existing":20}}},
                 "publication-status":{"updated_at":100,"status":"synchronized","remote_count":152,"payment_enabled":False}}
        report=desktop.commerce_summary(reports,now=110)
        self.assertEqual(report["remaining"],"3 499 969")
        self.assertEqual(report["staged"],"140");self.assertEqual(report["cipher_verified"],"20")
        self.assertEqual(report["commercial"],"0");self.assertEqual(report["public_count"],"152")
        self.assertEqual(report["rate"],"0.00 / h");self.assertTrue(report["publication_fresh"])
        self.assertEqual(desktop.commerce_summary(reports,now=2000)["rate"],"—")
        self.assertFalse(desktop.commerce_summary(reports,now=2000)["publication_fresh"])
    def test_publication_switch_preserves_all_other_controls(self):
        import factory_control
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp);settings=factory_control.defaults()
            settings["paused"]=True;settings["modules"]["sales_preparation"]=False
            factory_control.save(data,settings)
            self.assertIn("suspendue",desktop.set_publication_enabled(data,False))
            after=factory_control.load(data)
            self.assertTrue(after["paused"]);self.assertFalse(after["modules"]["sales_preparation"])
            self.assertFalse(after["modules"]["publication"])
            self.assertIn("autorisée",desktop.set_publication_enabled(data,True))
            self.assertTrue(factory_control.load(data)["modules"]["publication"])
            self.assertFalse((data/"output").exists())
    def test_site_probe_is_public_and_bounded(self):
        from unittest.mock import MagicMock
        from urllib import request
        response=MagicMock()
        response.__enter__.return_value.status=200
        response.__enter__.return_value.geturl.return_value=desktop.SITE_URLS["Accueil FLUX"]
        opener=MagicMock();opener.open.return_value=response
        with patch.object(request,"build_opener",return_value=opener):
            result=desktop.check_public_site()
        self.assertEqual(opener.open.call_count,4)
        self.assertIn("HTTP 200",result);self.assertIn("pas de test de vente",result)
        for call in opener.open.call_args_list:
            self.assertIn(call.args[0].full_url,desktop.SITE_URLS.values())
            self.assertEqual(call.args[0].get_method(),"GET")
            self.assertIsNone(call.args[0].get_header("Authorization"))
            self.assertEqual(call.kwargs["timeout"],6)
        response.__enter__.return_value.read.assert_called_with(1024)

    @unittest.skipUnless(os.name=="nt","Real Windows commerce cockpit")
    def test_commerce_tab_reads_exact_stock_and_controls_publication(self):
        import tkinter as tk
        from tkinter import ttk
        import factory_control,time
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp);root=tk.Tk()
            for name,doc in self.records().items():
                (data/(name+".json")).write_text(json.dumps(doc),encoding="utf-8")
            (data/"sales-status.json").write_text(json.dumps({"updated_at":time.time(),"payment_enabled":False,"local_staging_counts":{"staged_exact_zip":1}}))
            (data/"publication-status.json").write_text(json.dumps({"updated_at":time.time(),"status":"synchronized","remote_count":1,"payment_enabled":False}))
            errors=[]
            def walk(w):
                yield w
                for c in w.winfo_children():yield from walk(c)
            def poll():
                try:
                    widgets=list(walk(root))
                    tabs=next(w for w in widgets if isinstance(w,ttk.Notebook))
                    tab=next(t for t in tabs.tabs() if tabs.tab(t,"text")=="Stock / commerce")
                    page=root.nametowidget(tab)
                    tree=next(w for w in walk(page) if isinstance(w,ttk.Treeview))
                    if not tree.get_children():
                        root.after(100,poll);return
                    tabs.select(tab)
                    self.assertIn("ZIP privé vérifié",tree.item(tree.get_children()[0],"values"))
                    for label,enabled in (("Suspendre publication",False),("Reprendre publication",True)):
                        button=next(w for w in walk(page) if isinstance(w,ttk.Button) and w.cget("text")==label)
                        button.invoke()
                        self.assertEqual(factory_control.load(data)["modules"]["publication"],enabled)
                    errors.append("ok")
                except Exception as exc:errors.append(str(exc))
                finally:
                    if errors:root.destroy()
            root.after(100,poll);root.after(7000,root.destroy)
            with patch.object(tk,"Tk",return_value=root):
                desktop.launch(data)
            self.assertEqual(errors,["ok"])
