"""Offline checks for Solar-authored captions, references and accessible descriptions."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from docx import Document
from docx.oxml.ns import qn
from PIL import Image

from display_layout import add_caption, add_picture, add_table, caption_view


class CaptionViewTests(unittest.TestCase):
    title = "Identifier trail and AOP 442 event coverage for PBO plus pyrethrins only"
    refs = "[1] [5] [6] [26]"
    source = "  (Source: experiment/tables/audit5_stable.csv)"
    original = (title + ". PBO alone has 19 rat records, including 4 active and an LDH "
                "cytotoxicity control, while pyrethrins has missing coverage with zero "
                "records in this extract, and R-HSA-211945 is a separate pathway lookup " + refs + ".")

    def test_image_and_table_round_trip_preserves_the_full_solar_description(self):
        doc = Document()
        data = BytesIO()
        Image.new("RGB", (20, 10), "white").save(data, "PNG")
        add_picture(doc, data, "audit5_bridge")
        add_caption(doc, "Figure", 9, self.original + self.source)
        add_table(doc, self.original + self.source, [["Test"], ["Row"]], 1, compact_layout=True)
        buf = BytesIO()
        doc.save(buf)
        doc = Document(buf)
        captions = [p for p in doc.paragraphs if p.style.name == "Caption"]
        self.assertEqual(len(captions), 2)
        for label, p in zip(("Figure 9", "Table 1"), captions):
            self.assertEqual(p.text.replace("\n", ""), label + ". " + self.title + " " + self.refs + "." + self.source)
            self.assertTrue(p.text.endswith(self.source))
            self.assertEqual([r.font.size.pt for r in p.runs], [10, 8])
            self.assertTrue(p.paragraph_format.keep_with_next)
        self.assertEqual(doc.inline_shapes[0]._inline.docPr.get("descr"), self.original)
        desc = doc.tables[0]._tbl.tblPr.find(qn("w:tblDescription"))
        self.assertEqual(desc.get(qn("w:val")), self.original)

    def test_keep_unbroken_or_ambiguous_captions_intact(self):
        for line in ("Brief comparison [1].", "Mean difference of 0.15 at follow-up [1].",
                     "First result [1]. Second result differs substantially in the other subgroup [2].",
                     "Effects in the U.S. Adult sample includes only participants with complete follow-up [2].",
                     "Two groups differed. However, the difference disappeared in the main model [3].",
                     "Short title. No citation cluster at the end of this long note."):
            self.assertEqual(caption_view(line + self.source), (line + self.source, None))

    def test_question_and_citation_order_survive(self):
        text = "Which terms overlap? This comparison uses separate biological records across two sources [8] [2]."
        visible, description = caption_view(text + self.source)
        self.assertEqual(visible, "Which terms overlap? [8] [2]." + self.source)
        self.assertEqual(description, text)
        self.assertEqual(caption_view(visible), (visible, None))

    def test_render_check_requires_the_original_description_and_all_citations(self):
        from evidence_gate import verify_render
        from manuscript import display_caption
        from reference_numbering import renumber_events
        caption = display_caption(self.original, "db_questions")
        rows = [["Test"], ["Row"]]
        events = [("TABLE", caption), *(("ROW", *r) for r in rows),
                  *(("REF", f"[{n}] Sample {n}") for n in (1, 5, 6, 26))]
        visible, _ = renumber_events(events, strict=True)
        doc = Document()
        add_table(doc, visible[0][1], rows, 1)
        for kind, text in visible[3:]:
            doc.add_paragraph(text)
        with TemporaryDirectory() as tmp:
            job = Path(tmp)
            (job / "evidence-review.json").write_text("{}", encoding="utf8")
            doc.save(job / "pending.docx")
            verify_render(job, events)
            prop = doc.tables[0]._tbl.tblPr.find(qn("w:tblDescription"))
            prop.set(qn("w:val"), "Changed")
            doc.save(job / "pending.docx")
            with self.assertRaisesRegex(ValueError, "Solar description changed"):
                verify_render(job, events)
