"""Offline layout regression with synthetic data, no model calls."""
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

import compose
import manuscript
from editorial_audit import audit, flags


class LayoutTest(unittest.TestCase):
    def test_layout(self):
        lines = [["TABLE", "Example  (experiment/display_sources.csv · candidates)"], ["ROW", "Ingredients", "Product records"],
                 ["ROW", "A long ingredient description for a wider column", "8"],
                 ["ROW", "Short", "2"], ["FIG", "sample", "Chart [1]"],
                 ["H", "References"], ["REF", "[1] PMID 123 Example"]]
        with tempfile.TemporaryDirectory() as td:
            image = Path(td, "charts", "sample.png")
            image.parent.mkdir()
            Image.new("RGB", (100, 40), "white").save(image)
            charts = {"sample": {"sha256": compose.sha(image)}}
            registered = {"candidates": [line[1:] for line in lines if line[0] == "ROW"]}
            renderer = Path(__file__).resolve().with_name("render.py")
            with patch.object(compose, "charts", return_value=charts), \
                 patch.object(compose, "tables", return_value=registered), \
                 patch.object(manuscript, "assemble", return_value=lines), \
                 patch.object(sys, "argv", ["render.py", td]):
                cwd = os.getcwd()
                try:
                    runpy.run_path(str(renderer))
                finally:
                    os.chdir(cwd)
            path = Path(td, "pending.docx")
            import evidence_gate
            Path(td, "evidence-review.json").write_text("{}")
            with patch.object(compose, "charts", return_value=charts):
                evidence_gate.verify_render(Path(td), lines)
                with self.assertRaisesRegex(
                    ValueError,
                    "Rendered content differs|Cited source has no reference entry|Reference entry is not cited",
                ):
                    evidence_gate.verify_render(Path(td), lines[:-1] + [["REF","[2] Other"]])
            doc = Document(path)
            self.assertEqual(audit(path)["body_words"], 0)
            table = doc.tables[0]
            self.assertGreater(table.columns[0].width, table.columns[1].width)
            self.assertLessEqual(sum(c.width.mm for c in table.columns), 171.1)
            self.assertTrue(table.rows[-1].cells[0].paragraphs[0].paragraph_format.keep_with_next)
            self.assertEqual(str(table.cell(1, 1).paragraphs[0].runs[0].font.color.rgb), "B42318")
            self.assertNotEqual(str(table.cell(2, 1).paragraphs[0].runs[0].font.color.rgb), "B42318")
            caps = [p for p in doc.paragraphs if p.style.name == "Caption"]
            self.assertEqual([p.text for p in caps],
                             ["Table 1. Example  (Source: experiment/tables/candidate_assessment.csv)",
                              "Figure 1. Chart [1]"])
            self.assertEqual(caps[0]._p.getprevious().tag, qn("w:tbl"))
            self.assertTrue(caps[1]._p.getprevious().xpath(".//w:drawing"))
            for p in caps:
                self.assertEqual(p.alignment, WD_ALIGN_PARAGRAPH.CENTER)
                self.assertEqual(p.runs[0].font.size.pt, 10)
                self.assertTrue(p.paragraph_format.keep_with_next)
            self.assertEqual(caps[0].runs[-1].font.size.pt, 8)
            self.assertEqual(doc.core_properties.author, "Upstage Solar Mini 4.5")
            references = [p for p in doc.paragraphs if p.text.strip() == "References"]
            self.assertEqual(len(references), 1)
            self.assertEqual(references[0].style.name, "Normal")
            self.assertEqual(references[0].runs[0].font.size.pt, 11)
            entries = [p for p in doc.paragraphs if "PMID 123" in p.text]
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0].style.name, "Normal")
            hyperlink_runs = entries[0]._p.xpath(".//w:hyperlink/w:r[.//w:t]")
            self.assertTrue(hyperlink_runs)
            for run in hyperlink_runs:
                properties = run.find(qn("w:rPr"))
                self.assertEqual(properties.find(qn("w:sz")).get(qn("w:val")), "22")
                self.assertEqual(properties.find(qn("w:szCs")).get(qn("w:val")), "22")

    def test_factual_checks(self):
        self.assertIn("bed_net_arm", flags("PBO is absent from the comparison"))
        self.assertIn("detected_scale", flags("The binary detection model for 3-PBA"))
        self.assertIn("brain_region", flags("GSE53987 supplies temporal cortex"))
        self.assertIn("hospital_citation", flags("South India hospital cohort [16]."))
        self.assertIn("nr3c1_counts", flags("12 to 9 after removing NR3C1"))
        self.assertIn("ctd_gene_side", flags("IL1B, AKT1, and CASP4 for pyrethrins"))
        self.assertIn("nominal_genes", flags("The only nominal association among the shared seven is REV3L"))
        self.assertIn("hippocampus_denominator", flags("only shared-seven gene testable in hippocampus"))
        self.assertFalse(flags("South India hospital cohort [20]. The count fell from 9 to 3 after removing NR3C1."))
