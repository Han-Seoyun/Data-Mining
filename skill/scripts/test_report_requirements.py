"""Offline rubric fixtures. No report, previous model output or provider access."""
import unittest
import compose
import complete_run
import evidence_gate as gate
import partial
from test_complete_run import sample, RULE, REPAIR
from test_evidence_gate import CLOSE, PLAN

REVERSAL = "Permethrin + prallethrin leads only after both EPA and PubChem are removed [26]."


class RequiredMeaning(unittest.TestCase):
    def items(self, correction=REPAIR, rule=RULE):
        return [[["FIG","priority_ranks","Ranks [26]."],["P",rule],
                 ["TABLE","analysis_corrections","Trial and correction [24] [28]."],["P",REPAIR]],
                [["P",correction],["P",REVERSAL],["P",CLOSE]]]

    def test_closing_reflection_is_one_supported_paragraph(self):
        for incorrect in ("", "The analysis was corrected [24].", REVERSAL,
                          "The same 12 pairs were compared [26].",
                          "For the same 12 pairs the leader changed [26].",REPAIR.replace("[26]", "[23]")):
            with self.subTest(incorrect=incorrect):
                self.assertIn("closing correction",gate.missing_anchors(PLAN,self.items(incorrect)))
        for correct in (REPAIR, "The ambiguous target matches inflated assay overlap. Restricting "
                        "the 57 AIDs to human single targets retained 48 and kept the lead first [28].",
                        "STRING mapped VDR to CYP27B1. Exact identifier matching recovered 44 human proteins [30]."):
            self.assertNotIn("closing correction",gate.missing_anchors(PLAN,self.items(correct)))

    def test_ranks_alone_do_not_explain_interaction_criterion(self):
        self.assertIn("node rule",gate.missing_anchors(PLAN,self.items(rule="The top pair scored 65 nodes [26].")))
        self.assertNotIn("node rule",gate.missing_anchors(PLAN,self.items()))
        self.assertIn("node rule",gate.missing_anchors(PLAN,self.items(rule=RULE.replace("through those genes","independently"))))

    def test_single_source_cannot_trigger_reversal(self):
        items=self.items()
        items[-1][1][-1]=REVERSAL.replace("both EPA and PubChem are","EPA alone is")
        self.assertIn("reduced leader",gate.missing_anchors(PLAN,items))
        self.assertTrue(gate.block_errors(items[-1][1][-1]))

    def test_wrong_line_code_and_overinterpretation(self):
        for bad in ("Solid lines represent inferred links [29].",
                    "Dashed orange lines mark observed assay records [28].",
                    "More shared nodes prove synergy [26].",
                    "The common-node score measures human toxicity [26]."):
            with self.subTest(bad=bad): self.assertTrue(gate.block_errors(bad))
        for good in ("The node count does not measure human toxicity [26].",
                     "Solid navy lines show records and dashed orange lines indicate inferred links [29].",
                     "Solid lines connect curated AOP events [29]."):
            with self.subTest(good=good): self.assertFalse(gate.block_errors(good))

    def test_initial_and_patch_packets_deliver_rubric(self):
        for mode in ("complete","patch"):
            text=compose.packet(mode)
            for part in ("one compact paragraph in the closing section","edge_id","source_identifier",
                         "target_identifier","species","condition","line_style","observed","deduplicate",
                         "experiment/tables/priority_network_edges.csv"):
                self.assertIn(part,text)

    def test_only_missing_closing_paragraph_is_inserted(self):
        plan,items=complete_run.decode(sample())
        items[0]=[b for b in items[0] if b[-1]!=REPAIR]
        self.assertFalse(partial.targets(plan,items))
        spec=partial.diagnostics(plan,items)
        self.assertEqual(set(spec),{"fact.closing correction"})
        before=f"s0.b{len(items[0])-1}"
        patch={"insert":{"fact.closing correction":{"before":before,"text":REPAIR}}}
        new_plan,new_items=partial.merge(plan,items,spec,patch)
        self.assertEqual(new_items[0][-1],items[0][-1])
        self.assertFalse(partial.diagnostics(new_plan,new_items))
        self.assertFalse(partial.targets(new_plan,new_items))
        complete_run.validate(None,new_plan,new_items)
