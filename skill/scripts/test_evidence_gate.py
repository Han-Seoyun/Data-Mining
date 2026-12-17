"""Adversarial local fixtures. No provider calls or generated report."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import compose
import evidence_gate as gate
import pipeline
from test_retry_feedback import response

CLOSE = "PBO + prallethrin leads the full common-node screen [26]. PBO + pyrethrins: surveillance priority [23] [2]. Human synergy remains unresolved."
PLAN = dict(title="Test",short="Test",overview=["Study."],references="References",
            sections=[dict(heading="Test",focus="Results")])

def course_blocks():
    return [["TABLE","db_questions","Database questions [24]."],
            ["TABLE","analysis_corrections","Corrections [24] [28]."],
            ["TABLE","node_sensitivity","Sensitivity [26]."],
            ["FIG","priority_network","Edges [26]."]]


class EvidenceTests(unittest.TestCase):
    def test_mismatches(self):
        for bad in [
            "South India: 379 patients [16].", "Bed nets [20].",
            "The bed-net trial included neither arm with PBO and PBO was absent [16].",
            "This co-occurrence survives a one-sided hypergeometric test (p=0.0001984, BH q=0.125) [23].",
            "The inventory had BH q=0.0125 [23].",
            "PBO via AKT1 for schizophrenia [27].",
            "NR3C1 removal reduced terms from 12 to 9 [27].",
            "GSE53987 in temporal cortex [32].",
            "Hippocampal REV3L q=0.031 [32].",
            "3-PBA interaction coefficient of -0.0273 [33].",
            "A binary detection model [33].",
            "This confirms human synergy [23].",
            "The reference arm yielded 0/35 cases [16].",
            "The study demonstrates psychiatric causation [27].",
        ]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError) as error:
                    gate.validate_texts([bad])
                self.assertTrue(compose.valid_retry_prompt(compose.retry_prompt("base",error.exception),"base"))
    def test_valid_and_missing(self):
        items=course_blocks()+[["P",v[3]+"."] for v in gate.ANCHORS.values()]+[["P",CLOSE]]
        with TemporaryDirectory() as tmp:
            gate.review_manuscript(Path(tmp),PLAN,[items])
            self.assertTrue(Path(tmp,"evidence-review.json").exists())
            with self.assertRaisesRegex(ValueError,"Missing required evidence"):
                gate.review_manuscript(Path(tmp),PLAN,[[items[-1]]])
    def test_decision_must_keep_scope_and_citations(self):
        gate.validate_decision([["P",CLOSE]])
        for bad in [CLOSE.replace("pyrethrins","prallethrin"),CLOSE.replace("unresolved","confirmed"),
                    CLOSE.replace("[23]","[31]"),CLOSE.replace("priority","not a priority"),
                    CLOSE.replace("unresolved","not unresolved")]:
            with self.assertRaises(ValueError):gate.validate_decision([["P",bad]])

    def test_mental_anchor_accepts_a_natural_explanatory_clause(self):
        plan=dict(PLAN,overview=[
            "The expanded projection lists 12 disease labels, but only 9 are reached "
            "through a shared gene; omitting NR3C1 leaves 3 common-gene terms [27]."
        ])
        blocks=course_blocks()+[["P",v[3]+"."] for v in gate.ANCHORS.values()
                                if v is not gate.ANCHORS["mental terms"]]+[["P",CLOSE]]
        self.assertNotIn("mental terms",gate.missing_anchors(plan,[blocks]))

    def test_clinpgx_inventory_label_is_not_a_result_claim(self):
        inventory=("The database question table includes ClinPGx name and variant lookup [24].")
        result=("ClinPGx exact-name queries missed PBO and prallethrin.")
        self.assertEqual(gate.issues(inventory),[])
        self.assertTrue(any("[34]" in issue for issue in gate.issues(result)))

    def test_one_missing_source_message_per_sentence(self):
        text=("The Detected interaction estimate is 0.059 with CI -0.095 to 0.213 "
              "among N=1,448 participants.")
        messages=[issue for issue in gate.issues(text) if "[33]" in issue]
        self.assertEqual(len(messages),1)

    def test_solar_preflight_requires_short_prose_displays_and_local_citations(self):
        self.assertIn("short paragraphs",gate.GUIDE)
        for key in ("priority_ranks","priority_network","priority_human",
                    "db_questions","analysis_corrections"):
            self.assertIn(key,gate.GUIDE)
        self.assertIn("citation preflight",gate.FINAL)
        self.assertIn("9 to 3 [27]",gate.FINAL)
    def test_overview_caption_and_retry(self):
        with self.assertRaises(ValueError):
            compose.parse(json.dumps(dict(PLAN,overview=["South India cohort [16]."])),"plan")
        with self.assertRaises(ValueError):
            compose.parse(json.dumps([["TABLE","markers","Binary detection model [33]."],["P","Test."]]),"section-1")
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            calls=[]
            def invoke(folder,name,prompt):
                calls.append(prompt)
                result=CLOSE if len(calls)>1 else "Missing decision [23]."
                response(folder,prompt,json.dumps([["P",result]]),"mock"+str(len(calls)))
            prompt=compose.packet("section-1",PLAN)
            for _ in range(2):
                compose.ensure_authored(job,"section-1",prompt,invoke=invoke)
            self.assertEqual(len(calls),2)
            self.assertIn("RETRY VALIDATION FEEDBACK",calls[-1])
    def test_style_only_costs_no_calls(self):
        with TemporaryDirectory() as tmp, patch.object(pipeline,"content_review",return_value={"section-1":[{"ambiguous_terms":["signal"]}]}), patch("refine.revise") as revise:
            pipeline.recover_content(Path(tmp),PLAN)
            revise.assert_not_called()
    def test_publication_fails_closed(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            pending=job/"pending.docx"
            pending.write_bytes(b"fixture")
            digest=compose.sha(pending)
            for name,record in {"render":{"sha256":digest},"evidence-review":{"status":"passed_rules","render_sha256":digest},
                               "pagination":{"pages":[1],"sha256":digest},
                               "editorial-review":{"release_blockers":[],"sha256":digest}}.items():
                (job/(name+".json")).write_text(json.dumps(record))
            pending.write_bytes(b"changed")
            with self.assertRaises(ValueError):pipeline.publish(job)
            self.assertFalse((job/"report.docx").exists())
            pending.write_bytes(b"fixture")
            pipeline.publish(job)
            self.assertEqual((job/"report.docx").read_bytes(),b"fixture")

    def test_verified_sessions_assemble_without_external_review(self):
        import manuscript
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            response(job/"plan",compose.packet("plan"),json.dumps(PLAN),"mock-plan")
            items=course_blocks()+[["P",v[3]+"."] for v in gate.ANCHORS.values()]+[["P",CLOSE]]
            response(job/"section-1",compose.packet("section-1",PLAN),json.dumps(items),"mock-section")
            with patch("refine.revise") as revise:
                pipeline.recover_content(job,PLAN)
                revise.assert_not_called()
            lines=manuscript.assemble(job)
            self.assertIn(("P",CLOSE),lines)
            self.assertTrue(any(line[0]=="REF" and "joint_markers.csv" in line[1] for line in lines))
            self.assertTrue((job/"evidence-review.json").exists())
