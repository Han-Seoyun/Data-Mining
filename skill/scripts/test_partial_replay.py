"""Synthetic recovery regressions. No model, network, or Word call."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import complete_run as flow
import compose
import partial
from unittest.mock import Mock
from test_complete_run import inspected, mock_provider, sample
from test_retry_feedback import response


class PartialReplayTests(unittest.TestCase):
    def test_single_premature_replace_brace_is_recovered(self):
        plan,sections=flow.decode(sample("Invalid decision [23]."))
        spec={"s0.b6":["fix"],"s0.b7":["fix"]}
        malformed=(
            '{"replace":{"s0.b6":"Corrected first paragraph [23]."},'
            '"s0.b7":"Corrected second paragraph [23]."},'
            '"insert":{},"omit":[]}'
        )
        patch=partial.decode_patch(malformed,plan,sections,spec)
        self.assertEqual(set(patch["replace"]),set(spec))
        merged_plan,merged_sections=partial.merge(plan,sections,spec,patch)
        self.assertEqual(merged_sections[0][6][1],"Corrected first paragraph [23].")
        self.assertEqual(merged_sections[0][7][1],"Corrected second paragraph [23].")

    def test_patch_recovery_still_requires_exact_requested_addresses(self):
        plan,sections=flow.decode(sample("Invalid decision [23]."))
        spec={"s0.b6":["fix"],"s0.b7":["fix"]}
        malformed=(
            '{"replace":{"s0.b6":"Corrected first paragraph [23]."},'
            '"unrequested":"Unsupported text [23]."},"insert":{},"omit":[]}'
        )
        with self.assertRaisesRegex(ValueError,"unrecoverable"):
            partial.decode_patch(malformed,plan,sections,spec)

    def test_patch_must_address_every_requested_field(self):
        plan,sections=flow.decode(sample("Invalid decision [23]."))
        spec=partial.targets(plan,sections)
        self.assertTrue(spec)
        with self.assertRaisesRegex(ValueError,"Incomplete"):
            partial.merge(plan,sections,spec,{"replace":{}})

    def test_required_caption_rejects_unrelated_source(self):
        errors=partial.display_errors([[['FIG','priority_ranks','Ranks [33].']]])
        self.assertIn('s0.b0',errors)
        self.assertIn('[26] [27]',errors['s0.b0'][0])
        self.assertEqual(partial.display_errors([[['FIG','priority_ranks','Ranks [26].']]]),{})

    def test_corrupt_first_record_recovers_with_fresh_verified_manuscript(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            (job/"charts").mkdir()
            for key in ("priority_network","priority_ranks","priority_human"):
                source=compose.ROOT/f"experiment/figures/{key}.png"
                (job/f"charts/{key}.png").write_bytes(source.read_bytes())
            first=job/"complete-1"
            first.mkdir()
            (first/"audit.json").write_text("{broken",encoding="utf8")
            invoke=mock_provider(sample())
            flow.run_complete(job,"write",2,invoke=invoke,inspect_fn=inspected)
            self.assertEqual(invoke.call_count,1)
            self.assertTrue((job/"report.docx").is_file())
            state=json.loads((job/"completion.json").read_text(encoding="utf8"))
            self.assertEqual((state["status"],state["attempt"]),("passed",2))
            provenance=json.loads((job/"complete-2/provenance.json").read_text(encoding="utf8"))
            self.assertEqual(len(provenance["complete"]),1)
            self.assertEqual(provenance["complete"][0]["session"],"complete-2")

    def test_changed_prompt_blocks_new_call_and_replay_stays_offline(self):
        for mode in ("write","replay"):
            with self.subTest(mode=mode), TemporaryDirectory() as tmp:
                job=Path(tmp)
                first=job/"complete-1"
                response(first,"outdated prompt",sample(),"stale")
                invoke=Mock(side_effect=AssertionError("must remain offline"))
                with self.assertRaises(RuntimeError):
                    flow.run_complete(job,mode,2,invoke=invoke)
                invoke.assert_not_called()


if __name__=="__main__":
    unittest.main()
