"""Regression tests for dense, readable report typesetting."""
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from PIL import Image

import compose
import manuscript
from display_layout import figure_height_limit, figure_width


class Typeset11Test(unittest.TestCase):
    def render(self, lines, registered):
        work = tempfile.TemporaryDirectory(dir=os.environ.get("TEMP"))
        folder = Path(work.name)
        renderer = Path(__file__).resolve().with_name("render.py")
        prior = os.getcwd()
        try:
            with patch.object(compose, "charts", return_value={}), \
                 patch.object(compose, "tables", return_value=registered), \
                 patch.object(manuscript, "assemble", return_value=lines), \
                 patch.object(sys, "argv", ["render.py", str(folder)]):
                runpy.run_path(str(renderer))
        finally:
            os.chdir(prior)
        return work, Document(folder / "pending.docx")

    def test_reference_spacing_leaves_body_unchanged(self):
        lines = [["P", "Body text."], ["H", "References"], ["REF", "[1] Registered source"]]
        work, doc = self.render(lines, {})
        self.addCleanup(work.cleanup)
        reference = doc.paragraphs[-1].paragraph_format
        self.assertTrue(reference.keep_together)
        self.assertAlmostEqual(reference.left_indent.mm, 6.5, places=1)
        self.assertAlmostEqual(reference.first_line_indent.mm, -6.5, places=1)
        for p, before, after in ((doc.paragraphs[0], 3, 6), (doc.paragraphs[-1], 0, 2)):
            self.assertEqual(p.runs[0].font.size.pt, 11)
            self.assertEqual(p.paragraph_format.line_spacing.pt, 15)
            self.assertEqual(p.paragraph_format.space_before.pt, before)
            self.assertEqual(p.paragraph_format.space_after.pt, after)

    def test_assay_comparison_emphasizes_only_decisive_numeric_runs(self):
        rows = [
            ["Pair", "Matched AIDs", "Retained AIDs", "Genes", "Terms", "Nodes", "Rank"],
            ["PBO + prallethrin", "57", "48", "31", "14", "45", "1/9"],
            ["Permethrin + prallethrin", "34", "29", "21", "8", "29", "2/9"],
        ]
        lines = [["TABLE", "Assay comparison (experiment/display_sources.csv · assay_comparison)"],
                 *[["ROW", *row] for row in rows], ["P", "The restricted screen retains the lead [28]."]]
        work, doc = self.render(lines, {"assay_comparison": rows})
        self.addCleanup(work.cleanup)
        table = doc.tables[0]
        for column in (5, 6):
            lead = table.cell(1, column).paragraphs[0].runs[0]
            runner = table.cell(2, column).paragraphs[0].runs[0]
            self.assertEqual(str(lead.font.color.rgb), "B42318")
            self.assertTrue(lead.font.bold)
            self.assertNotEqual(str(runner.font.color.rgb), "B42318")
        # Input values and 11 pt body formatting remain unchanged.
        self.assertEqual([[c.text for c in r.cells] for r in table.rows], rows)
        self.assertTrue(all(run.font.size.pt == 11 for row in table.rows[1:]
                            for cell in row.cells for p in cell.paragraphs for run in p.runs if run.text))

    def test_numeric_ranges_do_not_wrap_inside_table_cells(self):
        rows = [
            ["Study", "Exposure contrast", "Outcome", "Interpretation"],
            ["NHANES", "Product model", "β=0.0273; 95% CI -0.077 to 0.132",
             "The interval crosses zero."],
        ]
        lines = [["TABLE", "Clinical context (experiment/display_sources.csv · clinical_context)"],
                 *[["ROW", *row] for row in rows], ["P", "The interval is imprecise [33]."]]
        work, doc = self.render(lines, {"clinical_context": rows})
        self.addCleanup(work.cleanup)
        cell = doc.tables[0].cell(1, 2)
        self.assertIsNotNone(cell._tc.tcPr.find(qn("w:noWrap")))
        self.assertEqual(cell.text, rows[1][2])

    def test_mixed_metric_cell_preserves_text_and_marks_only_primary_value(self):
        rows = [
            ["Pair", "Product records"],
            ["PBO + pyrethrins", "8 of 111; BH q=0.125"],
            ["PBO + prallethrin", "3 of 111; BH q=1.000"],
        ]
        lines = [["TABLE", "Inventory context (experiment/display_sources.csv · inventory_context)"],
                 *[["ROW", *row] for row in rows], ["P", "The product count is descriptive [23]."]]
        work, doc = self.render(lines, {"inventory_context": rows})
        self.addCleanup(work.cleanup)
        cell = doc.tables[0].cell(1, 1)
        self.assertEqual(cell.text, rows[1][1])
        marked = [run for run in cell.paragraphs[0].runs
                  if str(run.font.color.rgb) == "B42318"]
        self.assertEqual([run.text for run in marked], ["8"])
        self.assertTrue(marked[0].font.bold)
        self.assertTrue(any(run.text.startswith(" of 111") and not run.font.bold
                            for run in cell.paragraphs[0].runs))

    def test_caption_and_interpretation_are_kept_as_one_visual_unit(self):
        rows = [["Evidence", "Result"], ["Assay", "Retained"]]
        lines = [["TABLE", "Trace (experiment/display_sources.csv · trace)"],
                 *[["ROW", *row] for row in rows],
                 ["P", "This result changes the candidate interpretation [28]."]]
        work, doc = self.render(lines, {"trace": rows})
        self.addCleanup(work.cleanup)
        caption = next(p for p in doc.paragraphs if p.style.name == "Caption")
        interpretation = next(p for p in doc.paragraphs if p.text.startswith("This result"))
        self.assertEqual(caption.alignment, WD_ALIGN_PARAGRAPH.CENTER)
        self.assertIsNotNone(caption._p.pPr.find(qn("w:keepNext")))
        self.assertEqual(caption._p.getnext(), interpretation._p)

    def test_candidate_decision_table_reserves_prose_width_and_marks_lead(self):
        rows = [
            ["Pair", "Nodes", "Rank", "Seven-study match", "Decision evidence"],
            ["PBO + prallethrin", "65", "1/20", "PBO only", "Molecular follow-up"],
            ["Permethrin + prallethrin", "52", "2/20", "Permethrin only", "Source-removal alternative"],
        ]
        lines = [
            ["TABLE", "Candidate decisions (experiment/display_sources.csv · candidate_decisions)"],
            *[["ROW", *row] for row in rows],
            ["P", "The leading pair remains conditional [26]."],
        ]
        work, doc = self.render(lines, {"candidate_decisions": rows})
        self.addCleanup(work.cleanup)
        table = doc.tables[0]
        widths = [column.width.mm for column in table.columns]
        self.assertGreater(widths[4], widths[1] * 3)
        for column in (1, 2):
            lead = table.cell(1, column).paragraphs[0].runs[0]
            self.assertEqual(str(lead.font.color.rgb), "B42318")
            self.assertTrue(lead.font.bold)
        self.assertEqual([[cell.text for cell in row.cells] for row in table.rows], rows)

    def test_near_square_human_panel_can_use_nearly_full_text_width(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TEMP")) as tmp:
            source = Path(tmp) / "human.png"
            Image.new("RGB", (1000, 960), "white").save(source)
            width = figure_width(
                source,
                maximum_width=170,
                maximum_height=figure_height_limit("priority_human"),
            )
        self.assertGreaterEqual(width, 169)
        self.assertLessEqual(width, 170)


if __name__ == "__main__":
    unittest.main()
