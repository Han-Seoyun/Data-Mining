"""Delivery and page-inspection regressions without model or Word calls."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import complete_run
import compose
import reproduce


class DeliveryReproductionTests(unittest.TestCase):
    def _review_attempt(self, job, number, payload):
        folder = job / f"complete-{number}"
        folder.mkdir()
        (folder / "answer.txt").write_text(payload, encoding="utf8")
        (folder / "render.json").write_text(
            json.dumps({"sha256": compose.sha(job / f"review-only-{number}.docx")}),
            encoding="utf8",
        )

    def test_latest_inspected_review_is_delivered_to_nested_folder(self):
        with TemporaryDirectory() as tmp:
            job = Path(tmp) / "job with spaces"
            job.mkdir()
            for number, data in ((1, b"first"), (2, b"corrected")):
                (job / f"review-only-{number}.docx").write_bytes(data)
                self._review_attempt(job, number, "{}")
            state = {
                "status": "review_only",
                "drafts": ["review-only-1.docx", "review-only-2.docx"],
                "draft_hashes": {
                    f"review-only-{n}.docx": compose.sha(job / f"review-only-{n}.docx")
                    for n in (1, 2)
                },
                "problems": [
                    {"attempt": 1, "stage": "inspection", "reason": "Word unavailable"},
                    {"attempt": 2, "stage": "inspection", "reason": "Word unavailable"},
                ],
            }
            (job / "completion.json").write_text(json.dumps(state), encoding="utf8")
            destination = Path(tmp) / "new" / "nested" / "report"
            with patch.object(complete_run, "load", return_value=({}, [])):
                delivered = reproduce.deliver_review(job, destination)
            self.assertEqual(delivered.read_bytes(), b"corrected")
            self.assertEqual(delivered.parent, destination)

    def test_integrity_failure_is_never_delivered(self):
        with TemporaryDirectory() as tmp:
            job = Path(tmp)
            source = job / "review-only-1.docx"
            source.write_bytes(b"unsafe")
            folder = job / "complete-1"
            folder.mkdir()
            digest = compose.sha(source)
            (folder / "render.json").write_text(json.dumps({"sha256": digest}), encoding="utf8")
            state = {
                "status": "review_only",
                "drafts": [source.name],
                "draft_hashes": {source.name: digest},
                "problems": [{"attempt": 1, "stage": "integrity", "reason": "mismatch"}],
            }
            (job / "completion.json").write_text(json.dumps(state), encoding="utf8")
            with patch.object(complete_run, "load", return_value=({}, [])):
                self.assertIsNone(reproduce.deliver_review(job, job / "out"))

    def test_page_artifacts_are_bound_to_document_folder(self):
        source = (Path(__file__).parent / "inspect_pages.py").read_text(encoding="utf8")
        self.assertIn("output_dir=doc.parent", source)
        self.assertNotIn("Path('pagination.json')", source)
        self.assertNotIn("pic.save('page'", source)
        self.assertNotIn("im.save('pages.png')", source)

    def test_word_logon_recovery_preserves_the_same_docx(self):
        source = (Path(__file__).parent / "inspect_pages.py").read_text(encoding="utf8")
        self.assertIn("pythoncom.GetActiveObject('Word.Application')", source)
        self.assertIn("word_layout='unavailable'", source)
        self.assertIn("pipeline.py','replay',str(output_dir.parent)", source)
        self.assertNotIn("Document()", source)

    def test_logon_session_failure_is_not_retried_immediately(self):
        operation = Mock(side_effect=RuntimeError("Word automation logon session unavailable"))
        with self.assertRaisesRegex(RuntimeError, "logon session"):
            complete_run.retry_local(operation, "inspection", [])
        operation.assert_called_once()


if __name__ == "__main__":
    unittest.main()
