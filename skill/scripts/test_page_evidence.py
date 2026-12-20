"""Rendering contracts and source-specific regressions for the 11th report audit."""
import unittest

import claim_checks
import compose
import partial
import week14_tables
import editorial_audit


class PageEvidence(unittest.TestCase):
    def test_study_and_inventory_have_separate_denominators(self):
        error = claim_checks.errors("There were 8 of 111 product co-listings, BH q=0.125 across 630 pairs [23] [2].")
        self.assertTrue(error)
        self.assertLessEqual(set(error),claim_checks.MESSAGES)
        for valid in ("PBO + pyrethrins had 8/111 co-listings [23].",
                      "The 8/111 product count and 34/94 reported illnesses have different denominators [23] [2].",
                      "Symptom surveillance uses the product inventory and the CDC reports [23] [2]."):
            self.assertEqual(claim_checks.errors(valid),[])
        self.assertTrue(claim_checks.errors("A diagnosis OR of 2.42 was observed in the adult PHQ-9 sample [11]."))
        self.assertFalse(claim_checks.errors("The diagnosis OR was 2.42 in children [11]."))

    def test_full_assay_cohort_and_study_populations(self):
        tables=week14_tables.report_tables()
        rows=tables["assay_comparison"][1:]
        self.assertEqual([v[-1] for v in rows],[f"{k}/9" for k in range(1,10)])
        for pair, matched, kept, genes, terms, nodes, _ in rows:
            self.assertEqual(int(genes)+int(terms),int(nodes))
            self.assertLessEqual(int(kept),int(matched))
        self.assertEqual(len(week14_tables.tables()["analysis_corrections"]),9)
        self.assertEqual([r[-1] for r in tables["analysis_corrections"][1:]],["E10","E11","E14","E7"])
        clinical=str(tables["clinical_context"])
        self.assertIn("8–15",clinical)
        self.assertIn("signs or symptoms",clinical)
        self.assertIn("unverified",clinical)

    def test_assay_display_scope(self):
        def findings(caption):
            return partial.display_errors([[["TABLE","assay_comparison",caption]]])
        self.assertTrue(findings("The two evaluable pairs [28]."))
        self.assertFalse(findings("All nine eligible pairs including the top two [28]."))

    def test_writing_advice(self):
        self.assertTrue(editorial_audit.review_text("A dopamine-transporter transporter assay.")["duplicate_words"])
        self.assertFalse(editorial_audit.review_text("A dopamine transporter assay.")["duplicate_words"])

    def test_both_model_inputs(self):
        for mode in ('complete','patch'):
            packet=compose.packet(mode)
            for term in ('All nine evaluable pairs','Source [2] covers reported illnesses',
                         'observed contrast','Separate the molecular judgment, the counterexample and the surveillance rationale','standalone CTD'):
                self.assertTrue(term in packet,term)
