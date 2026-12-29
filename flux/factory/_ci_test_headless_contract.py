"""Experimental Windows-only headless launch proof; no TITAN task or data touched."""
import ctypes
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

class HeadlessContract(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt', 'Windows native launch contract')
    def test_powershell_headless_output_and_exit(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td)
            script=base/'fixture.ps1'
            script.write_text('''
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class HeadlessFixture {
 [DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();
}
"@
if ([HeadlessFixture]::GetConsoleWindow() -ne [IntPtr]::Zero) {exit 99}
Write-Output 'flux-headless-fixture-ok'
[Console]::Error.WriteLine('flux-headless-fixture-stderr')
exit 7
''',encoding='utf-8-sig')
            system=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
            log=base/'fixture-headless.log'
            with log.open('wb') as out:
                result=subprocess.run([str(system), '-NoProfile','-ExecutionPolicy','Bypass','-File',str(script)],stdin=subprocess.DEVNULL, stdout=out,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=40)
            self.assertEqual(result.returncode,7)
            content=log.read_bytes().replace(b'\x00',b'')
            self.assertIn(b'flux-headless-fixture-ok',content)
            self.assertIn(b'flux-headless-fixture-stderr',content)

if __name__=='__main__': unittest.main()
