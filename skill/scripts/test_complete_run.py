"""Synthetic fixtures only. No live generation."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from docx import Document
import complete_run as flow
import compose
import pipeline
import recovery
from test_retry_feedback import response
from test_evidence_gate import PLAN,CLOSE,gate,course_blocks


RULE = ("Rank pairs for molecular follow-up by adding distinct shared Entrez genes and "
        "psychiatric MeSH IDs reached through those genes. A larger total indicates "
        "more evidence overlap. The lead has 46 genes and 19 terms, 65 nodes [26].")
REPAIR = ("Source removal changed which pairs were eligible. Fixing the same 12 pairs "
          "across all screens isolated the change in the leader [26].")


def sample(close=CLOSE):
    blocks=course_blocks()+[["FIG","priority_ranks","Ranks [26]."],["FIG","priority_human","Human comparisons [27] [32] [33]."]]+[["P",v[3]+"."] for v in gate.ANCHORS.values()]+[["P",close]]
    blocks[-1:-1]=[["P",RULE],["P",REPAIR]]
    return json.dumps(dict(PLAN,sections=[dict(heading="Test",blocks=blocks)]))


def mock_provider(*answers):
    it=iter(answers)
    def invoke(folder,name,prompt):
        response(folder,prompt,next(it),folder.name)
    return Mock(side_effect=invoke)


def inspected(folder):
    digest=compose.sha(folder/"pending.docx")
    for name,item in [("pagination",dict(pages=[1])),("editorial-review",dict(release_blockers=[]))]:
        (folder/(name+".json")).write_text(json.dumps(dict(item,sha256=digest)))
    pipeline.publish(folder)


class CompleteRunTests(unittest.TestCase):
    def test_one_call_and_offline_replay(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            (job/"charts").mkdir()
            for key in ("priority_network","priority_ranks","priority_human"):
                (job/f"charts/{key}.png").write_bytes((compose.ROOT/f"experiment/figures/{key}.png").read_bytes())
            invoke=mock_provider(sample())
            flow.run_complete(job,"write",2,invoke=invoke,inspect_fn=inspected)
            self.assertTrue((job/"report.docx").exists())
            (job/"report.docx").rename(job/"previous.docx")
            flow.run_complete(job,"replay",2,invoke=invoke,inspect_fn=inspected)
            self.assertEqual(invoke.call_count,1)
            self.assertEqual(compose.sha(job/"previous.docx"),compose.sha(job/"report.docx"))

    def test_first_draft_preserved_through_repair(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            (job/"charts").mkdir()
            for key in ("priority_network","priority_ranks","priority_human"):
                (job/f"charts/{key}.png").write_bytes((compose.ROOT/f"experiment/figures/{key}.png").read_bytes())
            last=len(json.loads(sample())["sections"][0]["blocks"])-1
            invoke=mock_provider(sample("Invalid decision [23]."),json.dumps({"replace":{f"s0.b{last}":CLOSE}}))
            flow.run_complete(job,"write",8,invoke=invoke,inspect_fn=inspected)
            self.assertEqual(invoke.call_count,2)
            self.assertIn("Invalid decision"," ".join(p.text for p in Document(job/"review-only-1.docx").paragraphs))
            self.assertEqual(json.loads((job/"completion.json").read_text())["attempt"],2)

    def test_unresolved_draft_and_limit(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            (job/"charts").mkdir()
            for key in ("priority_network","priority_ranks","priority_human"):
                (job/f"charts/{key}.png").write_bytes((compose.ROOT/f"experiment/figures/{key}.png").read_bytes())
            invoke=mock_provider(sample("South India [16]."),sample("Wrong [99]."))
            with self.assertRaises(RuntimeError):
                flow.run_complete(job,"write",8,invoke=invoke)
            self.assertEqual(invoke.call_count,2)
            self.assertTrue((job/"review-only-1.docx").exists())
            self.assertFalse((job/"report.docx").exists())
            self.assertEqual(json.loads((job/"completion.json").read_text())["status"],"review_only")

    def test_word_failure_does_not_rewrite(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            (job/"charts").mkdir()
            for key in ("priority_network","priority_ranks","priority_human"):
                (job/f"charts/{key}.png").write_bytes((compose.ROOT/f"experiment/figures/{key}.png").read_bytes())
            invoke=mock_provider(sample())
            with self.assertRaises(RuntimeError):
                flow.run_complete(job,"write",2,invoke=invoke,inspect_fn=Mock(side_effect=RuntimeError("Word unavailable")))
            self.assertEqual(invoke.call_count,1)
            self.assertTrue((job/"review-only-1.docx").exists())
            self.assertFalse((job/"report.docx").exists())

    def test_invalid_json_does_not_become_a_draft(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            (job/"charts").mkdir()
            for key in ("priority_network","priority_ranks","priority_human"):
                (job/f"charts/{key}.png").write_bytes((compose.ROOT/f"experiment/figures/{key}.png").read_bytes())
            invoke=mock_provider("truncated",sample())
            flow.run_complete(job,"write",2,invoke=invoke,inspect_fn=inspected)
            self.assertFalse((job/"review-only-1.docx").exists())
            self.assertTrue((job/"report.docx").exists())

    def test_malformed_json_keeps_one_targeted_patch_for_valid_second_draft(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            (job/"charts").mkdir()
            for key in ("priority_network","priority_ranks","priority_human"):
                (job/f"charts/{key}.png").write_bytes(
                    (compose.ROOT/f"experiment/figures/{key}.png").read_bytes())
            last=len(json.loads(sample())["sections"][0]["blocks"])-1
            invoke=mock_provider(
                "{broken",
                sample("Invalid decision [23]."),
                json.dumps({"replace":{f"s0.b{last}":CLOSE}}),
            )
            flow.run_complete(job,"write",2,invoke=invoke,inspect_fn=inspected)
            self.assertEqual(invoke.call_count,3)
            self.assertFalse((job/"review-only-1.docx").exists())
            self.assertTrue((job/"review-only-2.docx").exists())
            self.assertTrue((job/"report.docx").exists())
            state=json.loads((job/"completion.json").read_text(encoding="utf8"))
            self.assertEqual((state["status"],state["attempt"]),("passed",3))
            self.assertEqual([p["stage"] for p in state["problems"]],["structure","evidence"])
            self.assertIsNotNone(flow.verified_audit(job/"complete-3"))
            self.assertEqual(flow.preview_events(job/"complete-3")[0],("TITLE",compose.REPORT_TITLE))
            recovered=recovery.recovered_blocks(job)
            self.assertEqual(recovered[0],["TITLE",compose.REPORT_TITLE])
            self.assertTrue(any(block==["P",CLOSE] for block in recovered))
            first_digest=compose.sha(job/"report.docx")
            (job/"report.docx").rename(job/"previous.docx")
            flow.run_complete(job,"replay",2,invoke=invoke,inspect_fn=inspected)
            self.assertEqual(invoke.call_count,3)
            self.assertEqual(first_digest,compose.sha(job/"report.docx"))

    def test_non_json_structure_error_does_not_expand_author_budget(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            (job/"charts").mkdir()
            for key in ("priority_network","priority_ranks","priority_human"):
                (job/f"charts/{key}.png").write_bytes(
                    (compose.ROOT/f"experiment/figures/{key}.png").read_bytes())
            incomplete=json.dumps(dict(title="Test report",short="Test",overview=["Overview."]))
            invoke=mock_provider(incomplete,sample("Invalid decision [23]."))
            with self.assertRaises(RuntimeError):
                flow.run_complete(job,"write",2,invoke=invoke,inspect_fn=inspected)
            self.assertEqual(invoke.call_count,2)
            state=json.loads((job/"completion.json").read_text(encoding="utf8"))
            self.assertEqual([p["stage"] for p in state["problems"]],["structure","evidence"])

    def test_title_is_fixed_without_rejecting_missing_model_title(self):
        original=json.loads(sample())
        original_short=original["short"]
        original.pop("title")
        plan,_=flow.decode(json.dumps(original))
        self.assertEqual(plan["title"],compose.REPORT_TITLE)
        self.assertEqual(plan["short"],original_short)
