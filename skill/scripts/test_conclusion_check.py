"""Offline checks for the week 14 decision, not for a particular writing style."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import complete_run
import compose
import conclusion_check
import partial
import recovery
import release_review
from test_complete_run import sample


LEAD = "Piperonyl butoxide (PBO) plus prallethrin leads the full common-node screen [26]."
WATCH = "For symptom monitoring, we prioritize pyrethrins with PBO [23] [2]."
LIMIT = "The combined effect in people remains uncertain [44]."
CHANGE = "After removing EPA and PubChem together, permethrin + prallethrin leads the same 12 pairs [26]."
MECHANISM = "If CYP3A4 contributes to its clearance, PBO inhibition could alter prallethrin exposure [28]."


def closing(*claims):
    plan = {"sections": [{"heading":"Conclusion"}, {"heading":"Experimental Challenges and Improvements"}]}
    return plan, [[["P", c] for c in claims], [["P", " ".join((LEAD, WATCH, LIMIT, CHANGE))]]]


class ConclusionChecks(unittest.TestCase):
    def test_order_and_terminology_are_free(self):
        for lead in (LEAD, "Prallethrin and PBO warrant molecular follow-up.",
                     "PBO–prallethrin ranks first.", "We selected PBO + prallethrin for further testing."):
            self.assertFalse(release_review.decision_targets(*closing(WATCH, LIMIT, lead)))
        self.assertFalse(release_review.decision_targets(*closing(
            "PBO + prallethrin leads the molecular ranking, whereas PBO + pyrethrins warrants monitoring.",
            "Human joint effects require further study.")))
        self.assertFalse(release_review.decision_targets(*closing(
            "PBO + prallethrin is the molecular lead, not the surveillance priority.",
            WATCH, "The effects of the mixture in humans remain unknown.")))
        self.assertFalse(release_review.decision_targets(*closing(
            "PBO + prallethrin was selected for follow-up and PBO + pyrethrins for surveillance.", LIMIT)))

    def test_opening_and_scientific_conclusion_are_checked_separately(self):
        plan, sections = closing(LEAD, WATCH, LIMIT, CHANGE)
        plan["overview"] = ["PBO + prallethrin was selected for surveillance.", WATCH]
        plan["sections"].append({"heading":"Recommendations for documentation"})
        sections.append([["P","Maintain the record."]])
        result = conclusion_check.comparison(plan, sections)
        self.assertFalse(result["opening"]["molecular"])
        self.assertIn("opening.molecular", result["check_in_context"])
        self.assertTrue(result["closing"]["joint_exclusion"])
        self.assertFalse(release_review.decision_targets(plan, sections))

    def test_do_not_repair_an_unrelated_alternative(self):
        plan, sections = closing("PBO + prallethrin appears in the table.", CHANGE, WATCH, LIMIT)
        self.assertEqual(set(release_review.decision_targets(plan,sections)), {"s0.b0"})
        plan, sections = closing("PBO + prallethrin was selected for symptom monitoring.", WATCH, LIMIT)
        self.assertIn("s0.b0", release_review.decision_targets(plan, sections))

    def test_unrelated_words_cannot_substitute_for_the_decision(self):
        for bad in ("PBO is the molecular priority. Prallethrin was screened separately.",
                    "PBO plus prallethrin was not selected for molecular follow-up.",
                    "The molecular leader was permethrin + prallethrin."):
            self.assertTrue(release_review.decision_targets(*closing(bad, WATCH, LIMIT)))
        for bad in ("The colour scale remains untested.", "Psychiatric causation remains unresolved.",
                    "Human synergy is no longer unresolved.", "Human joint effects were discussed."):
            self.assertIn("s0.b2", release_review.decision_targets(*closing(LEAD, WATCH, bad)))

    def test_counterexample_has_a_condition_and_direction(self):
        for wrong in (
            "After removing EPA and PubChem together, PBO + prallethrin remains first in the fixed 12.",
            "Permethrin plus prallethrin leads the full common-node ranking.",
            "PBO + prallethrin is not only the full-screen leader with 52 shared nodes but also the molecular priority.",
        ):
            self.assertTrue(release_review.contradictions(wrong), wrong)
        for good in (CHANGE, "PBO + prallethrin remains first after removing EPA alone.",
                     "PBO + prallethrin led before removing EPA and PubChem together.",
                     "PBO + prallethrin leads with all sources but falls after excluding EPA and PubChem.",
                     "PBO + prallethrin does not remain first after removing EPA and PubChem.",
                     "Removing either EPA or PubChem alone leaves PBO + prallethrin first.",
                     "The full screen places permethrin plus prallethrin second.",
                     "The leader changed from PBO + prallethrin to permethrin + prallethrin after removing EPA and PubChem."):
            self.assertFalse(release_review.contradictions(good), good)

    def test_optional_evidence_does_not_block_or_trigger_generation(self):
        plan, sections = complete_run.decode(sample())
        plan["sections"][0]["heading"] = "Results"
        plan["sections"].append({"heading":"Conclusion"})
        sections.append(closing(LEAD, WATCH, LIMIT)[1][0])
        self.assertFalse(partial.targets(plan, sections))
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            complete_run.validate(folder, plan, sections)
            audit = json.loads((folder / "evidence-review.json").read_text(encoding="utf8"))
            self.assertEqual(audit["status"], "passed_rules")
            self.assertFalse(audit["conclusion_review"]["closing"]["joint_exclusion"])
            self.assertFalse(audit["corrections"])
        blocks = [["H","Conclusion"], *sections[-1]]
        rich = blocks + [["P",CHANGE],["P",MECHANISM]]
        self.assertGreater(recovery.recovery_score(rich),
                           recovery.recovery_score(blocks + [["P","Unrelated."]]*4))

    def test_the_final_instructions_reach_all_writing_routes(self):
        for mode in ("plan","complete","patch","section-1"):
            packet = compose.packet(mode, {"sections":[{"heading":"Conclusion"}]} if mode=="section-1" else None)
            self.assertIn("WEEK 14 DECISION", packet)
            self.assertIn("recheck_decision.csv",packet)
            self.assertIn("same 12",packet)
            self.assertIn("priority_bliss_screen.csv", packet)
        packet=compose.packet("complete").split("OUTPUT FORMAT")[-1]
        self.assertIn("joint exclusion",packet)
