"""No provider, external DB, or report needed."""
from decimal import Decimal
import unittest

from analysis import bliss_screen as screen
import claim_checks
import compose
import interaction_rules
import partial
import release_review


class IndependentAction(unittest.TestCase):
    def test_teaching_rows_and_units(self):
        examples=screen.rows(screen.TABLES/"priority_bliss_example.csv")
        self.assertEqual(len(examples),3)
        for r, sign, label in zip(examples,["-0.18","0","+0.17"],["antagonism","additivity","synergy"]):
            ans=screen.contrast(r["effect_a"],r["effect_b"],r["joint_effect"])
            self.assertEqual(ans["expected"],Decimal("0.58"))
            self.assertEqual(ans["delta"],Decimal(sign))
            self.assertEqual(r["illustrative_type"],label)
            self.assertEqual(r["scope"],"teaching example only")

    def test_missing_is_distinct_from_zero(self):
        self.assertIsNone(screen.contrast(None,0,0)["expected"])
        self.assertIsNone(screen.contrast(0,0,None)["delta"])
        self.assertEqual(screen.contrast(0,0,0)["direction"],"at expectation")
        for value in (-0.1,1.01,True,"NaN"):
            with self.assertRaises(ValueError):
                screen.contrast(value,0,0)

    def test_exclude_mismatched_endpoints_and_categorical_calls(self):
        spec=dict(scale="increasing_fraction",study="demo",endpoint="example",time="same",
                  system="same",species="same",baseline="same",exposure_match="same")
        a,b,both=[dict(spec,arm=arm,fraction=value) for arm,value in zip(("A","B","AB"),(.3,.4,.58))]
        self.assertEqual(screen.comparable_response([a,b,both])[0]["delta"],0)
        self.assertEqual(screen.comparable_response([a,b]),[])
        for key in spec:
            self.assertEqual(screen.comparable_response([a,b,dict(both,**{key:"other"})]),[])
        with self.assertRaises(ValueError):
            screen.comparable_response([a,b,both,both])

    def test_48_distinct_pairs_and_two_capped_searches(self):
        rows=screen.screen()
        self.assertEqual(len(rows),48)
        self.assertTrue(all(r["eligible_triplets"]==0 and r["expected"] is None and r["delta"] is None for r in rows))
        self.assertTrue(all(r["archive_retrieved_after_pagination"]==int(r["archive_hits"]) for r in rows))
        self.assertEqual(sum(r["extra_records_assessed"] for r in rows),37)
        self.assertEqual(sum(bool(row["matched_neural_aids"]) for row in rows),4)
        self.assertEqual({r["targeted_query"]:r["matched_neural_aids"] for r in rows if r["targeted_query"]},
                         dict(lead=17,alternative=32,surveillance=0))
        self.assertEqual({r["pair_index"] for r in rows if int(r["archive_hits"]) > int(r["archive_screened"])},{"4","8"})

    def test_no_false_candidate_assignment(self):
        for bad in ["PBO plus prallethrin was synergistic [44].", "The lead pair was classified as additive.",
                    "The selected pair showed antagonism.", "The lead pair had a measured Bliss effect of 58%."]:
            self.assertTrue(release_review.contradictions(bad),bad)
        for good in ["The study pair has no matched outcome [44].","The lead pair was not classified as additive.",
                     "The teaching example illustrates Bliss additivity at 58% [43].",
                     "PBO plus prallethrin is a molecular candidate. Human synergy is unresolved."]:
            self.assertFalse(release_review.contradictions(good),good)

    def test_both_packets_and_caption_sources(self):
        for mode in ("complete","patch"):
            msg=compose.packet(mode)
            for term in ("INTERACTION AND SOURCE CHECK","priority_bliss_screen.csv",
                         "TABLE db_questions [24] [28] [29]", "TABLE analysis_corrections [24] [26] [27] [28] [30]",
                         "FIG priority_assays [28] [29] [43] [44]", "E10 depends on CYP3A4"):
                self.assertIn(term,msg)
        caption="57 matching PBO and prallethrin PubChem AIDs before filters and 48 after filters, and 7 events in AOP 442 [24]."
        hints=claim_checks.citation_context_advice(caption)
        self.assertTrue(all(any(source in hint for hint in hints) for source in ("[28]","[29]")))
        self.assertFalse(claim_checks.citation_context_advice(caption[:-1]+" [28] [29]."))
        self.assertFalse(release_review.contradictions(caption))
        self.assertFalse(partial.display_errors([[["FIG","priority_assays","Separate assays [28] [29]. Bliss illustration [43] and eligibility [44]."]]]))

    def test_resolution_and_scope_are_editorial_not_a_second_gate(self):
        plan={"sections":[{"heading":"Conclusion"},{"heading":"Experimental Challenges and Improvements"}]}
        parts=[[["FIG","priority_assays","Assays [28] [29]."],["P","The lead is PBO plus prallethrin [26]."]],
               [["P","The corrected selection was stable [26]."]]]
        self.assertEqual(set(dict(interaction_rules.editorial_notes(plan,parts))),{"s0.b0","s0.b1"})
        parts[0][0][-1]="Assays [28] [29]. Bliss example [43] and screen [44]."
        parts[0][1][-1]="CYP3A4 and prallethrin clearance are a hypothesis [28]. The neural link is inferred [29]."
        self.assertEqual(list(interaction_rules.editorial_notes(plan,parts)),[])
