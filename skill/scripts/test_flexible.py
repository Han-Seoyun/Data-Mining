"""Offline tests only. Never contact Solar or create a DOCX."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import compose
import manuscript

class TestFlexible(unittest.TestCase):
    def test_max_required(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for value in [None, "high"]:
                (folder/"audit.json").write_text(json.dumps(dict(provider="upstage",model="solar-mini-4-5",outcome="succeeded",variant=value)))
                with self.assertRaises(ValueError):
                    compose.verify(folder,"plan")

    def test_free_structure(self):
        for n in [1, 11]:
            plan=dict(title="Title", short="Header", overview=["Introduction"], 
                      sections=[dict(heading=f"Question {i}", focus="Compare evidence") for i in range(n)],
                      references="References", labels={"1":"Source"})
            section=[["P", "Evidence [1]. "*1001],["P","Second paragraph."],["P","Third."],["P","Fourth."],["P","Fifth."]]
            compose.parse(json.dumps(plan),"plan")
            compose.parse(json.dumps(section),"section-1")
            lines=manuscript.blocks(plan,[section]*n)
            self.assertEqual(sum(x[0]=="P" for x in lines),1+5*n)
            self.assertEqual(sum(x[0]=="H" for x in lines),n+2)  # Summary and References
            self.assertEqual(lines[2], ("H","Summary"))
            self.assertFalse(any(x[0] in ("FIG","TABLE") for x in lines))

    def test_visual_choices(self):
        for key in compose.tables():
            compose.parse(json.dumps([["TABLE",key,"Caption"],["P","Interpretation."]]),"section-1")
        for key in compose.charts():
            compose.parse(json.dumps([["FIG",key,"Caption"],["P","Interpretation."]]),"section-1")
        with self.assertRaises(ValueError):
            compose.parse('[["FIG","not-in-the-data","Caption"]]','section-1')

    def test_no_length_instructions(self):
        prompt=compose.packet("plan")
        self.assertNotRegex(prompt, r"(?i)\b(?:\d+|one|two|three|four|five|seven) (?:short )?(?:words?|sentences?|paragraphs?|sections?|topics|charts)\b")
        self.assertIn("20",prompt)
        self.assertIn("11 pt",prompt)

if __name__=="__main__":unittest.main()
