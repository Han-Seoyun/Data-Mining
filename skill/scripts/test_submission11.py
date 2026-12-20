"""End-to-end prompt, table and correction regressions. No paid calls."""
import unittest
import complete_run
from test_complete_run import sample
import json
import compose
import partial
import evidence_gate as gate
import grounding
from test_evidence_gate import CLOSE, PLAN


class SubmissionChecks(unittest.TestCase):
    def test_terminal_json_delimiter_never_changes_prose(self):
        source = json.loads(sample())
        source.pop('references',None)
        source['sections'][0]['blocks'][0] = ["P", 'Text with ] and } and an escaped "quote".']
        source['references'] = 'References'
        text = json.dumps(source, separators=(',',':'))
        suffix = ']}],"references":"References"}'
        self.assertTrue(text.endswith(suffix))
        for variant in (']]', ']}]]', ']}}]', ']}'):
            damaged = text[:-len(suffix)] + variant + ',"references":"References"}'
            with self.assertRaises(json.JSONDecodeError):
                complete_run.decode(damaged)
            self.assertEqual(complete_run.decode(damaged,recover=True), complete_run.decode(text))
        for damaged in (text[:-4], text.replace('Text with','Text "with'), text.replace(']}],"references"',']]],"references"')):
            with self.assertRaises(ValueError):
                complete_run.decode(damaged,recover=True)

    def test_topic_labels_and_ctd_boundary(self):
        self.assertFalse(gate.block_errors("STRING channels and pathway sensitivity"))
        self.assertTrue(gate.block_errors("STRING channels contained 115 non-text edges."))
        self.assertTrue(gate.block_errors("The primary q was 0.0636."))
        self.assertFalse(gate.block_errors("The primary q was 0.0636 [31]."))

    def test_recomputed_boundaries(self):
        evidence = grounding.unit_checks()
        self.assertEqual(evidence["J04 [24]"]["matched_unique_entrez"], 400)
        self.assertEqual(evidence["J04 [24]"]["joined_rows"], 7880)
        self.assertEqual(evidence["ties [26]"], [1, 1, 1, 8])
        self.assertEqual(evidence["BH families [32]"], {"GSE53987": 20848, "GSE251778": 16333})
        self.assertEqual(evidence["direct assay [28]"]["activity_id"], "17706609")

    def test_real_packets(self):
        for mode in ("complete", "patch"):
            text = compose.packet(mode)
            for item in ("matched_unique_entrez", "17706609", "assay_comparison", "clinical_context",
                         "detected versus undetected", "single protein format", "sole first",
                         "one synthesis", "joint effects", "join_audit.csv"):
                self.assertIn(item, text)
            self.assertNotIn("10_2026-", text)
            self.assertNotIn("유기합성학", text)

    def test_registered_tables(self):
        data = compose.tables()
        self.assertLessEqual(len(data["db_questions"]), 9)
        self.assertEqual(data["assay_comparison"][1][1:], ["57", "48", "31", "14", "45", "1/9"])
        self.assertEqual(data["assay_comparison"][2][1:], ["34", "29", "21", "8", "29", "2/9"])
        self.assertIn("2.42", str(data["clinical_context"]))
        self.assertIn("1.50", str(data["clinical_context"]))
        for key in ("clinical_context","assay_comparison"):
            self.assertTrue(any(r["key"] == key for r in compose.records("experiment/display_sources.csv")))
        self.assertTrue(partial.display_errors([[["FIG", "priority_assays", "Retained nodes [28] [29]."]]]))
        self.assertTrue(partial.display_errors([[["FIG", "priority_human", "ClinPGx drug effects [27] [32] [33] [34]."]]]))

    def test_equivalent_uncertainty_in_whole_section(self):
        for reason in ("Human joint effects require further study.", "Human joint effects and psychiatric causation remain open research questions.",
                       "The combined effect in humans remains uncertain [33].",
                       "Human synergy has yet to be established [32]."):
            gate.validate_decision([["P", CLOSE.split("Human synergy")[0]], ["P", reason]])
        for bad in ("Human synergy is no longer unresolved.", "Human joint effects were confirmed.",
                    "Psychiatric causation remains unresolved.", "Human synergy remains unresolved. Human joint effects are established."):
            with self.assertRaises(ValueError):
                gate.validate_decision([["P", CLOSE.split("Human synergy")[0]], ["P", bad]])

    def test_minimal_patch(self):
        texts = [["P", CLOSE.split("Human synergy")[0]], ["P", "Human joint effects were discussed."]]
        spec = partial.targets(PLAN, [texts])
        self.assertNotIn("s0.b0", spec)
        self.assertIn("s0.b1", spec)
        self.assertIn("Do not restate", partial.prompt(PLAN, [texts], spec))

    def test_caption_sources(self):
        self.assertTrue(partial.display_errors([[["TABLE","clinical_context","Clinical outcomes [2]."]]]))
        self.assertFalse(partial.display_errors([[["TABLE","clinical_context","Study contrasts [2] [11] [16] [17] [20] [34]."]]]))
