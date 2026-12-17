"""In-memory regression checks. No DOCX creation, network or model calls."""
import json
import unittest
from unittest.mock import patch
import complete_run as flow
import compose
import manuscript
import reproduce
from test_complete_run import sample


class RecoveryTests(unittest.TestCase):
    def test_heading_and_running_title(self):
        obj=json.loads(sample())
        obj.update(short="Sentence. "*30,references="References\n\n[1] Source title\n[2] Another")
        plan,sections=flow.decode(json.dumps(obj))
        self.assertEqual(plan["references"],"References")
        self.assertEqual(plan["short"],obj["title"])
        lines=flow.validate(None,plan,sections)
        self.assertEqual([l for l in lines if l==("H","References")],[("H","References")])
        self.assertFalse(any("Source title" in str(l) for l in lines))
        self.assertEqual(len([l for l in lines if l[0]=="REF"]),len({l[1] for l in lines if l[0]=="REF"}))

    def test_prose_before_display_retained(self):
        obj=json.loads(sample())
        blocks=[["P","Interpretation [23]."],["TABLE","markers","Comparison [33]."]]
        obj["sections"].insert(0,dict(heading="Results",blocks=blocks))
        plan,sections=flow.decode(json.dumps(obj))
        self.assertEqual(sections[0],blocks)
        flow.validate(None,plan,sections)

    def test_invalid_input_is_not_invented(self):
        with self.assertRaises(ValueError):flow.decode('{"title":')
        obj=json.loads(sample())
        obj["sections"][0]["blocks"].append(["FIG","absent","Test"])
        with self.assertRaises(ValueError):flow.decode(json.dumps(obj))

    def test_review_routing(self):
        with patch.object(reproduce.tempfile,"mkdtemp",return_value="job"), \
             patch.object(reproduce.subprocess,"run") as run, patch("builtins.print"), \
             patch.object(reproduce,"deliver_review",return_value="Review") as review, \
             patch.object(reproduce,"deliver") as publish:
            run.return_value.returncode=1
            self.assertEqual(reproduce.main(["--generate"]),2)
            review.assert_called_once()
            publish.assert_not_called()
            self.assertEqual(reproduce.main([]),1)
            review.assert_called_once()

    def test_correct_scopes(self):
        import evidence_gate as gate
        for bad in ("The South India cohort [16] and bed-net study [20].",
                    "N=1,640 with both urinary 3-PBA and TCPy detected [33].",
                    "The molecular-overlap leader among the studied pairs is different: permethrin + prallethrin has 35 genes in the full expanded screen [26].",
                    "The Product model keeps continuous centered log2 concentrations and their product among 1,448 participants with both markers detected [33].",
                    "R-HSA-211945 is the mapped pathway [26].",
                    "GSE53987 provided nine contrasts with 20,848 genes [6]."):
            with self.subTest(bad=bad):
                self.assertTrue(gate.issues(bad))
        for good in ("The South India cohort [20] and bed-net study [16].",
                     "The Product model used 1,640 participants and the detected subset used 1,448 [33].",
                     "The reduced screen leader is permethrin + prallethrin [26].",
                     "The detected subset used continuous concentrations rather than using a binary detection indicator [33].",
                     "The full screen leader is PBO + prallethrin [26]."):
            with self.subTest(good=good):
                self.assertFalse(gate.issues(good))

    def test_real_repair_routing_without_io(self):
        from pathlib import Path
        from unittest.mock import mock_open
        job=Path("isolated")
        parsed=flow.decode(sample())
        state=dict(status="review_only",drafts=["review-only-1.docx"],
                   draft_hashes={"review-only-1.docx":"expected"},problems=[])
        def read(path):
            if path.name=="completion.json":return json.dumps(state)
            return json.dumps(dict(sha256="expected"))
        with patch.object(Path,"is_file",return_value=True),patch.object(Path,"mkdir"),patch.object(Path,"read_text",side_effect=lambda **kw:json.dumps(state)), \
             patch.object(Path,"open",mock_open(read_data=b"x")) as files, \
             patch.object(flow,"load",return_value=parsed) as load,patch.object(compose,"read",side_effect=read), \
             patch.object(compose,"sha",return_value="expected") as sha:
            result=reproduce.deliver_review(job,Path("out"))
            self.assertTrue(result.name.endswith("_Review.docx"))
            self.assertEqual(files.call_args.args[0],"xb")
            files.reset_mock()
            sha.return_value="changed"
            self.assertIsNone(reproduce.deliver_review(job,Path("out")))
            sha.return_value="expected"
            load.side_effect=ValueError("session")
            self.assertIsNone(reproduce.deliver_review(job,Path("out")))
            load.side_effect=None
            state["problems"]=[dict(attempt=1,stage="integrity")]
            self.assertIsNone(reproduce.deliver_review(job,Path("out")))
            files.assert_not_called()

    def test_excerpt_feedback_covers_multiple_sections(self):
        obj=json.loads(sample())
        obj["sections"].insert(0,dict(heading="Rank",blocks=[["P","The molecular-overlap leader is permethrin + prallethrin [26]."]]))
        obj["sections"].insert(1,dict(heading="Survey",blocks=[["P","Product model n=1,448 [33]."]]))
        with self.assertRaises(ValueError) as exc:
            flow.validate(None,*flow.decode(json.dumps(obj)))
        for key in ["section-1", "section-2", "1,640","46 genes"]:
            self.assertIn(key,str(exc.exception))
