"""Only simulated transport and in-memory manuscript fragments. No Word or live requests."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
import compose
import complete_run as flow
from test_complete_run import sample

class Contract(unittest.TestCase):
    def test_author_and_packet(self):
        self.assertEqual(compose.AUTHOR_MODEL,"upstage/solar-mini-4-5#max")
        prompt=compose.packet("complete")
        for token in ("512K","priority_ranks","priority_network","priority_human","[13]","[19]"):
            self.assertIn(token,prompt)
        self.assertNotIn("L4,2026",prompt)
        self.assertNotIn("solar-pro4",prompt.lower())
        self.assertNotIn("Solar Pro 4",prompt)

    def test_heading_and_unknown(self):
        doc=json.loads(sample())
        del doc["references"],doc["short"]
        plan,sections=flow.decode(json.dumps(doc))
        self.assertEqual((plan["references"],plan["short"]),("References","Test"))
        doc["sections"][0]["blocks"].insert(0,["TABLE","literature_evidence","Unsafe [4]."])
        raw=json.dumps(doc)
        with self.assertRaises(ValueError):
            flow.decode(raw)
        plan,sections=flow.decode(raw,recover=True)
        self.assertIn("literature_evidence",str(plan["omitted"]))
        self.assertNotIn("Unsafe",str(sections))
        import partial
        self.assertIn("omit.0",partial.diagnostics(plan,sections))
        self.assertFalse(partial.targets(plan,sections))
        flow.validate(None,plan,sections)

    def test_api(self):
        import solar
        with tempfile.TemporaryDirectory() as temp, patch.dict("os.environ",UPSTAGE_API_KEY="fixture"):
            dest=Path(temp)/"first"
            result=Mock(status_code=200)
            result.json.return_value=dict(id="uid",model="solar-mini-4-5-261203",choices=[
                dict(finish_reason="stop",message=dict(content="ok",reasoning="NEVER SAVE"))])
            post=Mock(return_value=result)
            solar.request(dest,"data",post=post)
            body=post.call_args.kwargs["json"]
            self.assertEqual(body["model"],"solar-mini-4-5")
            self.assertEqual(body["reasoning_effort"],"max")
            self.assertNotIn("context_length",body)
            self.assertEqual(compose.verified_raw(dest,"complete","data"),"ok")
            for f in dest.iterdir():
                self.assertNotIn("NEVER SAVE",compose.read(f))
                self.assertNotIn("fixture",compose.read(f))
            result.json.return_value["model"]="solar-pro-4"
            with self.assertRaises(ValueError):
                solar.request(Path(temp)/"second","data",post=post)

    def test_patch_bounded(self):
        import partial
        from test_evidence_gate import CLOSE
        plan,items=flow.decode(sample("Missing conclusion [23]."))
        spec=partial.targets(plan,items)
        last=f"s0.b{len(items[0])-1}"
        self.assertIn(last,spec)
        new=partial.merge(plan,items,spec,{"replace":{last:CLOSE}})
        self.assertEqual(items[0][:-1],new[1][0][:-1])
        self.assertNotEqual(items[0][-1],new[1][0][-1])
        flow.validate(None,*new)
        for key in ("s0.b0","h0","__proto__"):
            with self.assertRaises(ValueError):
                partial.merge(plan,items,spec,{"replace":{key:"changed"}})

    def test_07_false_alarms_and_contradictions(self):
        import evidence_gate as gate
        from editorial_audit import flags
        for text in [
                "The inventory had a hypergeometric p of 0.0001984 and a BH q of 0.125 [23].",
                "The detected model for 1,448 had a 3-PBA product term of 0.0593 [33].",
                "The intervals include zero, which is not evidence of no interaction [33].",
                "The tenfold count ratio of 1.50 from [11] is distinct from the doubling-scale slope [33].",
                "Horton et al. (2011) reported the cohort [13].",
                "The CTD edge cites PMID 16762269 [27].",
                "BH q=0.125 was not significant [23].",
                "The 7/7 set was tested. BH correction covered 20,848 genes [32].",
                "The common-node analysis preceded STRING assessment [30].",
                "KEGG enrichment used 133 background genes [31]. The pair background gave q=0.0636."]:
            with self.subTest(text=text):
                self.assertFalse(gate.block_errors(text))
                self.assertFalse(flags(text))
                compose.validate_citations(text)
        for text in [
                "The full scenario retains CTD, ChEMBL, EPA, PubChem and STRING.",
                "PBO + prallethrin leads the full screen with 52 nodes [26].",
                "Across all four source conditions, the full common-node leader is PBO + prallethrin [26].",
                "Horton et al. (2018) reported the cohort [13].",
                "These denominators are the within-contrast universes for the GEO contrasts.",
                "Horton [4] and Wolansky [13] agreed.",
                "PMID 123456789 is the study [4].",
                "The 3-PBA interaction estimate was -0.0273 [33]."]:
            with self.subTest(text=text):
                self.assertTrue(gate.block_errors(text))

    def test_omission_and_requested_insertion(self):
        import partial
        body=json.loads(sample())
        blocks=body["sections"][0]["blocks"]
        idx=next(i for i,b in enumerate(blocks) if b[1]=="priority_ranks")
        blocks[idx]=["TABLE","literature_evidence","Unregistered display."]
        plan,sections=flow.decode(json.dumps(body),recover=True)
        spec=partial.targets(plan,sections)
        self.assertEqual(set(spec),{"add.priority_ranks"})
        reply={"insert":{"add.priority_ranks":{
            "before":"s0.b0","caption":"Candidate ranks [26].","text":"Interpretation [26]."}}}
        new=partial.merge(plan,sections,spec,reply)
        self.assertEqual(new[1][0][2:],sections[0])
        flow.validate(None,*new)
        with self.assertRaises(ValueError):
            partial.merge(plan,sections,spec,{"omit":["omit.0"],"insert":{"add.unknown":{}}})

    def test_mandatory_caption_and_signed_outcome(self):
        import partial
        cases=[[["FIG","net5_channel_pathway_sensitivity","Channels [30]."]]]
        self.assertIn("s0.b0",partial.display_errors(cases))
        cases[0][0][2]="Channels and pathways [30] [31]."
        self.assertEqual(partial.display_errors(cases),{})
        import solar
        settings=solar.contract()
        self.assertEqual(settings["context_window"],524288)
        self.assertEqual(settings["reasoning_effort"],"max")
        self.assertFalse(solar.accepts_model("solar-mini-4-5-preview"))
        self.assertEqual([r["cite"] for r in compose.literature_rows()],
                         ["[1]","[3]","[9]","[13]","[10]","[4]","[18]","[19]","[8]"])
