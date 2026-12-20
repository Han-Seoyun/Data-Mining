"""Offline regression coverage for display selection, claim units and paragraph flow."""
from pathlib import Path
import json
from collections import Counter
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

    def test_curated_menu_matches_the_skill_and_survives_decoding(self):
        import complete_run
        import release_review
        from test_complete_run import sample
        root=compose.ROOT
        route=json.loads(compose.read(root/"skill/references/guidance.json"))["visual_plan"]
        page=compose.read(root/"skill/SKILL.md")
        self.assertEqual(Counter(r["kind"] for r in route.values()),{"FIG":13,"TABLE":4})
        self.assertFalse(set(route)&{"joins","pubchem_assay_human_context","h5_nhanes_validation","joint_markers"})
        doc=json.loads(sample())
        displays=[]
        for key,item in route.items():
            kind=item["kind"]
            line,=[x for x in page.splitlines() if x.startswith("| "+kind+" ["+key+"](")]
            self.assertEqual(compose.cited_numbers(line),set(item["cite"]))
            refs=" ".join(f"[{i}]" for i in item["cite"])
            displays.append([kind,key,"Comparison "+refs+"."])
            if kind=="FIG":
                chart=compose.charts()[key]
                self.assertEqual(compose.sha(root/chart["source"]),chart["sha256"])
        for mode in ("complete","patch"):
            packet=compose.packet(mode)
            for kind,label in (("FIG","Available FIG keys: "),("TABLE","Available TABLE keys and values: ")):
                menu=json.loads(packet.split(label,1)[1].splitlines()[0])
                self.assertEqual(list(menu),[k for k,v in route.items() if v["kind"]==kind])
            self.assertIn("experiment/tables/priority_survey.csv",packet)
            self.assertIn("experiment/tables/audit5_events.csv",packet)
            self.assertIn("experiment/tables/network48.csv",packet)
        blocks=doc["sections"][0]["blocks"]
        prose=[b for b in blocks if b[0]=="P"]
        doc["sections"][0]["blocks"]=displays+prose
        plan,sections=complete_run.decode(json.dumps(doc))
        events=manuscript.blocks(plan,sections,preview=True)
        self.assertEqual([manuscript.display_key(b[-1],b[0]) for b in events
                          if b[0] in ("FIG","TABLE")],list(route))
        core=[b for b in displays if b[1] in partial.REQUIRED]
        self.assertEqual(len(core),5)
        self.assertFalse(any(k.startswith("add.") for k in release_review.targets(plan,[core+prose])))

    def test_merged_charts_retain_samples_and_units(self):
        raw=compose.records("data/pubchem_aop442_neuro_assays.csv")
        counts=Counter((r["human_relevance_class"],r["activity_outcome"]) for r in raw)
        totals=compose.records("experiment/tables/pubchem_assay_context_counts.csv")
        self.assertEqual(counts,{(r["human_relevance_class"],r["activity_outcome"]):int(r["record_count"]) for r in totals})
        self.assertEqual(sum(counts.values()),547)
        self.assertLess(len({(r["sid"],r["aid"]) for r in raw}),547)
        rows=compose.records("experiment/tables/priority_survey.csv")
        self.assertEqual(len(rows),9)
        self.assertEqual(Counter(r["n"] for r in rows),{"1640":6,"1448":3})
        product=[r for r in rows if r["term"]=="3-PBA x TCPy"]
        self.assertEqual([round(float(r["beta"]),4) for r in product],[.0273,.0273,.0593])
        self.assertTrue(all(float(r["low"])<0<float(r["high"]) for r in product))
        self.assertTrue(all(r["n"]=="1640" or r["method"]=="Taylor linearization" for r in rows))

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
            self.assertEqual(set(detail["companion_figures_absent"]),set(compose.COMPANION_CAPTIONS))
            self.assertEqual(findings["release_blockers"],[])


if __name__=="__main__":
    unittest.main()
