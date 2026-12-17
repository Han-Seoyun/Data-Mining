import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import compose, harness, pipeline, scratch


class PortableRuntime(unittest.TestCase):
    def test_low_space_relocates_children_and_excludes_inputs(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ), patch.object(tempfile,"tempdir",d):
            base=Path(d).resolve()
            good=base/"ok"
            good.mkdir()
            with patch.object(scratch,"candidates",return_value=[compose.ROOT/"skill",base,good]), \
                 patch.object(scratch,"free_bytes",side_effect=lambda p: 1 if p==base else 100):
                self.assertEqual(scratch.configure(10),good)
                for key in ("TMPDIR","TEMP","TMP"):
                    self.assertEqual(Path(os.environ[key]),good)
                self.assertEqual(Path(tempfile.gettempdir()),good)
                with self.assertRaisesRegex(OSError,"space"):
                    scratch.configure(110)

    def test_readiness_is_not_approval(self):
        ready=harness.check()
        self.assertTrue(ready["analysis_ready"])
        self.assertEqual(ready["report_status"],"not_evaluated")
        self.assertIn("solar_authorship",ready["post_generation_checks"])
        with patch("pipeline.check_frozen_sources",side_effect=ValueError("altered")):
            with self.assertRaisesRegex(ValueError,"altered"):
                harness.check()

    def test_both_author_modes_have_unambiguous_display_types(self):
        for mode in ("complete","patch"):
            packet=compose.packet(mode)
            self.assertIn("TABLE db_questions",packet)
            self.assertIn("FIG priority_ranks",packet)
            self.assertEqual(packet.count(compose.author_instructions()),1)
        with patch("pipeline.packet",side_effect=lambda key:compose.packet(key).replace("FIG priority_ranks","FIG missing")):
            with self.assertRaises(ValueError):
                pipeline.check_author_inputs()

    def test_repeated_citations_are_located_separately(self):
        import evidence_gate, partial, json
        text = "AOP 442 opens the chain. AOP 442 has a source [29]. AOP 442 is class-level evidence."
        plan = dict(title="Title",short="Title",overview=[],sections=[dict(heading="Results")])
        sections = [[["P",text]]]
        spec = {"s0.b0":evidence_gate.block_errors(text)}
        details = json.loads(partial.prompt(plan,sections,spec).splitlines()[-1])
        locations = details["citation_locations"]["s0.b0"]
        self.assertEqual([row["sentence"] for row in locations], [1,3])
        self.assertTrue(all(row["source"] == 29 for row in locations))
        self.assertIn("class-level", locations[-1]["text"])
        self.assertTrue(evidence_gate.block_errors(text.replace("chain.", "chain [29].")))
