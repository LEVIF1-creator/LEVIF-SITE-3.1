"""Local stage/identity tests; Windows scheduler execution is native fixture only."""
import hashlib
import os
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import headless_runtime as h
import headless_entry as e
import python_runtime as p


class HeadlessStageTests(unittest.TestCase):
    def test_activation_enabled_after_native_validation(self):self.assertTrue(p.HEADLESS_MIGRATION_READY)

    def test_staged_exact_identity_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            state=Path(td).resolve();exe=state/'flux-python-fixture'/'python'/'python.exe'
            exe.parent.mkdir(parents=True);exe.write_bytes(b'python');exe.with_name('pythonw.exe').write_bytes(b'gui')
            runner=state/'run-factory.ps1';runner.write_bytes(b'verified-runner')
            digest=hashlib.sha256(runner.read_bytes()).hexdigest()
            with patch.object(p,'valid_core',return_value=True),patch.object(p,'architecture',return_value='x86_64'),patch.object(p,'cadence_candidate',return_value=(str(runner),digest)):
                self.assertIsNone(h.expected(state,exe))
                target=h.expected(state,exe,prepare=True)
                self.assertIsNotNone(target)
                self.assertEqual(target,h.expected(state,exe))
                self.assertEqual(target['execute'],str(exe.with_name('pythonw.exe')))
                self.assertTrue(target['arguments'].startswith('-E -s -S -B "'))
                self.assertTrue(target['arguments'].endswith(target['receipt_sha']))
                self.assertEqual(Path(target['launcher']).read_bytes(),Path(e.__file__).read_bytes())
                self.assertEqual(hashlib.sha256(Path(target['receipt']).read_bytes()).hexdigest(),target['receipt_sha'])
                rec=Path(target['receipt']);rec.write_bytes(b'corrupted')
                self.assertIsNone(h.expected(state,exe));self.assertIsNone(h.expected(state,exe,prepare=True))
                self.assertEqual(rec.read_bytes(),b'corrupted')

    def test_source_runner_unverified_never_staged(self):
        with tempfile.TemporaryDirectory() as td:
            state=Path(td).resolve();exe=state/'flux-python-fixture'/'python'/'python.exe';exe.parent.mkdir(parents=True)
            with patch.object(p,'valid_core',return_value=True),patch.object(p,'architecture',return_value='x86_64'),patch.object(p,'cadence_candidate',return_value=None):
                self.assertIsNone(h.expected(state,exe,prepare=True))
                self.assertFalse((state/'flux-headless-entry.py').exists())

    def test_auxiliary_output_bounded_no_termination(self):
        import io
        class Proc:
            stdout=io.BytesIO(b'x'*100);wait=lambda self:23
        with tempfile.TemporaryDirectory() as td,patch.object(e,'MAX_LOG',16),patch.object(e,'MAX_AUX_LOG_TOTAL',40):
            state=Path(td)
            self.assertEqual(e.relay_output(Proc(),state),23)
            logs=list(state.glob('runner-headless-*.log'))
            self.assertEqual(sum(f.stat().st_size for f in logs),40)
            self.assertTrue(all(f.stat().st_size<=16 for f in logs))
            self.assertEqual(e.relay_output(Proc(),state),23)
            self.assertEqual(sum(f.stat().st_size for f in state.glob('runner-headless-*.log')),40)

    @unittest.skipUnless(os.name=='nt','Windows native PowerShell identity/parser fixture')
    def test_native_guard_valid_and_rejects_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            state=Path(td).resolve();fields={}
            for key,sha_key in [('execute','gui_sha'),('launcher','launcher_sha'),('receipt','receipt_sha'),('runner','runner_sha'),('python','python_sha'),('recovery','recovery_sha'),('backup','backup_sha')]:
                f=state/key;f.write_bytes(key.encode());fields[key]=str(f);fields[sha_key]=hashlib.sha256(f.read_bytes()).hexdigest()
            fields['arguments']='-E -s -S -B "fixture" '+'a'*64
            fields['second_execute']='powershell.exe'
            fields['second_args_sha']=hashlib.sha256(b'fixture rollback args').hexdigest()
            src=state/'guard-fixture.ps1'
            fixture=r"""
$h=ConvertFrom-Json $env:FLUX_HEADLESS_TEST
$me=[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$xmlText='<Task><Principals><Principal>fixture</Principal></Principals><Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy></Settings><Triggers><Trigger>fixture</Trigger></Triggers></Task>'
function Export-ScheduledTask {param($TaskName,$TaskPath,$ErrorAction) $xmlText}
$xml=[xml]$xmlText;$stable=@($xml.Task.Principals.OuterXml,$xml.Task.Settings.OuterXml,$xml.Task.Triggers.OuterXml)-join "`n"
$sha=[Security.Cryptography.SHA256]::Create();try{$stableHash=[BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($stable))).Replace('-','').ToLowerInvariant()}finally{$sha.Dispose()}
$h|Add-Member -NotePropertyName owner_sid -NotePropertyValue $me
$h|Add-Member -NotePropertyName stable_sha -NotePropertyValue $stableHash
$task=@{Actions=@(@{Execute=$h.execute;Arguments=$h.arguments;WorkingDirectory='' },@{Execute=$h.second_execute;Arguments='fixture rollback args';WorkingDirectory='' });Settings=@{MultipleInstances='IgnoreNew'};Principal=@{UserId=$me;LogonType='Interactive'}}
if (!(Test-FluxHeadlessAction $task $h)){exit 1}
$task.Actions[0].Arguments='wrong';if(Test-FluxHeadlessAction $task $h){exit 2};$task.Actions[0].Arguments=$h.arguments
$task.Actions[0].Execute='python.exe';if(Test-FluxHeadlessAction $task $h){exit 3};$task.Actions[0].Execute=$h.execute
$task.Actions[0].WorkingDirectory='bad';if(Test-FluxHeadlessAction $task $h){exit 4};$task.Actions[0].WorkingDirectory=''
$task.Principal.LogonType='Password';if(Test-FluxHeadlessAction $task $h){exit 5};$task.Principal.LogonType='Interactive'
$task.Settings.MultipleInstances='Parallel';if(Test-FluxHeadlessAction $task $h){exit 6};$task.Settings.MultipleInstances='IgnoreNew'
$task.Principal.UserId='S-1-5-18';if($me -ne 'S-1-5-18' -and (Test-FluxHeadlessAction $task $h)){exit 7};$task.Principal.UserId=$me
$task.Actions[1].Arguments='wrong second';if(Test-FluxHeadlessAction $task $h){exit 8};$task.Actions[1].Arguments='fixture rollback args'
$h.runner_sha='wrong';if(Test-FluxHeadlessAction $task $h){exit 9}
exit 0
"""
            src.write_text(h.PS_GUARD+fixture,encoding='utf-8-sig')
            env=dict(os.environ,FLUX_HEADLESS_TEST=json.dumps(fields))
            result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(src)],env=env,capture_output=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr.decode(errors='replace'))
            migration=Path(__file__).with_name('headless_migration.ps1')
            parse=r"$t=$null;$e=$null;[System.Management.Automation.Language.Parser]::ParseFile($env:FLUX_MIGRATION_TEST,[ref]$t,[ref]$e)|Out-Null;if($e.Count){$e|Out-String;exit 1}"
            for script in (migration,migration.with_name('headless_rollback.ps1')):
                env['FLUX_MIGRATION_TEST']=str(script)
                result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',parse],env=env,capture_output=True,timeout=30)
                self.assertEqual(result.returncode,0,result.stdout.decode(errors='replace'))

if __name__=='__main__':unittest.main()
