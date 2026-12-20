"""Offline regression tests for the brief display prompts and local Word layout."""
import json
import unittest
from pathlib import Path

import compose
import layout_choice


class FlowTests(unittest.TestCase):
    def test_example_supplies_all_source_ids_without_panel_prose(self):
        plan=json.loads((Path(__file__).parents[1]/"references/guidance.json").read_text(encoding="utf8"))["visual_plan"]
        for mode in ("plan","complete","patch","section-1"):
            prompt=compose.packet(mode, {"sections":[{"heading":"Evidence"}]} if mode=="section-1" else None)
            self.assertIn("4–8 English words excluding citations",prompt)
            self.assertIn("one or two connected sentences",prompt)
            self.assertNotIn("Describe all panels in a compact caption",prompt)
            self.assertNotIn("short captions that interpret",prompt)
            self.assertIn("one-sided Fisher exact test",prompt)
            if mode=="complete":
                for line in prompt.rsplit("OUTPUT FORMAT — JSON Lines.",1)[1].splitlines():
                    if line.startswith(('["FIG",','["TABLE",')):
                        _,key,label=json.loads(line)
                        self.assertEqual(compose.cited_numbers(label),set(plan[key]["cite"]))
                        self.assertEqual(label.count("."),1)

    def test_cost_considers_moderate_gaps_and_extreme_blank_pages(self):
        def score(gaps,advice=()):
            return layout_choice.penalty({"pages":list(range(len(gaps))),"layout_advice":advice,
                    "page_metrics":[{"bottom_whitespace_mm":x} for x in gaps]})
        self.assertLess(score([10,12,125]),score([44,36,125]))
        self.assertLess(score([15,15,125],[{"kind":"linked_displays_split"}]),score([110,80,125]))
        self.assertLess(score([10,12,125]),score([10,12,125],[{"kind":"table_continues"}]))

    def test_solver_preserves_heading_exhibit_caption_and_takeaway(self):
        from page_fit import plan_pages
        # Each item is one intact unit. One large chart and two shorter spans.
        units=[(400,0,0),(340,35,0),(300,0,60),(300,0,40),(600,0,0)]
        pages=plan_pages(units,720,{})
        self.assertEqual([(i,j) for i,j,_ in pages],[(0,2),(2,4),(4,5)])
        self.assertEqual(pages[-1][2],0)  # Room for references.
        self.assertLess(pages[0][2],0)
        self.assertGreater(pages[1][2],0)
        self.assertFalse(plan_pages([(900,0,0)],720,{}))

    def test_clinical_series_only_flows_between_whole_cases(self):
        from docx import Document
        from display_layout import add_table
        rows = [["Source", "Comparison", "Outcome", "Result"]] + [
            [f"Study {i}", "Contrast", "Outcome", "Result"] for i in range(8)]
        for compact in (False, True):
            doc = Document()
            add_table(doc, "Clinical comparisons [1].", rows, 1, compact_layout=compact)
            table = doc.tables[0]
            self.assertTrue(table.rows[0]._tr.xpath("./w:trPr/w:tblHeader"))
            self.assertTrue(all(row._tr.xpath("./w:trPr/w:cantSplit") for row in table.rows))
            keep = [r.cells[0].paragraphs[0].paragraph_format.keep_with_next for r in table.rows]
            self.assertTrue(all(keep[:3] + keep[-2:]))
            self.assertEqual(all(keep), not compact)
            self.assertTrue(doc.paragraphs[-1].paragraph_format.keep_with_next)
