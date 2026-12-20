import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class V3ScienceScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guidance = json.loads(
            (ROOT / "references" / "guidance.json").read_text(encoding="utf-8")
        )
        cls.contract = (
            ROOT / "references" / "science_contract.md"
        ).read_text(encoding="utf-8")
        cls.interaction = Path(__file__).with_name("interaction_rules.py").read_text(
            encoding="utf-8"
        )
        cls.gate = Path(__file__).with_name("evidence_gate.py").read_text(
            encoding="utf-8"
        )

    def test_wolansky_scope_excludes_prallethrin_pair_claim(self):
        text = self.guidance["citations"] + self.contract + self.interaction
        self.assertIn("11-pyrethroid", text)
        self.assertIn("includes permethrin", text)
        self.assertIn("does not include prallethrin", text)
        self.assertIn("not evidence for a permethrin + prallethrin pair", text)

    def test_identifier_and_display_denominators_are_explicit(self):
        db = self.guidance["visual_plan"]["db_questions"]["focus"]
        ranks = self.guidance["visual_plan"]["priority_ranks"]["focus"]
        self.assertIn("442 is the AOP identifier", db)
        self.assertIn("7 is the number of extracted event rows", db)
        self.assertIn("displays three selected pairs", ranks)
        self.assertIn("among 20 evaluable pairs", ranks)
        self.assertIn("among the fixed 12", ranks)

    def test_primary_pathway_status_is_not_q_selected(self):
        self.assertIn("defined a priori", self.guidance["pathways"])
        self.assertIn("not by the q outcome", self.guidance["pathways"])
        self.assertIn("do not select or rerank", self.guidance["pathways"])

    def test_bliss_gap_and_psychiatric_causation_are_separate(self):
        decision = self.guidance["decision"]
        self.assertIn("interaction type unassigned [44]", decision)
        self.assertIn("do not assess psychiatric causation [27] [32]", decision)
        self.assertIn("Psychiatric causation is not assessed", self.gate)

    def test_scope_review_does_not_turn_into_a_generation_rule(self):
        from editorial_audit import flags, scope_advice
        for claim in (
            "AOP-Wiki supplies 442 event records.",
            "Rat dose-additivity for permethrin plus prallethrin.",
            "20 evaluable pairs are shown alongside the fixed 12.",
            "The tests remain primary because their q values exceed 0.05.",
            "28 unevaluable pairs, including two measured zero overlaps.",
            "Psychiatric causation remains unresolved because we lack fractional responses.",
        ):
            self.assertEqual(len(scope_advice(claim)), 1)
            self.assertFalse(flags(claim))
        for claim in (
            "AOP-Wiki supplies 7 events for AOP 442.",
            "Three examples among 20 evaluable pairs are displayed here.",
            "The 20 evaluable pairs include two measured zeros.",
            "The prespecified primary tests had q values above 0.05.",
        ):
            self.assertFalse(scope_advice(claim))


if __name__ == "__main__":
    unittest.main()
