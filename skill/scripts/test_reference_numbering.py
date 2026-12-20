"""Final-display reference numbering regressions; no provider or report output."""
import json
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
from editorial_audit import audit
from reference_numbering import renumber_events


class ReferenceNumberingTest(unittest.TestCase):
    def test_first_use_controls_contiguous_numbers_and_reference_order(self):
        events = [
            ("P", "GEO result [32], then surveillance [2]."),
            ("TABLE", "Context [42]."),
            ("ROW", "Evidence", "Source [32]"),
            ("H", "References"),
            ("REF", "[2]  CDC MMWR"),
            ("REF", "[32]  GSE53987"),
            ("REF", "[42]  PMID 21903774"),
        ]
        actual, mapping = renumber_events(events)
        self.assertEqual(mapping, {32: 1, 2: 2, 42: 3})
        self.assertEqual(actual[0][1], "GEO result [1], then surveillance [2].")
        self.assertEqual(actual[2][2], "Source [1]")
        self.assertEqual(
            [event[1].split()[0] for event in actual if event[0] == "REF"],
            ["[1]", "[2]", "[3]"],
        )

    def test_unknown_and_unused_references_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "no reference entry"):
            renumber_events([("P", "Claim [32]."), ("REF", "[2] Source")], strict=True)
        with self.assertRaisesRegex(ValueError, "not cited"):
            renumber_events(
                [("P", "Claim [2]."), ("REF", "[2] Source"), ("REF", "[32] Other")],
                strict=True,
            )

    def test_renderer_preserves_table_content_and_reference_hyperlinks(self):
        rows = [["Evidence", "Result"], ["GEO [32]", "Observed [42]"]]
        lines = [
            ["TITLE", "Test"],
            ["SHORT", "Test"],
            ["P", "GEO result [32], then surveillance [2]."],
            ["TABLE", "Context [42]."],
            *[["ROW", *row] for row in rows],
            ["P", "Interpretation [42]."],
            ["H", "References"],
            ["REF", "[2]  CDC MMWR 49(22)"],
            ["REF", "[32]  GSE53987"],
            ["REF", "[42]  PMID 21903774"],
        ]
        with tempfile.TemporaryDirectory(dir=os.environ.get("TEMP")) as tmp:
            folder = Path(tmp)
            renderer = Path(__file__).with_name("render.py")
            prior = os.getcwd()
            try:
                with patch.object(compose, "charts", return_value={}), \
                     patch.object(compose, "tables", return_value={"context": rows}), \
                     patch.object(manuscript, "assemble", return_value=lines), \
                     patch.object(sys, "argv", ["render.py", str(folder)]):
                    runpy.run_path(str(renderer))
            finally:
                os.chdir(prior)
            doc = Document(folder / "pending.docx")
            body = next(p for p in doc.paragraphs if p.text.startswith("GEO result"))
            self.assertEqual(body.text, "GEO result [1], then surveillance [2].")
            self.assertEqual(doc.tables[0].cell(1, 0).text, "GEO [1]")
            self.assertEqual(doc.tables[0].cell(1, 1).text, "Observed [3]")
            references = [p for p in doc.paragraphs if p.text.startswith("[")]
            self.assertEqual([p.text.split()[0] for p in references], ["[1]", "[2]", "[3]"])
            targets = [
                rel.target_ref
                for rel in doc.part.rels.values()
                if rel.reltype.endswith("/hyperlink")
            ]
            self.assertIn(
                "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE53987", targets
            )
            self.assertIn("https://pubmed.ncbi.nlm.nih.gov/21903774/", targets)
            meta = json.loads((folder / "render.json").read_text(encoding="utf8"))
            self.assertEqual(meta["reference_map"], {"32": 1, "2": 2, "42": 3})

    def test_editorial_audit_restores_stable_ids_before_science_checks(self):
        lines = [
            ["TITLE", "Test"],
            ["SHORT", "Test"],
            ["P", "The South India acute deliberate-self-harm cohort is cited here [20]."],
            ["P", "The bed-net trial is a separate source [16]."],
            ["H", "References"],
            ["REF", "[16]  PMC9893672   ·   Bed-net trial"],
            ["REF", "[20]  PMC11670549   ·   South India cohort"],
        ]
        with tempfile.TemporaryDirectory(dir=os.environ.get("TEMP")) as tmp:
            folder = Path(tmp)
            renderer = Path(__file__).with_name("render.py")
            prior = os.getcwd()
            try:
                with patch.object(compose, "charts", return_value={}), \
                     patch.object(compose, "tables", return_value={}), \
                     patch.object(manuscript, "assemble", return_value=lines), \
                     patch.object(sys, "argv", ["render.py", str(folder)]):
                    runpy.run_path(str(renderer))
            finally:
                os.chdir(prior)
            result = audit(folder / "pending.docx")
            findings = [flag for _, flags in result["advisory_findings"] for flag in flags]
            self.assertNotIn("hospital_citation", findings)


if __name__ == "__main__":
    unittest.main()
