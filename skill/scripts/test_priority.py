"""Focused non-writing checks for ranking, citation scope and exact input records."""
import unittest
import compose
import evidence_gate as gate

LEAD = "The full common-node screen prioritizes PBO + prallethrin for follow-up [26]."
WATCH = "PBO + pyrethrins remains the symptom surveillance priority [23] [2]."
LIMIT = "Human synergy remains unresolved."


class PriorityTests(unittest.TestCase):
    def test_close(self):
        gate.validate_decision([["P", LEAD],["P", WATCH+" "+LIMIT]])
        for wrong in [LEAD.replace("prallethrin","pyrethrins"),LEAD.replace("[26]","[2]"),
                      LEAD.replace("prioritizes","does not prioritize"),""]:
            with self.assertRaises(ValueError):
                gate.validate_decision([["P"," ".join([wrong,WATCH,LIMIT])]])

    def test_reject_transpositions(self):
        for bad in ["KE 1983 had 17 neural readouts in human cells [29].",
                    "STRING showed 120 physical edges [30].",
                    "PBO + prallethrin had 3/111 products with q=0.125 [23].",
                    "PBO + prallethrin occurred in 8/111 products [23].",
                    "PBO + pyrethrins led the full network with 65 nodes [26].",
                    "PBO + prallethrin had 7 shared genes [26].",
                    "The primary model included 1,448 adults [33].",
                    "AID 2283374 mapped to CYP3A4 [28].",
                    "The GEO comparison found NR4A2 and CD69 [31].",
                    "The full network ranked permethrin + prallethrin first [26].",
                    "PBO + prallethrin causes human synergy [26].",
                    "CYP3A4*22 reduced pesticide toxicity by 33% [42]."]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                gate.validate_texts([bad])

    def test_supported(self):
        gate.validate_texts([LEAD,WATCH,LIMIT,
            "PBO + prallethrin led the full network with 65 nodes [26].",
            "After excluding EPA and PubChem, permethrin + prallethrin led with 6 nodes [26].",
            "For KE 1983, 17 neural readouts in rat cells were retained [29].",
            "STRING reported 120 functional edges and 26 physical edges [30].",
            "The PBO + prallethrin inventory had 3/111 products with q=1.0 [23].",
            "PubChem AID 2283374 links both chemicals to SLC6A3 [28].",
            "CD69 and NR4A2 differed in the blood comparison [32].",
            "The PBO + prallethrin screen retained 45 nodes in the strict assay analysis [28].",
            "Tacrolimus requirements differed by CYP3A4*22 genotype [42]."])

    def test_string_endpoints(self):
        records = compose.records('experiment/tables/priority_string_mapping.csv')
        self.assertEqual(len(records),46)
        self.assertEqual({r['symbol']:r['returned_name'] for r in records if r['status']!='exact'},
                         {'VDR':'CYP27B1','XRCC6P1':''})
        self.assertIn('priority_string.csv',compose.source_registry()[30]['label'])
        self.assertIn('120',compose.packet("complete"))

    def test_event_scope(self):
        events = compose.records("experiment/tables/priority_event_audit.csv")
        self.assertEqual(len({r['aid'] for r in events}),19)
        self.assertEqual({r['species'] for r in events},{'Rattus norvegicus'})
        self.assertEqual({r['direction'] for r in events},{'unavailable'})
        self.assertEqual(sum(bool(r['excluded']) for r in events),2)
        self.assertIn('priority_event_audit.csv',compose.source_registry()[29]['label'])

    def test_inputs(self):
        packet = compose.packet("complete")
        for item in ("priority_network","priority_ranks","priority_human","rs35599367","45/46","48 AIDs","0.0636","1/9"):
            self.assertIn(item,packet)
        self.assertNotIn("Do not nominate another pair",packet)
        self.assertNotIn("shared genes alone favor permethrin",packet)
