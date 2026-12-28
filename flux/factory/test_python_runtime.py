import hashlib,io,os,tarfile,tempfile,unittest,subprocess
from pathlib import Path
from unittest.mock import patch
import python_runtime as p

def archive(path,items):
    with tarfile.open(path,"w:gz") as t:
        for name,value in items:
            info=tarfile.TarInfo(name)
            if value is None:info.type=tarfile.SYMTYPE;info.linkname="../outside";t.addfile(info)
            else:info.size=len(value);t.addfile(info,io.BytesIO(value))
    return hashlib.sha256(path.read_bytes()).hexdigest()

class RuntimeTests(unittest.TestCase):
    def test_isolated_child_environment(self):
        env=p.clean_environment(False,{"PATH":os.pathsep.join(["/system/bin","/D/CLABIEO_STUDIO_INSTALL/python","/D/RIKOBrain/bin","/D/FLUX-TITAN/runtime"]),
            "PYTHONPATH":"bad","TCL_LIBRARY":"bad","NODE_OPTIONS":"bad","LABIEO_TOKEN":"bad","FLUX_CATALOG_TOKEN":"fixture"})
        self.assertEqual(env["PATH"],os.pathsep.join(["/system/bin","/D/FLUX-TITAN/runtime"]))
        self.assertEqual(env["FLUX_CATALOG_TOKEN"],"fixture")
        self.assertEqual(set(env),{"PATH","FLUX_CATALOG_TOKEN"})
        self.assertNotIn("FLUX_CATALOG_TOKEN",p.clean_environment(True,env))
    def test_verified_extract_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();a=root/"runtime.tar.gz";files=[("python/"+k,k.encode()) for k in p.CORE]
            digest=archive(a,files)
            with patch.dict(p.ASSETS,{"x86_64":digest}),patch.object(p,"private_path",side_effect=lambda x:Path(x).resolve()):
                probes=[];out=p.extract_verified(a,root,"x86_64",lambda exe:probes.append(exe))
                self.assertEqual(len(probes),2);self.assertEqual(out/"python/python.exe",probes[-1])
                self.assertTrue(p.valid_core(out,"x86_64"))
                self.assertEqual(p.extract_verified(a,root,"x86_64"),out)
                (out/"python/python.exe").write_bytes(b"corrupt")
                self.assertFalse(p.valid_core(out,"x86_64"))
                with self.assertRaises(ValueError):p.extract_verified(a,root,"x86_64")
    def test_reject_unsafe_archive_members(self):
        for bad in [("python/../outside",b"x"),("python/link",None),("python/CON",b"x"),("python/A",b"x")]:
            with tempfile.TemporaryDirectory() as d:
                root=Path(d).resolve();a=root/"runtime.tar.gz"
                items=[("python/a",b"x"),bad];digest=archive(a,items)
                with patch.dict(p.ASSETS,{"x86_64":digest}),patch.object(p,"private_path",side_effect=lambda x:Path(x).resolve()):
                    with self.assertRaises(ValueError):p.extract_verified(a,root,"x86_64",lambda exe:None)
                    self.assertFalse(p.destination(root,"x86_64").exists());self.assertFalse((root/"outside").exists())
    def test_exact_runner_repair_preserves_unrelated_script(self):
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();exe=state/"flux-python-test"/"python.exe";exe.parent.mkdir();exe.write_bytes(b"fixture")
            good=state/"run-factory.ps1";raw=("$env:FLUX_TITAN_DATA = '"+str(state)+"'\n# runner.lock\n    py -3.12 flux/factory/factory.py --progressive\n").encode()
            good.write_bytes(raw)
            other=state/"run-factory-isolated.ps1";other.write_text("LABIEO unrelated",encoding="utf8")
            self.assertEqual(p.repair_runner_scripts(state,exe),{"updated":1,"deferred":True})
            self.assertIn(str(exe),good.read_text(encoding="utf8"))
            self.assertEqual(next(state.glob("run-factory.ps1.flux-backup-*")).read_bytes(),raw)
            self.assertEqual(other.read_text(encoding="utf8"),"LABIEO unrelated")
            self.assertEqual(p.repair_runner_scripts(state,exe)["updated"],0)
    def test_continuous_runner_repairs_exact_loop_and_preserves_backup(self):
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();exe=state/"flux-python-test"/"python.exe";exe.parent.mkdir();exe.write_bytes(b"fixture")
            launch="py -3.12 flux/factory/factory.py --progressive"
            bare="    while ($true) {\n        "+launch+"\n        Start-Sleep -Seconds 300\n    }\n"
            raw=("$env:FLUX_TITAN_DATA = '"+str(state)+"'\n# runner.lock\n"+bare).encode()
            good=state/"run-factory.ps1";good.write_bytes(raw)
            self.assertEqual(p.repair_runner_scripts(state,exe)["updated"],1)
            repaired=good.read_text()
            self.assertIn(p.CYCLE_START,repaired);self.assertIn("if (-not $fluxContinue) { Start-Sleep -Seconds 300 }",repaired)
            self.assertEqual(next(state.glob("run-factory.ps1.flux-backup-*")).read_bytes(),raw)
            self.assertEqual(p.repair_runner_scripts(state,exe)["updated"],0)
            custom=bare.replace("Start-Sleep -Seconds 300","Write-Host 'custom'\n        Start-Sleep -Seconds 300")
            self.assertEqual(p.continuous_runner(custom,launch),custom)
        for file in ("install-restart.ps1","install-isolated-runner.ps1"):
            body=(Path(__file__).parent/file).read_text()
            self.assertIn(p.CYCLE_START,body)
            self.assertIn("if (-not $fluxContinue) { Start-Sleep -Seconds 300 }",body)

    @unittest.skipUnless(os.name=="nt","PowerShell Windows fixture")
    def test_continuous_delay_windows(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            state=Path(d);env=dict(os.environ,FLUX_TITAN_DATA=str(state))
            script=state/"cycle-delay-test.ps1"
            script.write_text("param([int]$ExitCode)\n$LASTEXITCODE=$ExitCode\n$fluxCycleStarted=100\n"
                "function Start-Sleep { param([int]$Seconds) Write-Output ('wait:'+ $Seconds) }\n"
                +p.CYCLE_DELAY+"\nWrite-Output ('continue:'+ $fluxContinue)\n",encoding="utf-8-sig")
            cases=[
                (0,"cycle_finished",110,1,None,0,[],False),
                (0,"cycle_finished",110,0,None,1,[],False),
                (0,"cycle_finished",110,0,"service_deferred",1,[],True),
                (0,"cycle_finished",90,1,None,1,[],True),
                (0,"paused",110,1,None,1,[],True),
                (1,"cycle_finished",110,1,None,1,[],True),
                (0,"cycle_finished",110,0,None,0,[],True),
                (0,"cycle_finished",110,1,None,1,["resource_low_disk"],True)]
            for code,phase,stamp,delta,status,requests,reasons,wait in cases:
                with self.subTest(code=code,phase=phase,stamp=stamp,delta=delta,status=status,requests=requests,reasons=reasons):
                    (state/"integrated-cycle.json").write_text(json.dumps({"started_at":stamp,"phase":phase}))
                    (state/"throughput-status.json").write_text(json.dumps({"updated_at":120,"delta":{"manufactured_products":delta},"reasons":reasons}))
                    (state/"titan-plan.json").write_text(json.dumps({"generated_at":120,"local_design":{"status":status,"proposal_requests":requests,"review_requests":0}}))
                    result=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",str(script),str(code)],env=env,capture_output=True,text=True,timeout=30,check=True)
                    self.assertEqual("wait:300" in result.stdout,wait,result.stdout)

    def test_cadence_reload_only_for_exact_main_backup_and_unpaused_idle(self):
        import json,time
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();exe=root/"flux-python-test"/"python.exe";exe.parent.mkdir();exe.write_bytes(b"fixture")
            script=root/"run-factory.ps1"
            launch="& '"+str(exe)+"' -E -s -S -B flux/factory/factory.py --progressive"
            bare=("$env:FLUX_TITAN_DATA = '"+str(root)+"'\n# runner.lock\nwhile ($true) {\n    "+launch+"\n"
                  "    $status = @{ utc = [DateTime]::UtcNow.ToString('o'); exit_code = $LASTEXITCODE }\n"
                  '    $status | ConvertTo-Json | Set-Content -Encoding UTF8 "$env:FLUX_TITAN_DATA\\runner-status.json"\n'
                  "    Start-Sleep -Seconds 300\n}\n")
            script.write_bytes(bare.encode())
            self.assertIsNone(p.cadence_candidate(root,exe))
            self.assertEqual(p.repair_runner_scripts(root,exe)["updated"],1)
            raw=script.read_bytes()
            self.assertEqual(p.cadence_candidate(root,exe),(str(script),hashlib.sha256(raw).hexdigest()))
            backup=next(root.glob("run-factory.ps1.flux-backup-*"))
            original=backup.read_bytes()
            backup.write_bytes(original+b"# changed")
            self.assertIsNone(p.cadence_candidate(root,exe))
            backup.write_bytes(original)
            script.write_bytes(raw+b"# changed")
            self.assertIsNone(p.cadence_candidate(root,exe))
            script.write_bytes(raw)
            (root/"runtime-isolation-status.json").write_text(json.dumps({"runner":"flux","parent_runner":"independent_flux_task","t":time.time()}))
            (root/"integrated-cycle.json").write_text(json.dumps({"pid":os.getpid(),"phase":"paused","current_stage":None,"updated_at":time.time(),"paused":True}))
            with patch.object(p.sys,"executable",str(exe)),patch.object(p.subprocess,"Popen") as launch:
                self.assertEqual(p.schedule_idle_cutover(root,root,0,windows=True),"not_idle")
                launch.assert_not_called()
            (root/"integrated-cycle.json").write_text(json.dumps({"pid":os.getpid(),"phase":"cycle_finished","current_stage":None,"updated_at":time.time()}))
            (root/"python-cadence-cutover.json").write_text(json.dumps({"fingerprint":hashlib.sha256(raw).hexdigest(),"status":"restart_complete","updated_at":time.time()}))
            with patch.object(p.sys,"executable",str(exe)),patch.object(p.subprocess,"Popen") as launch:
                self.assertEqual(p.schedule_idle_cutover(root,root,0,windows=True),"restart_complete")
                launch.assert_not_called()

    def test_memory_recycle_only_fresh_deferred_idle_and_once_per_stall(self):
        import json,time,base64
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();exe=root/"flux-python-test"/"python.exe";exe.parent.mkdir();exe.write_bytes(b"fixture")
            script=root/"run-factory.ps1"
            launch="& '"+str(exe)+"' -E -s -S -B flux/factory/factory.py --progressive"
            bare=("$env:FLUX_TITAN_DATA = '"+str(root)+"'\n# runner.lock\nwhile ($true) {\n    "+launch+"\n"
                  "    $status = @{ utc = [DateTime]::UtcNow.ToString('o'); exit_code = $LASTEXITCODE }\n"
                  '    $status | ConvertTo-Json | Set-Content -Encoding UTF8 "$env:FLUX_TITAN_DATA\\runner-status.json"\n'
                  "    Start-Sleep -Seconds 300\n}\n")
            script.write_bytes(bare.encode())
            self.assertEqual(p.repair_runner_scripts(root,exe)["updated"],1)
            now=time.time();cycle={"pid":os.getpid(),"phase":"cycle_finished","current_stage":None,"updated_at":now,"started_at":now-10}
            plan={"generated_at":now-1,"local_design":{"status":"resource_deferred"},
                "resource_decisions":{"ollama":{"reasons":["windows_ollama_memory_reserve"],"resources":{"available_memory_bytes":4*p.control.GIB},"ollama_reserve_bytes":6*p.control.GIB}}}
            flow={"updated_at":now-1,"cycles_without_growth":8,"counters":{"manufactured_distinct_total":107},"delta":{"manufactured_distinct_total":0}}
            for name,value in (("titan-plan.json",plan),("throughput-status.json",flow),("integrated-cycle.json",cycle),("runtime-isolation-status.json",{"runner":"flux","parent_runner":"independent_flux_task","t":now})):
                (root/name).write_text(json.dumps(value))
            settings=p.control.defaults();settings["ollama"]="on";p.control.save(root,settings)
            self.assertEqual(p.memory_recycle_evidence(root,cycle,now),{"count":107,"reserve":6*p.control.GIB})
            self.assertIsNone(p.memory_recycle_evidence(root,dict(cycle,paused=True),now))
            self.assertIsNone(p.memory_recycle_evidence(root,dict(cycle,started_at=now),now))
            flow["cycles_without_growth"]=2;(root/"throughput-status.json").write_text(json.dumps(flow))
            self.assertIsNone(p.memory_recycle_evidence(root,cycle,now))
            flow["cycles_without_growth"]=8;(root/"throughput-status.json").write_text(json.dumps(flow))
            settings["paused"]=True;p.control.save(root,settings)
            self.assertIsNone(p.memory_recycle_evidence(root,cycle,now))
            settings["paused"]=False;p.control.save(root,settings)
            system=root/"System32/WindowsPowerShell/v1.0/powershell.exe";system.parent.mkdir(parents=True);system.write_bytes(b"fixture")
            with patch.object(p.sys,"executable",str(exe)),patch.object(p.subprocess,"Popen") as run,patch.dict(os.environ,{"SystemRoot":str(root)}):
                run.return_value.poll.return_value=0
                self.assertEqual(p.schedule_idle_cutover(root,root,0,windows=True,memory_recycle=True),"checking")
                raw=run.call_args.args[0][-1]
                self.assertLess(len(raw),30000)
                command=base64.b64decode(raw).decode("utf-16le")
                self.assertIn("memory_already_recovered",command)
                self.assertIn("memory_runner_recent",command)
                self.assertEqual(command.count("Stop-ScheduledTask -TaskName 'LEVIF FLUX TITAN'"),1)
                self.assertNotIn("Stop-Process",command)
                path=root/"python-memory-recycle.json"
                path.write_text(json.dumps({"status":"restart_complete","manufactured_count":107,"updated_at":now-7*3600}))
                run.reset_mock()
                self.assertEqual(p.schedule_idle_cutover(root,root,0,windows=True,memory_recycle=True),"memory_recycle_already_attempted")
                run.assert_not_called()
                path.write_text(json.dumps({"status":"deferred","manufactured_count":107,"updated_at":now-60}))
                self.assertEqual(p.schedule_idle_cutover(root,root,0,windows=True,memory_recycle=True),"cooldown")
                run.assert_not_called()
            if os.name=="nt":
                # Parse the exact emitted helper and exercise only its age
                # predicate; never execute the scheduled task stop in CI.
                source=root/"memory-recycle-parse.ps1";source.write_text(command,encoding="utf-8-sig")
                parser="$s=Get-Content -LiteralPath '"+str(source).replace("'","''")+"' -Raw; $e=$null;$t=$null;[System.Management.Automation.Language.Parser]::ParseInput($s,[ref]$t,[ref]$e)|Out-Null;if($e.Count){exit 1}"
                result=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-EncodedCommand",base64.b64encode(parser.encode("utf-16le")).decode()],capture_output=True,timeout=20)
                self.assertEqual(result.returncode,0)
                guard=command.split("function Test-CadenceParent",1)[1].split("function Inspect-Task",1)[0]
                predicate="function Test-CadenceParent"+guard+"\n$c=@{memory=$true};if(!(Test-CadenceParent ([DateTime]::UtcNow.AddHours(-3)) 'unused')){exit 1};if(Test-CadenceParent ([DateTime]::UtcNow.AddMinutes(-60)) 'unused'){exit 2}"
                result=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-EncodedCommand",base64.b64encode(predicate.encode("utf-16le")).decode()],capture_output=True,timeout=20)
                self.assertEqual(result.returncode,0)


    def test_handoff_only_before_shared_runtime(self):
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve()
            foreign=state/"CLABIEO_STUDIO_INSTALL"/"python.exe";independent=state/"flux-python-test"/"python.exe"
            with patch.object(p.sys,"executable",str(foreign)),patch.object(p,"choose",return_value=independent),patch.object(p.subprocess,"call",return_value=0) as call:
                self.assertEqual(p.handoff(state,state,state/"factory.py",["--progressive"],windows=True),0)
                self.assertEqual(call.call_args.args[0],[str(independent),"-E","-s","-S","-B",str(state/"factory.py"),"--progressive"])
            with patch.object(p.sys,"executable",str(foreign)),patch.object(p,"choose",side_effect=RuntimeError),patch.object(p.subprocess,"call") as call:
                self.assertEqual(p.handoff(state,state,state/"factory.py",[],windows=True),75)
                call.assert_not_called()
    def test_idle_cutover_refuses_without_confirmed_foreign_parent(self):
        import json,time
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();exe=root/"flux-python-test"/"python.exe";exe.parent.mkdir();exe.write_bytes(b"fixture")
            (root/"integrated-cycle.json").write_text(json.dumps({"pid":os.getpid(),"phase":"cycle_finished","current_stage":None,"updated_at":time.time()}))
            start=patch.object(p.subprocess,"Popen")
            with start as launch,patch.object(p.sys,"executable",str(exe)):
                (root/"runtime-isolation-status.json").write_text(json.dumps({"runner":"flux","parent_runner":"unknown","t":time.time()}))
                self.assertEqual(p.schedule_idle_cutover(root,root,0,windows=True),"awaiting_parent_proof")
                (root/"runtime-isolation-status.json").write_text(json.dumps({"runner":"flux","parent_runner":"shared_flux_task","t":time.time()}))
                self.assertEqual(p.schedule_idle_cutover(root,root,1,windows=True),"not_required")
                self.assertEqual(p.schedule_idle_cutover(root,root,0,windows=True),"runner_not_verified")
                launch.assert_not_called()
    @unittest.skipUnless(os.name=="nt","Windows parser only, no scheduled task mutation")
    def test_cutover_script_parses_before_any_real_task_change(self):
        import json,time,base64
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();exe=root/"flux-python-test"/"python.exe";exe.parent.mkdir();exe.write_bytes(b"fixture")
            (root/"integrated-cycle.json").write_text(json.dumps({"pid":os.getpid(),"phase":"cycle_finished","current_stage":None,"updated_at":time.time()}))
            (root/"runtime-isolation-status.json").write_text(json.dumps({"runner":"flux","parent_runner":"shared_flux_task","t":time.time()}))
            script=root/"run-factory.ps1"
            script.write_text("$env:FLUX_TITAN_DATA = '"+str(root)+"'\n# runner.lock\n& '"+str(exe)+"' -E -s -S -B flux/factory/factory.py --progressive\n",encoding="utf8")
            with patch.object(p.sys,"executable",str(exe)),patch.object(p.subprocess,"Popen") as launch:
                launch.return_value.poll.return_value=0
                self.assertEqual(p.schedule_idle_cutover(root,root,0),"checking")
                raw=launch.call_args.args[0][-1]
            # Parse only; absolutely no execution of Stop-ScheduledTask.
            self.assertLess(len(raw),30000)
            source=root/"cutover-for-parse.ps1";source.write_text(base64.b64decode(raw).decode("utf-16le"),encoding="utf-8-sig")
            parser="$s=Get-Content -LiteralPath '"+str(source).replace("'","''")+"' -Raw; $e=$null;$t=$null;[System.Management.Automation.Language.Parser]::ParseInput($s,[ref]$t,[ref]$e)|Out-Null;if($e.Count){$e|Out-String;exit 1}"
            r=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-EncodedCommand",base64.b64encode(parser.encode("utf-16le")).decode()],capture_output=True,timeout=20)
            # Avoid any raw Windows process details in error output.
            self.assertEqual(r.returncode,0)
            # Execute only the identity function against disposable task records.
            # The part of the production script capable of stopping a task is excluded.
            prefix=source.read_text(encoding="utf-8-sig").split("\ntry {\n $runner=Inspect-Task",1)[0]
            self.assertNotIn("Stop-ScheduledTask",prefix)
            fixture=r'''
$me=[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$task=@{State='Running';Settings=@{MultipleInstances='IgnoreNew'};Principal=@{UserId=$me};Actions=@(@{Execute='PowerShell.exe';Arguments=('-noprofile -executionpolicy bypass -file "'+$c.scripts[0]+'"')})}
$watch=@{State='Ready';Settings=@{MultipleInstances='IgnoreNew'};Principal=@{UserId=$me};Triggers=@(@{Enabled=$true;Repetition=@{Interval='PT2M'}});Actions=@(@{Execute='powershell.exe';Arguments='-NoProfile -NonInteractive -Command "if ((Get-ScheduledTask -TaskName ''LEVIF FLUX TITAN'' -ErrorAction Stop).State -eq ''Ready'') { Start-ScheduledTask -TaskName ''LEVIF FLUX TITAN'' }"'})}
function Get-ScheduledTaskInfo {
 param($TaskName,$TaskPath,$ErrorAction)
 @{NextRunTime=(Get-Date).AddMinutes(2)}
}
function Export-ScheduledTask {param($TaskName,$TaskPath,$ErrorAction) '<Task>fixture only</Task>'}
function Enable-ScheduledTask {param($InputObject,$ErrorAction) $watch.State='Ready'}
function New-ScheduledTaskAction {param($Execute,$Argument) @{Execute=$Execute;Arguments=$Argument}}
function Set-ScheduledTask {
 param($TaskName,$TaskPath,$Action,$ErrorAction)
 if($TaskName -ne 'LEVIF FLUX TITAN Watchdog'){throw 'Unexpected task'}
 $watch.Actions=@($Action)
}

function Get-ScheduledTask {
 param($TaskName,$TaskPath,$ErrorAction)
 if($TaskName -eq 'LEVIF FLUX TITAN'){return $task}
 if($TaskName -eq 'LEVIF FLUX TITAN Watchdog'){return $watch}
 throw 'Unknown task'
}
if ((Inspect-Task) -ine $c.scripts[0]) {exit 11}
$task.State='Ready'
if ((Inspect-Task) -or $script:guard -ne 'deferred_task_state') {exit 12}
$task.State='Running'
$owner=$task.Principal.UserId; $task.Principal.UserId='S-1-5-18'
if($owner -ne 'S-1-5-18' -and ((Inspect-Task) -or $script:guard -ne 'deferred_task_owner')) {exit 13}
$task.Principal.UserId=$owner
$argsBefore=$task.Actions[0].Arguments
$task.Actions[0].Arguments+=' -Extra'
if ((Inspect-Task) -or $script:guard -ne 'deferred_task_action') {exit 14}
$task.Actions[0].Arguments=$argsBefore
$c.allow_watch_enable=$false
$watch.State='Disabled'
if ((Inspect-Task) -or $script:guard -ne 'deferred_watchdog_disabled') {exit 15}
$c.allow_watch_enable=$true
if ((Inspect-Task) -ine $c.scripts[0] -or $watch.State -ne 'Ready') {exit 16}
if (@(Get-ChildItem -LiteralPath $c.state -Filter 'flux-watchdog-backup-*.xml').Count -ne 1) {exit 17}
$original=$watch.Actions[0].Arguments
$watch.Actions[0].Arguments=$original.Replace('-NoProfile','-noprofile -WindowStyle Hidden')
if ((Inspect-Task) -ine $c.scripts[0]) {exit 18}
$watch.Actions[0].Arguments=$original.Replace('LEVIF FLUX TITAN','LABIEO')
if ((Inspect-Task) -or $script:guard -ne 'deferred_watchdog_command') {exit 19}
$watch.Actions[0].Arguments=$original
$watch.Triggers[0].Repetition.Interval='PT15M'
if ((Inspect-Task) -or $script:guard -ne 'deferred_watchdog_trigger') {exit 20}
$watch.Triggers[0].Repetition.Interval='PT0H2M0S'
if ((Inspect-Task) -ine $c.scripts[0]) {exit 21}
$watch.Actions[0].Arguments='-NoProfile -Command "if ((Get-ScheduledTask -TaskName ''LEVIF FLUX TITAN'').State -eq ''Ready'') { Start-ScheduledTask -TaskName ''LEVIF FLUX TITAN'' }"'
if ((Inspect-Task) -ine $c.scripts[0]) {exit 22}
if ($watch.Actions[0].Arguments -cne $original) {exit 23}
if (@(Get-ChildItem -LiteralPath $c.state -Filter 'flux-watchdog-action-backup-*.xml').Count -ne 1) {exit 24}
$watch.Actions[0].Arguments='-NoProfile -Command "Start-ScheduledTask -TaskName ''LABIEO''"'
if ((Inspect-Task) -or $script:guard -ne 'deferred_watchdog_command') {exit 25}
if (@(Get-ChildItem -LiteralPath $c.state -Filter 'flux-watchdog-action-backup-*.xml').Count -ne 1) {exit 26}
. $c.guard_file
$validLegacy=@'
$t=Get-ScheduledTask -TaskName 'LEVIF FLUX TITAN'; if($t.State -eq 'Ready'){Start-ScheduledTask -InputObject $t}
'@
$invalidLegacy=@'
$env:PATH='x'; Start-ScheduledTask -TaskName 'LEVIF FLUX TITAN'
'@
$crossLegacy=@'
Start-ScheduledTask -TaskName 'LEVIF FLUX TITAN';Start-ScheduledTask -TaskName 'LABIEO'
'@
if (!(Test-FluxWatchdogBody $validLegacy)) {exit 27}
if (Test-FluxWatchdogBody $invalidLegacy) {exit 28}
if (Test-FluxWatchdogBody $crossLegacy) {exit 29}
# Model only the cadence guards; never execute the stop/restart section.
$watch.Actions[0].Arguments=$original
$c.cadence=$true
$c.fingerprint=(Get-FluxRunnerHash $c.scripts[0])
$c.allow_watch_enable=$false
if ((Inspect-Task) -ine $c.scripts[0]) {exit 30}
$mtime=(Get-Item -LiteralPath $c.scripts[0]).LastWriteTimeUtc
if (!(Test-CadenceParent ($mtime.AddSeconds(-1)) $c.scripts[0])) {exit 31}
if (Test-CadenceParent ($mtime.AddSeconds(1)) $c.scripts[0]) {exit 32}
if (Test-CadenceParent $null $c.scripts[0]) {exit 33}
$c.fingerprint='0000000000000000000000000000000000000000000000000000000000000000'
if ((Inspect-Task) -or $script:guard -ne 'deferred_cadence_hash') {exit 34}


'''
            fixture=fixture.replace("$c.fingerprint=(Get-FluxRunnerHash $c.scripts[0])","$c.fingerprint=\'"+hashlib.sha256(script.read_bytes()).hexdigest()+"\'")
            source.write_text(prefix+"\n"+fixture,encoding="utf-8-sig")
            r=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",str(source)],capture_output=True,timeout=20)
            self.assertEqual(r.returncode,0, r.stderr.decode("utf8",errors="replace")[-1200:])
    @unittest.skipUnless(os.name=="nt" and os.environ.get("FLUX_RUNTIME_RELEASE_TEST")=="1","Explicit disposable Windows vendor runtime validation")
    def test_actual_pinned_portable_runtime_with_tk(self):
        arch=p.architecture();self.assertIn(arch,p.ASSETS)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();a=root/"runtime.tar.gz";p.download(a,arch)
            dest=p.extract_verified(a,root,arch)
            self.assertTrue(p.valid_core(dest,arch))
            self.assertTrue(p.probe(dest/"python/python.exe",tk_window=True))
            self.assertTrue((dest/"python/pythonw.exe").is_file())
            self.assertFalse(p.foreign(dest))
if __name__=="__main__":unittest.main()

