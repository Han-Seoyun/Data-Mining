"""Offline cross-checks for the fixed title, evidence and layout fallbacks."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import complete_run
import compose
import evidence_gate as gate
import generation_record as record
import grounding
import layout_choice
import manuscript
import partial


class ManuscriptContract(unittest.TestCase):
    def test_author_and_patch_packets(self):
        title="Network-Based Prioritization of Insecticide Ingredient Pairs for Potential Neurotoxic Interactions"
        self.assertEqual(compose.REPORT_TITLE,title)
        for mode in ("complete","patch"):
            packet=compose.packet(mode)
            for value in (title,"1,313","3,510","7,880","50 (first)","0 (tied fifth)"):
                self.assertIn(value,packet,msg=mode+" lacks "+value)
        cells=grounding.unit_checks()
        self.assertEqual(cells["J04 [24]"],dict(input_unique_entrez=1313,disease_unique_entrez=3510,
                                                matched_unique_entrez=400, joined_rows=7880))
        self.assertEqual(cells["mapping [26]"],dict(observed=48,evaluable=20,one_side_missing=26,
                         both_sides_missing=2,evaluable_zero_overlap=2))
        scores=cells["PBO + prallethrin, fixed 12 pairs [26]"]
        for name,value in zip(("all","without_PubChem","without_EPA","without_EPA_PubChem"),
                              ((65,1),(50,1),(65,1),(0,5)),strict=True):
            self.assertEqual(scores[name],dict(nodes=value[0],rank=value[1]))

    def test_overview_boundaries_only(self):
        strings=['One ["item"] [23].','Another observation, "quoted" [26].','A final statement.']
        fragment=','.join(json.dumps([v]) for v in strings)
        prefix='{"title":"An alternative title","short":"Pairs","overview":'
        suffix=',"sections":[{"heading":"Decision","blocks":[["P","Original."]]}],"references":"References"}'
        raw=prefix+fragment+suffix
        with self.assertRaises(ValueError):
            complete_run.json_value(raw)
        recovered=complete_run.json_value(raw.replace(']]}]',']}]'),recover=True)
        self.assertEqual(recovered["overview"],strings)
        self.assertEqual(recovered["sections"][0]["blocks"],[["P","Original."]])
        plan,_=complete_run.decode(raw,recover=True)
        self.assertEqual(plan["title"],compose.REPORT_TITLE)
        for broken in (raw[:-8],raw+' trailing',prefix+fragment+',["one","two"]'+suffix,
                       raw.replace(',"sections"',',"overview":[],"sections"'),
                       prefix+fragment+',{"unknown":"extra"}'+suffix):
            with self.assertRaises(ValueError):
                complete_run.json_value(broken,recover=True)

    def test_model_id_from_provider_only(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            model="solar-mini-4-5-261201"
            data=dict(provider="upstage",transport="upstage-chat",variant="max",model=model)
            audit=folder/"audit.json"
            audit.write_text(json.dumps(data),encoding="utf8")
            values=record.entries(record.model_for(folder))
            record.validate(values)
            self.assertIn(model," ".join(values))
            self.assertEqual(len(values),1)
            self.assertIn("이 저장소의 스킬을 읽고 보고서를 작성하라.",values[0])
            self.assertIn("Read the skill in this repository",values[0])
            for change in (dict(provider="other"),dict(model="other"),dict(variant="low")):
                audit.write_text(json.dumps(dict(data,**change)),encoding="utf8")
                self.assertIsNone(record.model_for(folder))
                self.assertNotIn(model," ".join(record.entries(record.model_for(folder))))

    def test_sample_assignments_and_dashes(self):
        self.assertFalse(gate.block_errors(
            "The NHANES 2013-2014 analysis uses 1,640 participants in the Product model and 1,448 "
            "with both biomarkers detected in the Detected sensitivity model [33]."))
        self.assertFalse(gate.block_errors("The NHANES Product model included 1,640 participants "
                                           "and 1,448 with both biomarkers detected [33]."))
        for line in ("The Product model had 1,448 participants [33].",
                     "The 1,640 participants had both biomarkers detected [33].",
                     "The disease–gene side contained 400 distinct IDs [24]."):
            self.assertTrue(gate.block_errors(line),line)
        self.assertFalse(gate.block_errors("The disease–gene side contained 3,510 IDs and 400 matched [24]."))

    def test_subjects_of_exhibits(self):
        for key,good,bad in (("assay_comparison","Nine evaluable human-target assay pairs [28].",
                              "Nine PBO/prallethrin-related pairs [28]."),
                            ("priority_human","CTD, GEO and survey associations [27] [32] [33] [34].",
                             "ClinPGx and survey associations [27] [32] [33] [34].")):
            kind="TABLE" if key=="assay_comparison" else "FIG"
            self.assertFalse(partial.display_errors([[[kind,key,good]]]))
            self.assertIn("s0.b0",partial.display_errors([[[kind,key,bad]]]))

    def test_long_paragraphs_are_split_only_at_analysis_changes(self):
        text="CTD estimates [27]. "*29+"NHANES estimates [33]. "*22+"ClinPGx results [42]. "*16
        events=[("H","Clinical"),("P",text),("H","Decision"),("P",text),("H","References")]
        result=manuscript.topic_paragraphs(events)
        self.assertEqual([e[0] for e in result],["H","P","P","P","H","P","H"])
        self.assertEqual(" ".join(e[1] for e in result[1:4]),text)
        self.assertEqual(result[-3:],events[-3:])


class LayoutSelection(unittest.TestCase):
    def fixture(self,folder,content,gap,number=3):
        file=folder/"pending.docx"
        file.write_bytes(content)  # Digest sentinels, not Word files.
        data=dict(sha256=compose.sha(file),pages=list(range(number)),
                  layout_advice=[{"kind":"bottom_whitespace"}] if gap>45 else [],
                  page_metrics=[dict(bottom_whitespace_mm=gap) for _ in range(number)])
        for name in ("pagination.json","render.json"):
            (folder/name).write_text(json.dumps(data),encoding="utf8")
        return data

    def test_choose_once_and_preserve_original_when_unavailable(self):
        for gap,pages,chosen in ((20,3,True),(99,3,False),(20,4,False),(None,3,False)):
            with self.subTest(gap=gap,pages=pages), TemporaryDirectory() as tmp:
                job=Path(tmp)
                initial=self.fixture(job,b"original",65)
                def compare(_,folder,*args):
                    if gap is None:
                        raise RuntimeError("No second layout")
                    return self.fixture(folder,b"alternate",gap,pages)
                with patch.object(layout_choice,"_compare",side_effect=compare) as trial:
                    for _ in range(2):
                        layout_choice.inspect_with_fallback(job,lambda _:None,lambda *_:None)
                    self.assertEqual(trial.call_count,1)
                self.assertEqual((job/"pending.docx").read_bytes(),b"alternate" if chosen else b"original")
                meta=json.loads(compose.read(job/"render.json"))
                self.assertEqual(meta["sha256"],compose.sha(job/"pending.docx"))
                if chosen:
                    self.assertEqual(meta["standard_sha256"],initial["sha256"])

    def test_failed_alternative_cannot_hide_real_page_overflow(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            self.fixture(job,b"original",20,21)
            def overflow(_):
                raise RuntimeError("Report exceeds the 20-page maximum")
            with patch.object(layout_choice,"_compare",side_effect=ValueError("invalid")):
                with self.assertRaisesRegex(RuntimeError,"20-page maximum"):
                    layout_choice.inspect_with_fallback(job,overflow,lambda *_:None)
            self.assertEqual((job/"pending.docx").read_bytes(),b"original")
