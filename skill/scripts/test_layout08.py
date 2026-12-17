"""Regression tests for the English display and legibility contract."""
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document

import compose
import manuscript


class LayoutContract08Test(unittest.TestCase):
    def render(self, lines, registered):
        work = tempfile.TemporaryDirectory()
        folder = Path(work.name)
        renderer = Path(__file__).resolve().with_name("render.py")
        prior = os.getcwd()
        error = None
        try:
            with patch.object(compose, "charts", return_value={}), \
                 patch.object(compose, "tables", return_value=registered), \
                 patch.object(manuscript, "assemble", return_value=lines), \
                 patch.object(sys, "argv", ["render.py", str(folder)]):
                runpy.run_path(str(renderer))
        except Exception as exc:
            error = exc
        finally:
            os.chdir(prior)
        if error is not None:
            work.cleanup()
            raise error
        return work, folder / "pending.docx"

    def test_registered_rows_are_preserved_and_rank_is_highlighted(self):
        rows = [
            ["Ingredients", "Nodes", "Rank", "Fixed rank"],
            ["PBO + prallethrin", "65", "1/20", "1/12"],
            ["Permethrin + prallethrin", "52", "2/20", "2/12"],
        ]
        lines = [["TABLE", "Ranking  (experiment/display_sources.csv · node_sensitivity)"],
                 *[["ROW", *row] for row in rows], ["P", "Interpretation [26]."]]
        work, path = self.render(lines, {"node_sensitivity": rows})
        self.addCleanup(work.cleanup)
        doc = Document(path)
        actual = [[cell.text for cell in row.cells] for row in doc.tables[0].rows]
        self.assertEqual(actual, rows)
        self.assertEqual(str(doc.tables[0].cell(1, 1).paragraphs[0].runs[0].font.color.rgb), "B42318")
        self.assertEqual(str(doc.tables[0].cell(1, 2).paragraphs[0].runs[0].font.color.rgb), "B42318")
        caption = next(p for p in doc.paragraphs if p.style.name == "Caption")
        self.assertTrue(caption.paragraph_format.keep_with_next)

    def test_long_url_cannot_monopolize_table_width(self):
        rows = [
            ["Evidence", "URL", "Result"],
            ["Human assay", "https://example.org/" + "verylongtoken" * 30, "Retained"],
        ]
        lines = [["TABLE", "Trace  (experiment/display_sources.csv · trace)"],
                 *[["ROW", *row] for row in rows], ["P", "Interpretation [1]."]]
        work, path = self.render(lines, {"trace": rows})
        self.addCleanup(work.cleanup)
        table = Document(path).tables[0]
        widths = [column.width.mm for column in table.columns]
        self.assertLessEqual(sum(widths), 171.1)
        self.assertLess(widths[1], 130)
        self.assertGreater(widths[0], 10)
        self.assertEqual(table.cell(1, 1).text, rows[1][1])

    def test_registered_rows_recover_malformed_key_and_drop_duplicate(self):
        rows = [["Evidence", "Result"], ["Assay", "Retained"]]
        lines = [
            ["TABLE", "Trace (experiment/display_sources.csv · Table 2)"],
            *[["ROW", *row] for row in rows],
            ["P", "First interpretation [1]."],
            ["TABLE", "Repeated trace (experiment/display_sources.csv: wrong_key)"],
            *[["ROW", *row] for row in rows],
            ["P", "Second interpretation [1]."],
        ]
        work, path = self.render(lines, {"trace": rows})
        self.addCleanup(work.cleanup)
        doc = Document(path)
        self.assertEqual(len(doc.tables), 1)
        self.assertEqual([[cell.text for cell in row.cells] for row in doc.tables[0].rows], rows)
        captions=[p.text for p in doc.paragraphs if p.style.name == "Caption"]
        self.assertEqual(captions, ["Table 1. Trace  (experiment/display_sources.csv · trace)"])
        prose=[p.text for p in doc.paragraphs if "interpretation" in p.text]
        self.assertEqual(prose, ["First interpretation [1].", "Second interpretation [1]."])

    def test_manuscript_corrects_swapped_kind_and_canonicalizes_locator(self):
        plan={"title":"Title","short":"Short","overview":["Overview."],
              "sections":[{"heading":"Results","focus":"Results"}]}
        sections=[[
            ["FIG","trace","Trace (experiment/display_sources.csv · wrong key) [1]."],
            ["TABLE","trace","Duplicate trace [1]."],
            ["P","Interpretation [1]."],
        ]]
        rows=[["Evidence","Result"],["Assay","Retained"]]
        with patch.object(manuscript,"tables",return_value={"trace":rows}), \
             patch.object(manuscript,"compose_charts",return_value={}), \
             patch.object(manuscript,"source_registry",return_value={}):
            events=manuscript.blocks(plan,sections,preview=True)
        tables=[event for event in events if event[0]=="TABLE"]
        self.assertEqual(len(tables),1)
        self.assertIn("experiment/display_sources.csv · trace",tables[0][1])
        self.assertNotIn("wrong key",tables[0][1])

    def test_unmatched_or_changed_or_korean_table_is_rejected(self):
        valid = [["Evidence", "Result"], ["Assay", "Retained"]]
        cases = [
            ([['TABLE', 'Raw table'], ['ROW', *valid[0]],
              ['ROW', 'Unregistered', 'Value']], {"trace": valid}, "exactly one registered"),
            ([['TABLE', 'Trace  (experiment/display_sources.csv · trace)'], ['ROW', *valid[0]],
              ['ROW', 'Assay', 'Changed']], {"trace": valid}, "differ"),
            ([['TABLE', 'Trace  (experiment/display_sources.csv · trace)'], ['ROW', *valid[0]],
              ['ROW', '시험', 'Retained']], {"trace": [[*valid[0]], ['시험', 'Retained']]}, "Korean"),
        ]
        for lines, registered, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                work, _ = self.render(lines, registered)
                work.cleanup()


if __name__ == "__main__":
    unittest.main()
