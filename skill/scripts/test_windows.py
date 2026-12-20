"""Windows setup smoke tests. No package downloads, credentials or model calls."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import bootstrap
import solar

ROOT = bootstrap.ROOT
SCRIPT = ROOT / "skill/scripts/windows.ps1"
REFS = ROOT / "skill/references"


class WindowsSetup(unittest.TestCase):
    def test_frozen_dependencies_and_guide(self):
        lock = (REFS / "windows-py312.lock").read_text(encoding="ascii").lower().splitlines()
        for f in (REFS / "requirements.txt", REFS / "study/figure-requirements.txt"):
            for spec in f.read_text(encoding="utf8").lower().splitlines():
                if "==" in spec:
                    self.assertIn(spec.split(";")[0], lock)
        self.assertTrue(any(row.startswith("pymupdf==") for row in lock))
        self.assertEqual(solar.contract()["reasoning_effort"], "max")
        self.assertIn("windows.ps1", (REFS / "windows.md").read_text(encoding="utf8"))

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell.exe"), "Windows CLI")
    def test_run_prompt_and_child_exit_status_with_fake_omx(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            # A stub CLI records only argv. No external agent may run in this test.
            (path / "omx.cmd").write_text(
                '@echo off\n"%TEST_PY%" -B "%~dp0capture.py" %*\nexit /b %errorlevel%\n', encoding="ascii")
            (path / "capture.py").write_text(
                'import json,sys,pathlib\n'
                'pathlib.Path(__file__).with_suffix(".json").write_text(json.dumps(sys.argv[1:]))\n'
                'sys.exit(17)\n', encoding="ascii")
            import sys
            env = dict(os.environ, UPSTAGE_API_KEY="only-an-argv-test", TEST_PY=sys.executable,
                       SOLAR_WORK_ROOT=str(path / "outside work"), DATAMINING_PYTHON312=sys.executable)
            env["PATH"] = str(path) + os.pathsep + os.environ["PATH"]
            result = subprocess.run(["powershell.exe", "-NoProfile", "-File", str(SCRIPT), "-Mode", "Run"],
                                    cwd=path, env=env, capture_output=True, timeout=40)
            self.assertEqual(result.returncode, 17, result.stderr[:250])
            args = json.loads((path / "capture.json").read_text())
            prompt = json.loads((REFS / "contract/generation_record.json").read_text(encoding="utf8"))["user_prompt"]
            self.assertEqual(args[0], "exec")
            self.assertEqual(args[-1], prompt)
            self.assertEqual(args.count(prompt), 1)
            self.assertIn("--no-subagents", args)
            self.assertNotIn(env["UPSTAGE_API_KEY"], str(args))
            self.assertNotIn(env["UPSTAGE_API_KEY"].encode(), result.stdout + result.stderr)
            (path / "omx.cmd").write_text("@echo off\nexit /b 0\n", encoding="ascii")
            empty = subprocess.run(["powershell.exe", "-NoProfile", "-File", str(SCRIPT), "-Mode", "Run"],
                                   cwd=path, env=env, capture_output=True, timeout=40)
            self.assertEqual(empty.returncode, 3, "An empty CLI success cannot be reported as a delivered file")
