"""Pagination tests use anonymous geometry only. No network, Word or publication."""
import unittest
from io import BytesIO

from docx import Document
from docx.shared import Mm, Pt
from PIL import Image

from display_layout import style
import page_fit
from layout_choice import gap_summary, penalty


class LayoutV4(unittest.TestCase):
    def fixture(self):
        doc = Document()
        section = doc.sections[0]
        section.page_height = Mm(297)
        section.top_margin = section.bottom_margin = Mm(18.7)
        section.page_width = Mm(210)
        section.left_margin = section.right_margin = Mm(19.5)
        for i in range(2):
            image = BytesIO()
            Image.new("RGB", (340, 212), "white").save(image, "PNG")
            pic = style(doc.add_paragraph(), "", line=0, keep=True)
            pic.add_run().add_picture(image, width=Mm(170))
            style(doc.add_paragraph(), f"Figure {i+1}. Test.", 10, line=12,
                  after=4, keep=True, paragraph_style="Caption")
            style(doc.add_paragraph(), "This observation changes the comparison. " * 9)
        style(doc.add_paragraph(), "References", 11, keep=True)
        return doc

    def test_initial_fit_works_even_when_word_is_unavailable(self):
        doc = self.fixture()
        before = [p.text for p in doc.paragraphs]
        self.assertTrue(page_fit.fit_displays(doc, None, ["network48", "audit5_comparison"]))
        self.assertLess(sum(s.width.mm for s in doc.inline_shapes), 340)
        for shape in doc.inline_shapes:
            self.assertAlmostEqual(shape.width / shape.height, 340/212, places=4)
            self.assertGreaterEqual(shape.width.mm, 128 - .01)
        self.assertEqual(before, [p.text for p in doc.paragraphs])
        self.assertEqual(doc.paragraphs[2].runs[0].font.size, Pt(11))
        self.assertTrue(doc.paragraphs[0].paragraph_format.keep_with_next)
        self.assertTrue(doc.paragraphs[1].paragraph_format.keep_with_next)
        self.assertFalse(doc.paragraphs[0].paragraph_format.page_break_before)

    def test_invalid_measurement_cannot_modify_geometry(self):
        doc = self.fixture()
        for counts in ([1, 3], [1, 1, -1, 1, 1, 4]):
            self.assertFalse(page_fit.fit_displays(doc, counts))
        self.assertEqual(doc.inline_shapes[0].width, Mm(170))

    def test_real_gaps_take_precedence_over_one_fewer_page(self):
        def score(gaps):
            return penalty({"pages":list(range(len(gaps))),
                            "page_metrics":[{"bottom_whitespace_mm":v} for v in gaps]})
        self.assertLess(score([8,14,25,145]), score([2,150,80]))
        self.assertLess(score([8,14,25,145]), score([56,53,22,145]))
        self.assertLess(score([8,14,25,145]), score([8,14,25,145,160]))

    def test_metrics_exclude_short_final_page_and_keep_decision_rows_readable(self):
        doc = Document()
        headers = ["Pair", "Nodes", "Rank", "Seven-study match", "Decision evidence"]
        table = doc.add_table(rows=6, cols=5)
        for cell, text in zip(table.rows[0].cells, headers):
            cell.text = text
        metrics = [dict(page=i+1, bottom_whitespace_mm=gap)
                   for i, gap in enumerate([3, 65, 190])]
        self.assertEqual(gap_summary(metrics), dict(pages=2, mean_mm=34., maximum_mm=65,
                         total_mm=68, over_15_mm=[2], over_50_mm=[2]))
        flow = dict(key="candidate_decisions", page=2, start_page=1, interpretation_same_page=True)
        data = dict(visual_flow=[flow], page_metrics=metrics)
        self.assertFalse(page_fit.restore_comparison_spacing(doc, data))
        flow["start_page"] = 2
        self.assertTrue(page_fit.restore_comparison_spacing(doc, data))
        self.assertEqual(table.cell(1,4).paragraphs[0].paragraph_format.space_after, Pt(6))

    def test_conflicting_prompt_instructions_are_resolved(self):
        import compose
        for mode in ("complete", "plan", "patch", "section-1"):
            packet = compose.packet(mode, {"sections":[{"heading":"Conclusion"}]}
                                    if mode=="section-1" else None)
            for needle in ("organophosphate", "moderate, high, or fatal",
                           "at least one of the two sources", "blood lead (Pb)",
                           "displayed estimates already count"):
                self.assertIn(needle, packet, msg=(mode, needle))

    def test_split_only_at_changed_evidence_or_population(self):
        from article_structure import paragraphs
        for pivot in ("The both-detected model", "The two blood findings",
                      "The bed-net study", "The South India hospital cohort"):
            original = "A comparison [14]. " * 10 + pivot + " addressed a separate question [14]." * 5
            parts=list(paragraphs(original))
            self.assertEqual(" ".join(parts),original)
            self.assertEqual(len(parts),2)

    def test_dense_readback_is_advice_only_and_excludes_ids(self):
        from editorial_audit import visual_advice
        notes = visual_advice([(2, "1", "AID 101, CID 102, PMID 103 [4] [5]."),
                               (4, "1", "The comparisons included 16, 42 and 87. " * 5)],
                              {"1": "Results"}, {"priority_network":1, "priority_survey":3})
        self.assertEqual(list(notes["dense_interpretations"]), ["priority_survey"])
        self.assertEqual(notes["dense_interpretations"]["priority_survey"][0]["values"], 15)
        self.assertNotIn("release_blockers", notes)
