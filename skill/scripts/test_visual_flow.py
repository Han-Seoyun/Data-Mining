"""Offline regression coverage for display selection, claim units and paragraph flow."""
from pathlib import Path
import tempfile
import unittest

from docx import Document
from docx.shared import Pt
import compose
import editorial_audit
import evidence_gate
import manuscript
import partial
import priority
from analysis.priority_panels import geo_counts, PAIRS


class VisualFlow(unittest.TestCase):
    def test_every_report_display_has_a_direct_experiment_locator(self):
        keys={*compose.REQUIRED_CAPTIONS,*compose.COMPANION_CAPTIONS,*compose.COMPARISON_CAPTIONS}
        for key in keys:
            path=manuscript.display_source_path(key)
            self.assertIsNotNone(path,key)
            self.assertTrue(path.startswith("experiment/"),key)
            self.assertTrue((compose.ROOT/path).is_file(),path)
            caption=manuscript.display_caption("Evidence [24].",key)
            self.assertTrue(caption.endswith(f"(Source: {path})"),caption)
            self.assertEqual(manuscript.display_key(caption),key)
        self.assertEqual(manuscript.display_source_path("priority_network"),
                         "experiment/tables/priority_network_edges.csv")
        for key in compose.COMPARISON_CAPTIONS:
            self.assertEqual(manuscript.display_source_path(key),f"experiment/tables/{key}.csv")

    def test_registry_caption_roundtrip_including_shared_source_files(self):
        for row in compose.records("experiment/display_sources.csv"):
            key=row["key"]
            caption=manuscript.display_caption("Comparison [24].",key)
            label="Figure" if row["kind"]=="FIG" else "Table"
            self.assertIn("(Source: experiment/",caption)
            self.assertEqual(manuscript.display_key(f"{label} 1. {caption}"),key)
            self.assertEqual(manuscript.display_key(caption,row["kind"]),key)

    def test_companions_offered_to_author_and_traceable(self):
        main=compose.packet("complete")
        traces=compose.records("experiment/display_sources.csv")
        self.assertIn("connected paragraph",main)
        self.assertIn("contrast-wide BH q < .05, tested",main)
        self.assertIn("503 adverse-event entries",main)
        self.assertEqual(len(partial.REQUIRED),5)
        for key,ids in compose.COMPANION_CAPTIONS.items():
            self.assertNotIn(key,partial.REQUIRED)
            self.assertIn("FIG "+key+" "+" ".join(f"[{i}]" for i in ids),main)
            row,=[r for r in traces if r["key"]==key]
            self.assertEqual(row["rendered_png_sha256"],compose.charts()[key]["sha256"])
            self.assertTrue((compose.ROOT / row["generator"]).is_file())
            self.assertEqual(partial.display_errors([[["FIG",key,"Comparison "+" ".join(f"[{i}]" for i in ids)+"."]]]),{})
        self.assertTrue(partial.display_errors([[["FIG","priority_sensitivity","Both panels [30]."]]]))

    def test_author_numbers_match_every_matrix_cell(self):
        panel=next(v for k,v in priority.facts().items() if k.startswith("priority_geo "))
        matrix=geo_counts()
        self.assertEqual(len(matrix),30)
        for (study,contrast,a,b),row in matrix.iterrows():
            self.assertEqual(panel[study+" "+contrast][a+" + "+b],[row.nominal,row.bh,row.tested])
        self.assertEqual(matrix.groupby(["chemical_a","chemical_b"]).bh.sum().reindex(PAIRS).tolist(),[0,2,0])

    def test_boundaries_and_identity(self):
        p=("P","Measured observations [32].")
        q=("P","Their interpretation [32].")
        wrap=[("TITLE","Study"),p,q,("FIG","priority_geo","Contrasts [32]."),p,("H","Next"),
              q,("P","First [32]. Second [32]."),("P","Survey [33].")]
        merged=manuscript.connected_events(wrap)
        self.assertEqual(merged,[wrap[0],("P",p[1]+" "+q[1]),*wrap[3:]])
        self.assertEqual(" ".join(x[1] for x in wrap if x[0]=="P"),
                         " ".join(x[1] for x in merged if x[0]=="P"))
        self.assertEqual(manuscript.connected_events(merged),merged)

    def test_specific_units_and_claim_citations(self):
        bad=["The row does not resolve inhibition versus substrate activity.",
             "Ilombe counted 3 of 503 headache events [16].",
             "The clinical records lacked joint exposure [27] [32] [33] [34]."]
        for s in bad:
            self.assertTrue(evidence_gate.block_errors(s),s)
        for s in ["The row does not resolve inhibition versus substrate activity [28].",
                  "Ilombe counted 3 headache entries among 503 adverse-event entries [16].",
                  "These clinical records did not measure joint exposure to the selected pair [20]."]:
            self.assertFalse(evidence_gate.block_errors(s),s)
        self.assertTrue(evidence_gate.advice("Solid navy records and calculated intersections."))
        self.assertFalse(evidence_gate.advice("Solid navy records and teal computed intersections."))
        self.assertTrue(evidence_gate.advice("Of these, 28 are unevaluable [23]."))
        self.assertFalse(evidence_gate.advice("Of these, 28 are unevaluable [26]."))
        self.assertTrue(evidence_gate.advice("The clinical records do not identify a named mixture [16]."))

    def test_omission_and_sentence_runs_are_advice(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"test.docx"
            doc=Document()
            for t in ("A result.","A comparison.","An implication."):
                doc.add_paragraph().add_run(t).font.size=Pt(11)
            doc.add_paragraph("References")
            doc.save(f)
            findings=editorial_audit.audit(f)
            detail=findings["paragraph_and_display_advice"]
            self.assertEqual(detail["single_sentence_paragraphs"],3)
            self.assertEqual(detail["consecutive_single_sentence_runs"],[[0,1,2]])
            self.assertEqual(len(detail["companion_figures_absent"]),3)
            self.assertEqual(findings["release_blockers"],[])


if __name__=="__main__":
    unittest.main()
