"""Exercise the actual generation entry point using isolated, offline provider fixtures."""
import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from docx import Document
import complete_run
import compose
import recovery
import reproduce
import solar
from test_complete_run import mock_provider, sample
from test_retry_feedback import response


class RecoveryDelivery(TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.job = self.root / "outside"
        for name in ("skill", "experiment", "data", "report", "outside"):
            (self.root / name).mkdir()
        (self.root / "report" / "previous.docx").write_bytes(b"previous")

    def generate_failure(self):
        with patch.object(reproduce, "ROOT", self.root), \
                patch("scratch.configure", return_value=self.root), \
                patch("bootstrap.ensure", return_value=Path(reproduce.sys.executable)), \
                patch.object(reproduce.tempfile, "mkdtemp", return_value=str(self.job)), \
                patch.object(reproduce.subprocess, "run", return_value=Mock(returncode=1)):
            self.assertEqual(reproduce.main(["--generate"]), 2)
        output = self.root / "report"
        self.assertEqual((output / "previous.docx").read_bytes(), b"previous")
        paths = list(output.glob("Reproduction_*.docx"))
        self.assertEqual(len(paths), 1)
        return paths[0], Document(paths[0])

    def test_truncated_text_and_missing_completion(self):
        raw = ('{"title":"Results","overview":["Overview."],"sections":[{"heading":"Findings",'
               '"blocks":[["P","Complete finding [26]."],["TABLE","db_questions","Scope [24]."],'
               '["FIG","priority_ranks","Candidate ranks [26]."],["P","Unfinished')
        result = Mock(status_code=200)
        result.json.return_value = dict(id="fixture", model=solar.MODEL, choices=[
            dict(finish_reason="length", message=dict(content=raw))])
        folder = self.job / "complete-1"
        with patch.dict("os.environ", UPSTAGE_API_KEY="fixture"), self.assertRaises(ValueError):
            solar.request(folder, compose.packet("complete"), post=Mock(return_value=result))
        with self.assertRaises(ValueError):
            complete_run.load(folder)
        path, doc = self.generate_failure()
        self.assertTrue(path.name.endswith("_Partial.docx"))
        paragraphs = [p.text for p in doc.paragraphs]
        self.assertIn(compose.REPORT_TITLE, paragraphs)
        self.assertNotIn("Results", paragraphs)
        self.assertIn("Complete finding [26].", paragraphs)
        self.assertNotIn("Unfinished", str(paragraphs))
        self.assertEqual(len(doc.inline_shapes), 1)
        self.assertEqual(len(doc.tables), 1)
        self.assertIn("References", paragraphs)
        recovered=[p for p in doc.paragraphs if p.style.name=="Caption"]
        self.assertEqual(len(recovered),2)
        for caption in recovered:
            self.assertIn("(Source: experiment/",caption.runs[-1].text)
            self.assertEqual([r.font.size.pt for r in caption.runs],[10,8])

    def test_repeated_local_render_failure_keeps_visuals_and_prose(self):
        charts = self.job / "charts"
        charts.mkdir()
        for key in ("priority_network", "priority_ranks", "priority_human"):
            (charts / (key + ".png")).write_bytes(
                (compose.ROOT / compose.charts()[key]["source"]).read_bytes())
        invoke = mock_provider(sample())
        with self.assertRaises(RuntimeError):
            complete_run.run_complete(self.job, "write", 2, invoke=invoke,
                render_fn=Mock(side_effect=ValueError("fixture layout failure")))
        self.assertEqual(invoke.call_count, 1)
        path, doc = self.generate_failure()
        self.assertTrue(path.name.endswith("_Partial.docx"))
        self.assertEqual(len(doc.inline_shapes), 3)
        self.assertGreaterEqual(len(doc.tables), 2)
        self.assertIn("synerg", " ".join(p.text for p in doc.paragraphs).lower())

    def test_tampered_answer_yields_only_diagnostic_and_frozen_visuals(self):
        folder = self.job / "complete-1"
        response(folder, compose.packet("complete"), sample(), "mock")
        (folder / "answer.txt").write_text('{"overview":["TAMPERED"]}', encoding="utf8")
        path, doc = self.generate_failure()
        self.assertTrue(path.name.endswith("_Error.docx"))
        self.assertNotIn("TAMPERED", str([p.text for p in doc.paragraphs]))
        self.assertEqual(len(doc.inline_shapes), 3)

    def test_standard_library_error_docx_opens(self):
        doc = Document(BytesIO(recovery.plain_document(["Error & diagnostic"])))
        self.assertEqual(doc.paragraphs[0].text, "Error & diagnostic")

    def test_bare_path_and_swapped_table_tag(self):
        data = json.loads(sample())
        block = next(b for b in data["sections"][0]["blocks"] if b[1] == "db_questions")
        block[:] = ["FIG", "db_questions", "Codes resolve in experiment/display_sources.csv [24]."]
        plan, sections = complete_run.decode(json.dumps(data), recover=True)
        lines = complete_run.validate(None, plan, sections)
        self.assertIn(("TABLE", block[2] + "  (Source: experiment/tables/db_questions.csv)"), lines)
