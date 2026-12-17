"""Regression tests for claim grounding and required human-evidence displays."""
import unittest

import evidence_gate


class ScienceReproductionTests(unittest.TestCase):
    def test_quantitative_claim_cannot_borrow_citation_from_next_sentence(self):
        text = (
            "The NHANES product term was 0.0273. "
            "The survey-weighted model used the recorded design variables [33]."
        )
        self.assertTrue(
            any("Use [33]" in issue for issue in evidence_gate.block_errors(text))
        )

    def test_assay_potency_requires_its_registered_source(self):
        self.assertTrue(evidence_gate.block_errors(
            "PBO had an active CYP3A4 potency of 501.2 nM."
        ))
        self.assertFalse(evidence_gate.block_errors(
            "PBO had an active CYP3A4 potency of 501.2 nM [28]."
        ))

    def test_ke1983_counts_require_the_aop_source(self):
        self.assertTrue(evidence_gate.block_errors(
            "The 17 neural readouts included 2 active for both chemicals, "
            "10 inactive for both, and 5 discordant."
        ))
        self.assertFalse(evidence_gate.block_errors(
            "The 17 neural readouts included 2 active for both chemicals, "
            "10 inactive for both, and 5 discordant [29]."
        ))

    def test_corrected_identifier_wording_is_not_blocked(self):
        self.assertFalse(evidence_gate.block_errors(
            "The EPA identifier is AEID 2131, not AID 2131 [28]."
        ))

    def test_priority_human_is_a_required_display(self):
        plan = {"overview": []}
        sections = [[
            ["FIG", "priority_ranks", "Source-removal ranking [26]."],
            ["FIG", "priority_network", "Recorded and inferred links [28] [29]."],
            ["TABLE", "db_questions", "Database questions [24]."],
            ["TABLE", "analysis_corrections", "Corrections [24]."],
        ]]
        missing = evidence_gate.missing_anchors(plan, sections)
        self.assertIn("priority_human", missing)

    def test_secondary_statistics_keep_their_analysis_sources(self):
        bad = [
            "The detected sensitivity model had a product coefficient of 0.0593.",
            "The strict-set KEGG sensitivity had BH q=0.00330.",
            "STRING mapped 44/46 human symbols.",
        ]
        for text in bad:
            with self.subTest(text=text):
                self.assertTrue(evidence_gate.block_errors(text))
        good = [
            "The detected sensitivity model had a product coefficient of 0.0593 [33].",
            "The strict-set KEGG sensitivity had BH q=0.00330 [31].",
            "STRING mapped 44/46 human symbols [30].",
        ]
        for text in good:
            with self.subTest(text=text):
                self.assertFalse(evidence_gate.block_errors(text))


if __name__ == "__main__":
    unittest.main()
