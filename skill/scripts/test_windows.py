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
    @unittest.skipUnless((ROOT / "README.md").exists(), "Three-folder input")
    def test_root_pip_entry_matches_windows_setup(self):
        lines = (ROOT / "requirements.txt").read_text(encoding="ascii").splitlines()
        self.assertEqual([s.strip() for s in lines if s.strip() and not s.startswith("#")], [
            "--only-binary :all:",
            "-c skill/references/windows-py312.lock",
            "-r skill/references/requirements.txt",
        ])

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
    def test_run_recovers_review_after_outer_zero_or_review_exit(self):
        """Exercise the real PS wrapper with dummy bytes and an offline inspection stub."""
        import sys
        from test_external_word_replay import ExternalWordReplayTests
        for outer, inspection in ((0, 0), (2, 0), (0, 1)):
            with self.subTest(outer=outer, inspection=inspection), tempfile.TemporaryDirectory() as temp:
                root = Path(temp) / "repository"
                root.mkdir()
                job, review, pipeline = ExternalWordReplayTests().fixture(root)
                work = Path(temp) / "outside work"
                work.mkdir()
                (root / "skill/references/contract").mkdir(parents=True)
                shutil.copy(REFS / "contract/generation_record.json", root / "skill/references/contract")
                for name in ("windows.ps1", "external_word_replay.py"):
                    shutil.copy(SCRIPT.parent / name, pipeline.parent)
                previous = review.parent / "earlier.docx"
                previous.write_bytes(b"untouched")
                staged = root / "fixture.bin"
                review.rename(staged)
                (root / "omx.cmd").write_text(
                    '@echo off\n"%TEST_PY%" -B "%~dp0fixture.py"\nexit /b %errorlevel%\n', encoding="ascii")
                (root / "fixture.py").write_text(
                    'from pathlib import Path\n'
                    f'Path({str(job)!r}).rename({str(work/job.name)!r})\n'
                    f'Path({str(staged)!r}).rename({str(review)!r})\n'
                    f'raise SystemExit({outer})\n', encoding="utf8")
                pipeline.write_text(
                    'from pathlib import Path\nimport os,sys,hashlib,json\n'
                    'assert sys.argv[1]=="replay" and "UPSTAGE_API_KEY" not in os.environ\n'
                    'job=Path(sys.argv[2])\n(job/"once").touch(exist_ok=False)\n'
                    f'if {inspection}: raise SystemExit(1)\n'
                    'output=job/"report.docx"\noutput.write_bytes(b"checked")\n'
                    '(job/"completion.json").write_text(json.dumps(dict(status="passed",'
                    'output=output.name,sha256=hashlib.sha256(output.read_bytes()).hexdigest())))\n',
                    encoding="utf8")
                env = dict(os.environ, UPSTAGE_API_KEY="test", TEST_PY=sys.executable,
                           SOLAR_WORK_ROOT=str(work), DATAMINING_PYTHON312=sys.executable)
                env["PATH"] = str(root) + os.pathsep + env["PATH"]
                result = subprocess.run(["powershell.exe","-NoProfile","-File",
                                         str(pipeline.with_name("windows.ps1")), "-Mode","Run"],
                                        env=env, cwd=root, capture_output=True, timeout=40)
                self.assertTrue((work/job.name/"once").is_file(), result.stderr[:350])
                self.assertEqual(result.returncode, 2 if inspection else 0, result.stderr[:350])
                self.assertEqual(previous.read_bytes(), b"untouched")
                only, = [f for f in review.parent.glob("*.docx") if f != previous]
                self.assertEqual(only.read_bytes(), b"solar review" if inspection else b"checked")
                self.assertEqual(only == review, bool(inspection))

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
