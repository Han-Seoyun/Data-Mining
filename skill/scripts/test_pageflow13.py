"""Deterministic typesetting regressions; no provider or production report."""
import json
from io import BytesIO
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from docx import Document

import compose
import manuscript


class PageFlow13(unittest.TestCase):
    def render(self, compact):
        work = tempfile.TemporaryDirectory()
        root = Path(work.name)
        chart = root / "charts" / "priority_assays.png"
        chart.parent.mkdir()
        Image.new("RGB", (100, 100), "white").save(chart)
        rows = [["Pair", "Genes", "Terms", "Nodes", "Rank"],
                ["Lead pair", "31", "14", "45", "1/9"],
                ["Comparison pair", "21", "8", "29", "2/9"]]
        lines = [["TITLE", "Test"], ["SHORT", "Test"], ["H", "Summary"],
                 ["P", "Body paragraph."], ["H","Assays"],
                 ["FIG", "priority_assays", "Assay comparison."],
                 ["P", "Figure interpretation."],
                 ["TABLE", "Pair comparison."],
                 *[["ROW", *row] for row in rows],
                 ["P", "Table interpretation."],
                 ["H", "References"], ["REF", "[1] PMID 123 Example"]]
        charts = {"priority_assays": {"sha256": compose.sha(chart)}}
        env = {"DM_LAYOUT_COMPACT": "1"} if compact else {}
        renderer = Path(__file__).with_name("render.py")
        with patch.object(compose, "charts", return_value=charts), \
             patch.object(compose, "tables", return_value={"comparison": rows}), \
             patch.object(manuscript, "assemble", return_value=lines), \
             patch.object(sys, "argv", ["render.py", str(root)]), \
             patch.dict(os.environ, env, clear=False):
            if not compact:
                os.environ.pop("DM_LAYOUT_COMPACT", None)
            before = os.getcwd()
            try:
                runpy.run_path(str(renderer))
            finally:
                os.chdir(before)
        return work, Document(root / "pending.docx"), json.loads(
            (root / "render.json").read_text(encoding="utf8"))

    def check_page_furniture(self,doc):
        from docx.oxml.ns import qn
        section=doc.sections[0]
        self.assertFalse(section.different_first_page_header_footer)
        self.assertFalse(doc.settings.odd_and_even_pages_header_footer)
        header=section.header.paragraphs[0]
        title,student=header.text.split("\t")
        self.assertTrue(title)
        self.assertEqual(student,"20251261 한서윤")
        self.assertEqual(header.alignment,0)
        self.assertEqual(header._p.xpath("./w:pPr/w:tabs/w:tab")[0].get(qn("w:val")),"right")
        self.assertEqual(header.runs[0].font.size.pt,9)
        self.assertEqual(header.runs[-1].font.size.pt,9)
        self.assertTrue(header._p.xpath("./w:pPr/w:pBdr/w:bottom"))
        paragraph=section.footer.paragraphs[0]
        self.assertEqual(paragraph.text.strip(),"")
        self.assertEqual(paragraph.alignment,0)
        self.assertEqual(paragraph._p.xpath("./w:fldSimple")[0].get(qn("w:instr")),"PAGE")
        self.assertEqual(paragraph._p.xpath("./w:pPr/w:tabs/w:tab")[0].get(qn("w:val")),"right")
        self.assertFalse(any("20251261" in p.text for p in doc.paragraphs))

    def test_recovery_and_minimal_package_share_the_header_and_footer(self):
        import recovery
        self.check_page_furniture(Document(BytesIO(recovery.plain_document(["Test."]))))
        self.check_page_furniture(Document(BytesIO(recovery.render_recovery(None,[["P","Test."]],"Test"))))

    def test_compact_pass_preserves_body_contract_and_tightens_exhibits(self):
        standard, standard_doc, standard_meta = self.render(False)
        compact, compact_doc, compact_meta = self.render(True)
        self.addCleanup(standard.cleanup)
        self.addCleanup(compact.cleanup)

        for doc in (standard_doc,compact_doc):
            self.check_page_furniture(doc)
            self.assertEqual([p.text for p in doc.paragraphs[:4]], ["Test","Summary","Body paragraph.","Assays"])
            for p in (doc.paragraphs[1],doc.paragraphs[3]):
                self.assertEqual(p.style.name,"Heading 1")
                self.assertEqual(p.runs[0].font.size.pt,16)
                self.assertTrue(p.paragraph_format.keep_with_next)
                self.assertFalse(p.paragraph_format.page_break_before)
            self.assertEqual(doc.sections[0].header.paragraphs[0].text, "Test\t20251261 한서윤")
        self.assertEqual(standard_meta["layout_mode"], "standard")
        self.assertEqual(compact_meta["layout_mode"], "compact")
        body = next(p for p in compact_doc.paragraphs if p.text == "Body paragraph.")
        self.assertEqual(body.runs[0].font.size.pt, 11)
        self.assertEqual(body.paragraph_format.space_before.pt, 3)
        self.assertEqual(body.paragraph_format.space_after.pt, 6)
        self.assertEqual(body.paragraph_format.line_spacing.pt, 15)
        self.assertAlmostEqual(compact_doc.sections[0].left_margin.mm, 19.5, places=1)
        self.assertAlmostEqual(compact_doc.sections[0].top_margin.mm, 18.7, places=1)

        self.assertLess(compact_doc.inline_shapes[0].width,
                        standard_doc.inline_shapes[0].width)
        standard_caption = next(p for p in standard_doc.paragraphs
                                if p.text.startswith("Figure 1."))
        compact_caption = next(p for p in compact_doc.paragraphs
                               if p.text.startswith("Figure 1."))
        self.assertEqual(standard_caption.paragraph_format.space_after.pt, 6)
        self.assertEqual(compact_caption.paragraph_format.space_after.pt, 4)
        standard_last = standard_doc.tables[0].rows[-1].cells[0].paragraphs[0]
        compact_last = compact_doc.tables[0].rows[-1].cells[0].paragraphs[0]
        self.assertTrue(standard_last.paragraph_format.keep_with_next)
        # The compact table also keeps its final row with the caption.
        self.assertTrue(compact_last.paragraph_format.keep_with_next)
        self.assertTrue(compact_caption.paragraph_format.keep_with_next)
        self.assertEqual(compact_caption.alignment,1)
        self.assertEqual(compact_last.paragraph_format.space_before.pt, 0)
        self.assertEqual(compact_last.paragraph_format.space_after.pt, 0)


if __name__ == "__main__":
    unittest.main()
