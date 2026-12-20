"""Offline tests for the desktop Word replay boundary."""
import json
from datetime import datetime
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from contextlib import redirect_stderr

import external_word_replay as replay


class ExternalWordReplayTests(unittest.TestCase):
    def fixture(self, root: Path):
        job = root / "solar-reproduction-test"
        job.mkdir()
        delivered = root / "report" / "Reproduction_2026-01-02_03-04-05_006789_Solar_Mini_4.5_MAX_Review.docx"
        delivered.parent.mkdir()
        delivered.write_bytes(b"solar review")
        state = {
            "status": "review_only",
            "drafts": ["review-only-1.docx"],
            "draft_hashes": {"review-only-1.docx": replay.sha256(delivered)},
            "problems": [{"attempt": 1, "stage": "inspection",
                          "reason": "Word page inspection failed: " + json.dumps({
                              "sha256": replay.sha256(delivered),
                              "word_layout": "unavailable",
                              "reason": replay.WORD_LOGON_FAILURE,
                          })}],
        }
        (job / "completion.json").write_text(json.dumps(state), encoding="utf8")
        pipeline = root / "skill" / "scripts" / "pipeline.py"
        pipeline.parent.mkdir(parents=True)
        pipeline.write_text("# test entry", encoding="utf8")
        return job, delivered, pipeline

    def test_recovery_uses_replay_and_leaves_exactly_one_approved_docx(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            job, delivered, pipeline = self.fixture(root)

            def local_replay(argv, **kwargs):
                self.assertEqual(argv[-2:], ["replay", str(job.resolve())])
                self.assertNotIn("UPSTAGE_API_KEY", kwargs["env"])
                approved = job / "report.docx"
                approved.write_bytes(b"approved after Word")
                (job / "completion.json").write_text(json.dumps({
                    "status": "passed", "output": "report.docx",
                    "sha256": replay.sha256(approved),
                }), encoding="utf8")
                return SimpleNamespace(returncode=0)

            with patch.dict(replay.os.environ, {"UPSTAGE_API_KEY": "must-not-reach-replay"}):
                target = replay.recover(job, delivered, pipeline, run=local_replay)
            self.assertEqual(target.read_bytes(), b"approved after Word")
            self.assertEqual(list(delivered.parent.glob("*.docx")), [target])
            self.assertNotIn("Review", target.name)

    def test_wrong_failure_never_runs_replay_or_changes_delivery(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            job, delivered, pipeline = self.fixture(root)
            state = json.loads((job / "completion.json").read_text())
            state["problems"][0]["reason"] = "Scientific evidence failed"
            (job / "completion.json").write_text(json.dumps(state), encoding="utf8")
            operation = Mock()
            with self.assertRaisesRegex(ValueError, "not eligible"):
                replay.recover(job, delivered, pipeline, run=operation)
            operation.assert_not_called()
            self.assertEqual(delivered.read_bytes(), b"solar review")

    def test_failed_replay_preserves_original_review(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            job, delivered, pipeline = self.fixture(root)
            operation = Mock(return_value=SimpleNamespace(returncode=9))
            with self.assertRaisesRegex(RuntimeError, "exited 9"):
                replay.recover(job, delivered, pipeline, run=operation)
            self.assertEqual(delivered.read_bytes(), b"solar review")
            self.assertEqual(list(delivered.parent.glob("*.docx")), [delivered])

    def test_replacement_failure_keeps_one_copy_of_original(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            delivered = root / "one_Review.docx"
            approved = root / "approved.docx"
            delivered.write_bytes(b"original review")
            approved.write_bytes(b"approved")
            real_replace = replay.os.replace

            def fail_final(source, destination):
                if Path(source).suffix == ".tmp":
                    raise OSError("simulated final replacement failure")
                return real_replace(source, destination)

            with patch.object(replay.os, "replace", side_effect=fail_final):
                with self.assertRaisesRegex(OSError, "simulated"):
                    replay.replace_delivery(delivered, approved)
            documents = list(root.glob("*.docx"))
            self.assertEqual(len(documents), 2)  # approved source plus one delivery
            remaining = next(path for path in documents if path != approved)
            self.assertEqual(remaining.read_bytes(), b"original review")
            self.assertIn("Review", remaining.name)

    def test_previous_corrected_attempt_is_allowed_but_latest_must_match(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            job, delivered, pipeline = self.fixture(root)
            state = json.loads((job / "completion.json").read_text())
            state["problems"].insert(0, {
                "attempt": 1, "stage": "evidence", "reason": "corrected before retry"
            })
            state["problems"][-1]["attempt"] = 2
            state["drafts"].append("review-only-2.docx")
            state["draft_hashes"]["review-only-2.docx"] = replay.sha256(delivered)
            (job / "completion.json").write_text(json.dumps(state), encoding="utf8")
            self.assertTrue(replay.eligible(job, delivered))
            state["problems"].append({"attempt": 2, "stage": "integrity", "reason": "later failure"})
            (job / "completion.json").write_text(json.dumps(state), encoding="utf8")
            self.assertFalse(replay.eligible(job, delivered))

    def test_malformed_output_name_and_delivery_path_are_rejected(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            job, delivered, pipeline = self.fixture(root)
            unsafe = root / "unsafe.docx"
            delivered.rename(unsafe)
            with self.assertRaisesRegex(ValueError, "Unsafe external"):
                replay.recover(job, unsafe, pipeline, run=Mock())
            approved = job / "report.docx"
            approved.write_bytes(b"approved")
            (job / "completion.json").write_text(json.dumps({
                "status": "passed", "output": "../report.docx",
                "sha256": replay.sha256(approved),
            }), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "Unsafe replay output"):
                replay.approved_output(job)

    def test_existing_final_name_does_not_replace_any_file(self):
        class FrozenDateTime:
            @classmethod
            def now(cls):
                return datetime(2026, 1, 2, 3, 4, 5, 6789)

        with TemporaryDirectory() as temp:
            root = Path(temp)
            delivered = root / "one_Review.docx"
            approved = root / "approved.docx"
            delivered.write_bytes(b"review")
            approved.write_bytes(b"approved")
            occupied = root / "Reproduction_2026-01-02_03-04-05_006789_Solar_Mini_4.5_MAX.docx"
            occupied.write_bytes(b"existing")
            with patch.object(replay, "datetime", FrozenDateTime):
                with self.assertRaisesRegex(FileExistsError, "already exists"):
                    replay.replace_delivery(delivered, approved)
            self.assertEqual(delivered.read_bytes(), b"review")
            self.assertEqual(occupied.read_bytes(), b"existing")

    def test_cli_failure_is_concise_and_returns_review_status(self):
        error = StringIO()
        with patch.object(replay, "recover", side_effect=ValueError("details must stay local")):
            with redirect_stderr(error):
                code = replay.main(["--job", "job", "--delivered", "review.docx",
                                    "--pipeline", "pipeline.py"])
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", error.getvalue())
        self.assertNotIn("details must stay local", error.getvalue())

    def test_recorded_pipeline_replay_routes_to_complete_run(self):
        source = (Path(__file__).parent / "pipeline.py").read_text(encoding="utf8")
        self.assertIn("if recorded or", source)
        self.assertIn("return run_complete(job,args.mode,args.max_attempts)", source)


if __name__ == "__main__":
    unittest.main()
