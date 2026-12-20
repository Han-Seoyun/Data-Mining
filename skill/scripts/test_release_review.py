"""Production decisions use the same narrow tests before and after a partial repair."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import complete_run
import compose
import partial
import release_review
from test_complete_run import sample, mock_provider, inspected


class ReleaseReviewTests(unittest.TestCase):
    def test_equivalent_decision_without_sentence_by_sentence_sources(self):
        plan,sections=complete_run.decode(sample())
        sections[-1][-1:]=[
            ["P","We selected piperonyl butoxide and prallethrin for molecular follow-up."],
            ["P","Our surveillance work should track PBO with pyrethrins. "
                 "Combined effects in people remain an open question."]]
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            self.assertFalse(partial.targets(plan,sections))
            complete_run.validate(folder,plan,sections)
            log=json.loads(compose.read(folder/"evidence-review.json"))
            self.assertEqual(log["status"],"passed_rules")
            self.assertTrue(log["advice"])
            self.assertFalse(log["corrections"])

    def test_advice_does_not_prompt_or_reopen_review_after_layout(self):
        raw=json.loads(sample())
        blocks=raw["sections"][0]["blocks"]
        blocks.insert(0,["P","AOP 442 is a separate analysis."])
        blocks.append(["TABLE","db_questions","Repeated source [24]."])
        provider=mock_provider(json.dumps(raw))
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/"charts").mkdir()
            for key in ("priority_network","priority_ranks","priority_human"):
                (folder/f"charts/{key}.png").write_bytes((compose.ROOT/f"experiment/figures/{key}.png").read_bytes())
            complete_run.run_complete(folder,"write",2,invoke=provider,inspect_fn=inspected)
            self.assertEqual(provider.call_count,1)
            from editorial_audit import audit
            editorial=audit(folder/"report.docx")
            self.assertEqual(editorial["release_blockers"],[])
            self.assertTrue(editorial["advisory_findings"])
            self.assertTrue(json.loads(compose.read(folder/"complete-1/evidence-review.json"))["advice"])

    def test_critical_mistakes_still_trigger_local_repair(self):
        for wrong in (
            "PBO + prallethrin had 52 nodes in the full screen [26].",
            "The NHANES Product model used 1,448 participants [33].",
            "The 3-PBA interaction estimate was -0.0273 [33].",
            "The disease–gene side contained 400 IDs [24].",
            "All 28 pairs lacked mappings on both sides [26].",
            "PBO + pyrethrins led the full network [26].",
            "Human synergy is established.",
            "Solid lines denote inferred events [26].",
        ):
            with self.subTest(wrong=wrong):
                plan,sections=complete_run.decode(sample())
                sections[0].insert(0,["P",wrong])
                sections[0].insert(1,["P","AOP 442 has an explanatory caption."])
                self.assertEqual(set(partial.targets(plan,sections)),{"s0.b0"})
                with self.assertRaisesRegex(ValueError,"Core review"):
                    complete_run.validate(None,plan,sections)

    def test_normal_comparisons_and_rounding(self):
        for good in (
            "PBO + prallethrin scored 65 nodes and PBO + pyrethrins had 8/111 products [23] [26].",
            "PBO + pyrethrins had 16 nodes, whereas PBO + prallethrin had 65 nodes [26].",
            "PBO + prallethrin led the full screen with 65 nodes and retained 50 nodes without PubChem [26].",
            "The NHANES interaction estimate was 0.03 [33].",
            "The NHANES detected model interaction estimate was 0.059 [33].",
            "The data do not demonstrate human synergy.",
            "Candidate coverage is not the BH family for GSE53987 [32].",
        ):
            self.assertFalse(release_review.contradictions(good),good)

    def test_missing_display_requests_only_that_display(self):
        for key in partial.REQUIRED:
            plan,sections=complete_run.decode(sample())
            sections[0]=[b for b in sections[0] if b[1]!=key]
            sections[0].insert(0,["P","The chart is described separately."])
            self.assertEqual(set(partial.targets(plan,sections)),{"add."+key})

    def test_advisory_failure_is_not_a_generation_failure(self):
        plan,sections=complete_run.decode(sample())
        with TemporaryDirectory() as tmp,patch.object(partial,"diagnostics",side_effect=ValueError("optional")):
            complete_run.validate(Path(tmp),plan,sections)
            review=json.loads(compose.read(Path(tmp)/"evidence-review.json"))
            self.assertEqual(review["status"],"passed_rules")
            self.assertIn("diagnostics",review["advice"])
