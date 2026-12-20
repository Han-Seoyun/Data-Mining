"""Exercise supplied metadata with synthetic content only."""
from pathlib import Path
import json
import unittest
import complete_run
import compose
import manuscript
import editorial_audit
from test_complete_run import sample

PROMPT = "이 저장소의 스킬을 읽고 보고서를 작성하라. 근거를 추적할 수 없는 결과는 추가하지 마라."

class RecordTests(unittest.TestCase):
    def test_position_and_verbatim_fields(self):
        plan,sections=complete_run.decode(sample())
        first=sections[0][:2]+[["P","Comparison [24]."]]
        plan['sections'].insert(0,dict(heading='Analysis corrections',focus='Analysis corrections'))
        lines=manuscript.blocks(plan,[first,sections[0][2:]])
        record=[t for k,*args in lines if k=="RECORD" for t in args]
        self.assertEqual(len(record),1)
        self.assertEqual(record[0].count(PROMPT),1)
        text=" ".join(record)
        for label in ("Oh-My-Codex","OpenCode CLI","Solar Mini 4.5","MAX","Solar Pro 4","GJC",
                      "GPT Astra 6","GPT Sol 6.1","GPT Luna 6","GPT 6.3 Astra","GPT 6.2 Astra",
                      "GPT 6.1 Terra","solar-mini-4-5"):
            self.assertIn(label,text)
        index=lines.index(("RECORD",text))
        self.assertGreater(index,lines.index(("H","Test")))
        self.assertEqual(lines[index-1][0],"P")
        self.assertEqual(lines[index+1],("H","References"))
        self.assertTrue(editorial_audit.flags("자료 무단 삽입"))
        self.assertEqual(lines,manuscript.blocks(plan,[first,sections[0][2:]],preview=True))

    def test_strict_language_boundary(self):
        import generation_record as record
        self.assertTrue(record.allowed(("RECORD",record.entries()[0])))
        self.assertFalse(record.allowed(("RECORD",PROMPT)))
        for bad in (("P",PROMPT),("RECORD",PROMPT+" 추가"),("RECORD","한국어"),("RECORD",PROMPT,"x")):
            self.assertFalse(record.allowed(bad))
        self.assertFalse(compose.english(PROMPT))
        for mode in ("complete","patch"):
            packet=compose.packet(mode)
            self.assertIn("agent and model record",packet)
            self.assertNotIn(PROMPT,packet)
            self.assertNotIn("GPT Astra",packet)

    def test_tampered_or_missing_record(self):
        import generation_record as record
        entries=record.entries()
        record.validate(entries)
        for wrong in [entries[:-1],entries+entries,entries[:-1]+[PROMPT+" 추가"],[entries[0].replace(PROMPT,"")]]:
            with self.assertRaises(ValueError):
                record.validate(wrong)
