"""Course scope, pair-local corrections, survey estimates and review rescue."""
from itertools import combinations
import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import compose
import pair_context
import pipeline
import release_review
import reproduce


class PairScope(unittest.TestCase):
    def test_classroom_crosswalk(self):
        raw = compose.records("data/classroom_occurrences.csv")
        resolution = compose.records("experiment/tables/classroom_mapping.csv")
        index = {(r["case_id"], r["source_slot"]):r for r in raw}
        keys = {(r["case_id"], r["source_slot"]) for r in resolution}
        self.assertEqual(len(index), len(raw))
        self.assertEqual(len(resolution), len(keys))
        self.assertEqual(keys, set(index))
        self.assertEqual(len(index), 178)
        subjects = {r["case_id"] for r in raw}
        self.assertEqual(subjects, {f"C-{i:03}" for i in range(1,112)})
        inventory = compose.records("data/chemical_inventory.csv")
        expected = {(k.strip(), r["chemical_name"], r["cas"]) for r in inventory
                    for k in r["source_case_ids"].split(",")}
        self.assertEqual(len(inventory),36)
        self.assertEqual(expected,{(r["case_id"],r["chemical_name"],r["cas"]) for r in resolution})
        mismatches = [(r["case_id"], r["cas"]) for r in resolution
                      if index[r["case_id"], r["source_slot"]]["source_cas"] != r["cas"]]
        self.assertEqual(mismatches, [("C-044","51-03-6"),("C-058","")])
        pairs = {tuple(sorted(pair)) for case in subjects
                 for pair in combinations([n for k,n,_ in expected if k==case],2)}
        self.assertEqual(len(pairs),48)
        self.assertEqual(pairs, {tuple(sorted((r["chemical_a"],r["chemical_b"])))
                                for r in compose.records("experiment/tables/expanded_pairs.csv")})

    def test_assay_sources_and_solar_inputs(self):
        watch,lead=pair_context.event_evidence().values()
        self.assertEqual(watch["Piperonyl butoxide"]["records"],19)
        self.assertEqual(watch["Piperonyl butoxide"]["active"],4)
        self.assertEqual(watch["Pyrethrins"]["records"],0)
        self.assertIsNone(watch["Pyrethrins"]["active"])
        self.assertEqual(lead["neural readouts"],17)
        self.assertEqual(lead["calls"],{"both active":2,"both inactive":10,"discordant":5})
        for mode in ("complete","patch"):
            packet=compose.packet(mode)
            self.assertIn(pair_context.prompt(),packet)
            self.assertIn("nhanes_product_modifiers.csv",packet)
            self.assertIn("0.378",packet)
            self.assertIn("other routes do not compensate",packet)
            self.assertLess(packet.index("FIG priority_coverage [24] —"),
                            packet.index("TABLE db_questions [24] [28] [29] —"))

    def test_adjacent_interpretation_never_inherits_another_pair(self):
        caption=["FIG","audit5_bridge","PBO + pyrethrins [29]."]
        wrong=["P","This panel does not transfer the prallethrin bridge [29]. "
                  "Event 1983 has 19 shared rat-cell assay IDs [29]."]
        self.assertEqual(list(dict(pair_context.issues([[caption,wrong]]))),["s0.b1"])
        self.assertTrue(list(pair_context.issues([[["P","PBO + pyrethrins had 17 neural readouts [29]."]]])))
        right=["P","PBO has 19 rat records (4 active). Pyrethrins has no records [29]."]
        contrast=["P","PBO + prallethrin had 19 shared rat-cell assay IDs [29]."]
        other=["FIG","priority_assays","Shared assays [29]."]
        self.assertFalse(list(pair_context.issues([[caption,right,contrast,other,wrong],[wrong]])))
        self.assertFalse(list(pair_context.issues([[caption,["P","The 19 shared AIDs do not belong to pyrethrins."]]])))
        self.assertTrue(list(pair_context.issues([[["FIG","audit5_bridge","The 19 rat AIDs were shared."]]])))

    def test_two_populations_and_distinct_modifier_estimands(self):
        for line in ("The full sample has N=1,640 and the both-detected sensitivity has N=1,448 [33].",
                     "The 1,640 adults include 1,448 with both biomarkers detected [33].",
                     "The NHANES female versus male difference in the product coefficient was -0.119 [33]."):
            self.assertFalse(release_review.contradictions(line))
        self.assertTrue(release_review.contradictions("The 1,640 participants had both biomarkers detected [33]."))
        self.assertTrue(release_review.contradictions("The primary model N=1,448 [33]."))
        self.assertTrue(release_review.contradictions("The NHANES product coefficient was -0.119 [33]."))

    def test_review_layout_fallback_and_no_promotion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            draft=root/"review-only-1.docx"
            draft.write_bytes(b"unchanged input")
            folder=root/"complete-1"
            folder.mkdir()
            digest=compose.sha(draft)
            (folder/"pending.docx").write_bytes(draft.read_bytes())
            def save(name,data):
                (folder/name).write_text(json.dumps(data),encoding="utf8")
            save("evidence-review.json",{"status":"needs_correction"})
            save("render.json",{"sha256":digest})
            state={"status":"review_only","drafts":[draft.name],"draft_hashes":{draft.name:digest}}
            (root/"completion.json").write_text(json.dumps(state),encoding="utf8")
            def fit(path):
                pending=path/"pending.docx"
                pending.write_bytes(b"layout only")
                save("render.json",{"sha256":compose.sha(pending),"standard_sha256":digest,
                                    "layout_mode":"compact"})
            with patch("complete_run.load",return_value=({},[])):
                with patch.object(pipeline,"optimize_review",side_effect=RuntimeError("Word unavailable")):
                    self.assertEqual(reproduce.deliver_review(root,root/"review").read_bytes(),draft.read_bytes())
                with patch.object(pipeline,"optimize_review",side_effect=fit):
                    out=reproduce.deliver_review(root,root/"review")
                    self.assertEqual(out.read_bytes(),b"layout only")
            self.assertEqual(compose.sha(draft),digest)
            self.assertEqual(json.loads(compose.read(root/"completion.json"))["status"],"review_only")
            with self.assertRaisesRegex(ValueError,"Missing evidence clearance"):
                pipeline.check_clearance(folder,folder/"pending.docx")
            self.assertFalse((folder/"report.docx").exists())


if __name__ == "__main__":
    unittest.main()
