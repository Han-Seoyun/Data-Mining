"""Bounded failure-recovery tests. No network calls or report delivery."""
import json
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

import complete_run as flow
import compose
from test_complete_run import inspected, mock_provider, sample


def job_with_charts(path):
    path.mkdir(exist_ok=True)
    for key in ("priority_network", "priority_ranks", "priority_human"):
        (path / f"{key}.png").write_bytes(
            (compose.ROOT / f"experiment/figures/{key}.png").read_bytes())


class ExtraRecoveryTests(unittest.TestCase):
    def test_provider_retry_classification_is_bounded(self):
        self.assertTrue(flow.retryable_provider(RuntimeError("Upstage HTTP 429")))
        self.assertTrue(flow.retryable_provider(subprocess.TimeoutExpired("opencode", 600)))
        self.assertFalse(flow.retryable_provider(RuntimeError("Upstage HTTP 403")))
        self.assertFalse(flow.retryable_provider(RuntimeError("API key is missing")))

    def test_transient_provider_failure_gets_one_fresh_call(self):
        with TemporaryDirectory() as tmp:
            job = Path(tmp)
            job_with_charts(job / "charts")
            good = mock_provider(sample())
            calls = 0

            def route(folder, name, prompt):
                nonlocal calls
                calls += 1
                if calls == 1:
                    raise RuntimeError("Upstage HTTP 503")
                return good.side_effect(folder, name, prompt)

            flow.run_complete(job, "write", 2, invoke=route, inspect_fn=inspected)
            state = json.loads((job / "completion.json").read_text(encoding="utf8"))
            self.assertEqual(state["attempt"], 2)
            self.assertEqual(state["problems"][0]["stage"], "provider")
            self.assertEqual(calls, 2)
            self.assertTrue((job / "report.docx").is_file())

    def test_permanent_auth_failure_does_not_retry(self):
        with TemporaryDirectory() as tmp:
            job = Path(tmp)
            job_with_charts(job / "charts")
            invoke = Mock(side_effect=RuntimeError("Upstage HTTP 401"))
            with self.assertRaises(RuntimeError):
                flow.run_complete(job, "write", 2, invoke=invoke)
            self.assertEqual(invoke.call_count, 1)
            state = json.loads((job / "completion.json").read_text(encoding="utf8"))
            self.assertEqual(state["status"], "incomplete")

    def test_render_timeout_reuses_same_solar_response(self):
        with TemporaryDirectory() as tmp:
            job = Path(tmp)
            job_with_charts(job / "charts")
            invoke = mock_provider(sample())
            # The second call performs the actual local render without another author call.
            real = flow.render
            calls = 0
            def flaky(folder):
                nonlocal calls
                calls += 1
                if calls == 1:
                    raise subprocess.TimeoutExpired("render", 90)
                real(folder)

            flow.run_complete(job, "write", 2, invoke=invoke, render_fn=flaky, inspect_fn=inspected)
            self.assertEqual(invoke.call_count, 1)
            self.assertEqual(calls, 2)

    def test_transient_inspection_failure_reuses_draft(self):
        with TemporaryDirectory() as tmp:
            job = Path(tmp)
            job_with_charts(job / "charts")
            invoke = mock_provider(sample())
            calls = 0
            def flaky(folder):
                nonlocal calls
                calls += 1
                if calls == 1:
                    raise OSError("temporary Word automation failure")
                inspected(folder)

            flow.run_complete(job, "write", 2, invoke=invoke, inspect_fn=flaky)
            self.assertEqual(invoke.call_count, 1)
            self.assertEqual(calls, 2)
            self.assertTrue((job / "report.docx").is_file())


if __name__ == "__main__":
    unittest.main()
