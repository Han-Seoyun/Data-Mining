"""Offline checks for report structure, evidence scope and print citation order."""
import json
import unittest

import article_structure
import compose
import manuscript
import partial
from reference_numbering import renumber_events


class ReportStructure(unittest.TestCase):
    def setUp(self):
        self.route = json.loads(compose.read(compose.here.parent / "references/guidance.json"))["visual_plan"]

    def test_each_display_has_one_topic_and_one_prompt_example(self):
        keys = [key for _, group in article_structure.GROUPS for key in group]
        self.assertEqual(keys, list(self.route))
        for mode in ("complete", "plan", "patch"):
            packet = compose.packet(mode)
            self.assertIn(article_structure.author_map(), packet)
            self.assertIn("experiment/tables/priority_pgx_edges.csv", packet)
            self.assertIn("experiment/tables/candidate_decisions.csv", packet)
            self.assertNotIn("No variant or drug estimates are drawn here", packet)
            self.assertNotIn("seven genes, original four candidates", packet)
            if mode == "complete":
                example = packet.rsplit("OUTPUT FORMAT — JSON Lines.",1)[1]
                lines = [json.loads(line) for line in example.splitlines() if line.startswith("[")]
                self.assertEqual([b[1] for b in lines if b[0] == "H"],
                                 [g for g,_ in article_structure.GROUPS] +
                                 ["Conclusion", "Experimental Challenges and Improvements"])
                self.assertEqual([b[1] for b in lines if b[0] in ("FIG","TABLE")], keys)

    def test_one_collapsed_section_restores_boundaries_without_writing_prose(self):
        plan = dict(short="Test", overview=[], sections=[{"heading":"Opening group"}])
        items = []
        for key, rule in self.route.items():
            refs = " ".join(f"[{n}]" for n in rule["cite"])
            items.extend([[rule["kind"],key,"Caption "+refs+"."],["P",f"Interpretation of {key}."]])
        events = manuscript.blocks(plan, [items], preview=True)
        self.assertEqual([b[1] for b in events if b[0]=="H"],
                         ["Opening group"]+[h for h,_ in article_structure.GROUPS[1:]]+["References"])
        self.assertEqual([b[1] for b in events if b[0]=="P"],
                         [b[1] for b in items if b[0]=="P"])
        self.assertEqual(len([b for b in events if b[0]=="FIG"]),13)
        self.assertEqual(len([b for b in events if b[0]=="TABLE"]),5)

    def test_split_on_topic_change_preserves_every_word_and_reflection(self):
        lead = "The molecular ranking used the same twelve evaluable pairs and assessed each source exclusion against the corresponding full-source estimate [26]."
        alternative = "Permethrin + prallethrin leads the reduced screen only when both major sources are removed [26]."
        original = lead + " " + alternative
        sections = [("H","Conclusion"),("P",original),
                    ("H","Experimental Challenges and Improvements"),("P",original)]
        self.assertEqual(manuscript.topic_paragraphs(sections),
                         [sections[0],("P",lead),("P",alternative),*sections[2:]])

    def test_cell_reference_precedes_supplementary_bottom_caption(self):
        events = [("TABLE","Caption [50]."),("ROW","Evidence [55]","Other [16]"),
                  ("P","Consequence [26]."),("REF","[16] Net"),("REF","[26] Screen"),
                  ("REF","[50] Comparison"),("REF","[55] Review")]
        out, mapping = renumber_events(events,strict=True)
        self.assertEqual(mapping,{55:1,16:2,50:3,26:4})
        self.assertEqual(out[:2],[("TABLE","Caption [3]."),("ROW","Evidence [1]","Other [2]")])

    def test_pgx_is_connected_through_enzyme_without_a_measured_pesticide_genotype_effect(self):
        rows = {r["edge_id"]:r for r in compose.records("experiment/tables/priority_pgx_edges.csv")}
        self.assertEqual(set(rows),{"PGX01","PGX02","PGX03","PGX04"})
        self.assertEqual(rows["PGX01"]["target"], rows["PGX03"]["source"])
        self.assertEqual(rows["PGX04"]["target"], rows["PGX01"]["target"])
        self.assertEqual(rows["PGX04"]["source"], rows["PGX02"]["source"])
        self.assertEqual([k for k,r in rows.items() if r["line_style"]=="dashed"],["PGX03"])
        self.assertIn("prallethrin",rows["PGX03"]["target"])
        self.assertIn("Tacrolimus",rows["PGX02"]["target"])
        for edge in rows.values():
            self.assertTrue(edge["species"] and edge["condition"])
            for path in edge["source_file"].split("|"):
                self.assertTrue((compose.ROOT/path).is_file())
        caption = "Clinical records, surveys and the ClinPGx network [27] [28] [32] [33] [34] [42]."
        self.assertEqual(partial.display_errors([[["FIG","priority_human",caption]]]),{})

    def test_one_sided_rat_caption_advice_stays_out_of_the_release_gate(self):
        block = ["FIG","audit5_bridge","Rat-system event records for the two ingredients [29]."]
        self.assertIn("s0.b0",partial.display_errors([[block]]))
        block[-1] = "Only PBO has rat records. Pyrethrins coverage is missing [29]."
        self.assertFalse(partial.display_errors([[block]]))
        self.assertNotIn("audit5_bridge",partial.REQUIRED)

    def test_comparison_samples_remain_distinct(self):
        tables = compose.tables()
        cohort = tables["candidate_decisions"][1:]
        self.assertEqual([r[2] for r in cohort],["1/20","2/20","4/20","9/20","11/20"])
        self.assertEqual([r[1] for r in cohort],["65","52","36","21","16"])
        self.assertEqual(sum(r[3]=="Separate studies" for r in cohort),2)
        self.assertIn("[55]",cohort[0][-1])
        self.assertIn("1/12",cohort[1][-1])
        self.assertIn("No exact match",str(tables["clinical_context"]))
        self.assertIn("PA164743137",str(tables["clinical_context"]))
        self.assertEqual(len(partial.REQUIRED),5)
