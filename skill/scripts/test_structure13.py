"""Replay the two EOF shapes without storing any report or using a provider."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from docx import Document
from docx.oxml.ns import qn
import claim_checks
import complete_run as flow
import compose
import recovery
import release_review
from test_complete_run import sample, mock_provider, inspected


def full():
    obj = json.loads(sample())
    obj.pop("references")
    obj["overview"].append('An escaped "quote", ] and } inside a paragraph.')
    return obj


class Structure13(unittest.TestCase):
    def test_complete_packet_ends_with_one_unambiguous_protocol(self):
        packet = compose.packet("complete")
        self.assertIn("OUTPUT FORMAT — JSON Lines", packet)
        self.assertIn("single closing square bracket", packet[-100:])
        self.assertNotIn("]]}]}",packet)
        self.assertNotIn("OUTPUT FORMAT — JSON Lines", compose.packet("patch"))
        self.assertNotIn('"references":"References"', packet)
        self.assertNotIn('Set "references" to the literal', packet)
        self.assertNotIn("last five non-whitespace characters", compose.packet("patch"))

    def test_only_root_can_be_closed(self):
        original = full()
        for obj in (original, dict(original, references="References")):
            text = json.dumps(obj)
            with self.assertRaises(json.JSONDecodeError):
                flow.decode(text[:-1])
            self.assertEqual(flow.json_value(text[:-1], recover=True), obj)
            self.assertEqual(flow.decode(text[:-1], recover=True), flow.decode(text))
        text = json.dumps(original)
        for broken in (text[:-2], text[:-7], text[:-1] + ', "references": "Ref',
                       text.replace(', "short"', ' "short"')[:-1],
                       text.replace('"short":', '"short":"X","short":')[:-1],
                       text[:-1] + ', "other":[]', '{"title":"X","overview":["Hi"]',
                       text[:-1] + ' prose', text[:-1] + ', "sections":[]'):
            with self.subTest(end=broken[-48:]), self.assertRaises(ValueError):
                flow.decode(broken, recover=True)

    def test_missing_root_uses_one_verified_response(self):
        with TemporaryDirectory() as tmp:
            job = Path(tmp)
            (job/"charts").mkdir()
            obj = full()
            raw = json.dumps(obj)[:-1]
            for block in obj["sections"][0]["blocks"]:
                if block[0] == "FIG":
                    name = block[1]+".png"
                    (job/"charts"/name).write_bytes((compose.ROOT/"experiment/figures"/name).read_bytes())
            provider = mock_provider(raw)
            flow.run_complete(job, "write", 2, invoke=provider, inspect_fn=inspected)
            self.assertEqual(provider.call_count, 1)
            self.assertTrue((job/"report.docx").is_file())
            self.assertEqual(compose.read(job/"complete-1/answer.txt"), raw)
            state = json.loads(compose.read(job/"completion.json"))
            self.assertEqual(state["recoveries"][0]["action"], "close missing root object")

    def test_only_explicit_contradictions(self):
        valid = "28 are unevaluable because one or both sides lack mappings [26]."
        self.assertNotIn(claim_checks.UNEVALUABLE_PAIRS, claim_checks.errors(valid))
        self.assertIn(claim_checks.UNEVALUABLE_PAIRS, claim_checks.errors(
            "All 28 pairs lacked mappings on both sides [26]."))
        self.assertFalse(release_review.contradictions(
            "NHANES modifier estimates for urinary 3-PBA include sex beta 0.2927 and age beta -0.0138 [33]."))
        self.assertTrue(release_review.contradictions("The NHANES product term beta was -0.0273 [33]."))
        self.assertTrue(release_review.contradictions("The 3-PBA × TCPy beta was 0.2927 [33]."))
        self.assertFalse(release_review.contradictions("The NHANES detected model estimate was 0.0593 [33]."))

    def test_recovery_uses_the_same_table_and_figure_layout(self):
        obj = full()
        obj["sections"][0]["blocks"] = [
            ["FIG", "priority_network", "Network [26]."],
            *[["TABLE", k, "Comparison [26]."] for k in compose.tables()],
            ["P", "Final statement."]]
        blocks = list(recovery.read_blocks(obj))
        doc = Document(BytesIO(recovery.render_recovery(None, blocks, "PARTIAL")))
        self.assertIn(obj["short"], doc.sections[0].header.paragraphs[0].text)
        self.assertEqual(len(doc.inline_shapes), 1)
        self.assertEqual(len(doc.tables), len(compose.tables()))
        for table in doc.tables:
            self.assertFalse(table.autofit)
            self.assertGreater(len({col.width for col in table.columns}), 1)
            self.assertTrue(table.rows[0]._tr.xpath("./w:trPr/w:tblHeader"))
            self.assertTrue(all(row._tr.xpath("./w:trPr/w:cantSplit") for row in table.rows))
            self.assertTrue(table.rows[0].cells[0]._tc.xpath("./w:tcPr/w:shd"))
        assay = next(t for t in doc.tables if t.cell(0, 1).text == "Matched AIDs")
        self.assertGreater(assay.columns[0].width.mm, 55)
        self.assertGreater(assay.columns[0].width, 2 * assay.columns[1].width)
        self.assertEqual(str(assay.cell(1, 5).paragraphs[0].runs[0].font.color.rgb), "B42318")
        self.assertTrue(assay.cell(1, 5).paragraphs[0].alignment == 2)
        for key, table in zip(compose.tables(), doc.tables, strict=True):
            values = [[" ".join(cell.text.split()) for cell in row.cells] for row in table.rows]
            expected = [[" ".join(str(x).split()) for x in row] for row in compose.tables()[key]]
            self.assertEqual(values, expected)
        picture = next(p for p in doc.paragraphs if p._p.find(".//"+qn("w:drawing")) is not None)
        self.assertTrue(picture.paragraph_format.keep_together)
        self.assertTrue(picture.paragraph_format.keep_with_next)
        self.assertEqual(len([p for p in doc.paragraphs if p.style.name == "Caption"]), 1+len(doc.tables))
