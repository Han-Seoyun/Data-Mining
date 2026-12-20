"""Offline structure, prompt and advisory checks. No report or provider required."""
from io import BytesIO
import json
import unittest

from docx import Document

import article_structure
import closing_sections
import complete_run
import compose
import editorial_audit
import evidence_gate
import manuscript
import recovery


class VisualArgumentTests(unittest.TestCase):
    def test_display_can_supply_an_estimate_but_never_a_missing_decision(self):
        plan={"overview":[], "sections":[{"heading":"Conclusion"}]}
        blocks=[["FIG",key,"Fixture."] for key in
                ("priority_geo","priority_survey","priority_ranks","audit5_comparison")]
        missing=evidence_gate.missing_anchors(plan,[blocks])
        self.assertFalse(set(missing) & {"survey","tissue","shared genes"})
        self.assertTrue({"reduced leader","node rule"} <= set(missing))
        self.assertTrue({"survey","tissue","shared genes"} <=
                        set(evidence_gate.missing_anchors(plan,[[]])))

    def test_display_readability_and_closing_wrap_never_truncate_text(self):
        import display_layout
        self.assertTrue(display_layout.compact_decision([("P","Short.")]*4))
        self.assertFalse(display_layout.compact_decision([("P","Full paragraph. "*300)]))
        self.assertFalse(display_layout.compact_decision([("FIG","key","Caption")]))
        self.assertFalse(display_layout.compact_decision([]))

    def test_summary_is_a_template_heading_and_keeps_all_overview_paragraphs(self):
        first = ["Alpha [23].", "Beta [26]."]
        plan = {"overview": first, "short": "Fixture", "sections":[{"heading":"Evidence"}]}
        sections = [[["P","Observation [26]."]]]
        events = manuscript.blocks(plan, sections, preview=True)
        self.assertEqual(events[2:6], [("H","Summary"),("P",first[0]),("P",first[1]),("H","Evidence")])
        self.assertEqual(plan["overview"], first)
        self.assertIsNone(closing_sections.decision_index(["Summary","References"]))
        incomplete = list(recovery.read_blocks({"overview":first}))
        self.assertEqual(incomplete[1:], [["H","Summary"],["P",first[0]],["P",first[1]]])
        self.assertNotIn(["H","Summary"],list(recovery.read_blocks({"overview":[""]})))
        doc = Document(BytesIO(recovery.render_recovery(None,incomplete,"Fixture")))
        heading, = [p for p in doc.paragraphs if p.text=="Summary"]
        self.assertEqual(heading.style.name,"Heading 1")
        self.assertEqual(heading.runs[0].font.size.pt,16)
        self.assertTrue(heading.paragraph_format.keep_with_next)

    def test_extra_summary_label_in_json_lines_does_not_break_the_manuscript(self):
        for kind in ("OVERVIEW","P"):
            rows = [["SHORT","Fixture"],["H","Summary"],[kind,"Alpha."],[kind,"Beta."],
                    ["H","Results"],["P","Result [23]."]]
            text="\n".join(map(json.dumps,rows))
            plan, sections = complete_run.decode(text)
            self.assertEqual(plan["overview"],["Alpha.","Beta."])
            events = manuscript.blocks(plan,sections,preview=True)
            self.assertEqual(events.count(("H","Summary")),1)
            self.assertEqual([s["heading"] for s in plan["sections"]],["Results"])

    def test_visual_prompts_assign_distinct_tasks_without_adding_format_fields(self):
        for mode in ("complete","plan","patch","section-1"):
            packet=compose.packet(mode, {"sections":[{"heading":"Conclusion"}]} if mode=="section-1" else None)
            for phrase in ("visual → key finding → interpretation → impact on candidate selection",
                           "The renderer adds the Summary heading","WEEK 14 DECISION"):
                self.assertTrue(phrase in packet, (mode,phrase))
            self.assertFalse("the top two totals are" in packet)
        lines=compose.packet("complete").split("OUTPUT FORMAT")[-1].splitlines()
        rows=[json.loads(row) for row in lines if row.startswith('["')]
        self.assertNotIn(["H","Summary"], rows)
        self.assertEqual(rows[2][0],"OVERVIEW")
        jobs={r[1]:rows[i+1][1] for i,r in enumerate(rows) if r[0] in ("FIG","TABLE")}
        self.assertEqual(set(jobs),set(article_structure.SECTION_BY_DISPLAY))
        self.assertEqual(len(set(jobs.values())),len(jobs))
        self.assertIn("denominator",jobs["clinical_context"])
        self.assertIn("GEO",jobs["priority_human"])
        self.assertIn("joint exclusion",jobs["priority_ranks"])

    def test_local_advice_ignores_citations_accessions_and_repeated_decisions(self):
        paragraphs=[(2,"1","The candidate leads [26]."),
                    (5,"3","Ranked first with 65, 50, 65 and 0 nodes [26]."),
                    (8,"3","The sensitivity series was 65, 50 and 0 [26]."),
                    (10,"9","The candidate leads [26]."),
                    (12,"11","CYP3A4, rs35599367, GSE53987 and CD69 [1] [2] [3] [4]."),
                    (13,"11","CID 5794, CID 9839306, AID 2283374 and Entrez 6531 [26].")]
        review=editorial_audit.visual_advice(paragraphs,{"1":"Summary","3":"Results","9":"Conclusion","11":"Context"},
                                           {"priority_ranks":4,"candidate_decisions":7,"priority_geo":11})
        self.assertEqual(review["numeric_lists"],{"priority_ranks":[5]})
        self.assertIn([5,8],review["repeated_result_locations"])
        self.assertNotIn([2,10],review["repeated_result_locations"])
        self.assertTrue(review["summary_heading"])
