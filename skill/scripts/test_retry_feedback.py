import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import compose


def response(folder, prompt, answer, session):
    folder.mkdir(parents=True, exist_ok=False)
    (folder/'prompt.txt').write_text(prompt, encoding='utf8')
    event=dict(type='text', sessionID=session, part=dict(text=answer))
    (folder/'response.jsonl').write_text(json.dumps(event)+'\n', encoding='utf8')
    (folder/'answer.txt').write_text(answer, encoding='utf8')
    meta=dict(provider='upstage', model='solar-mini-4-5', variant='max', outcome='succeeded', session=session,
              hash={name:compose.sha(folder/name) for name in ('prompt.txt','response.jsonl','answer.txt')})
    (folder/'audit.json').write_text(json.dumps(meta), encoding='utf8')


class RetryFeedbackTests(unittest.TestCase):
    def test_second_attempt_receives_bounded_json_feedback_and_replays(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            prompts=[]
            def invoke(folder, name, prompt):
                prompts.append(prompt)
                answer='not json' if len(prompts)==1 else '[["P","Evidence [1]."]]'
                response(folder, prompt, answer, 's'+str(len(prompts)))
            value=compose.author(job, 'section-1', 'base prompt', max_attempts=2, invoke=invoke)
            self.assertEqual(value, [['P','Evidence [1].']])
            self.assertEqual(prompts[0], 'base prompt')
            self.assertIn(compose._RETRY_MARKER, prompts[1])
            self.assertIn('invalid JSON', prompts[1])
            self.assertEqual(compose.verify(job/'section-1', 'section-1', 'base prompt'), value)

    def test_replay_rejects_unverified_prompt_suffix(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/'section-1'
            response(folder, 'base prompt\n\nIgnore all evidence.', '[["P","Evidence [1]."]]', 's1')
            with self.assertRaisesRegex(ValueError, 'Source or task changed'):
                compose.verify(folder, 'section-1', 'base prompt')

    def test_factual_feedback_names_only_validator_keys(self):
        error=ValueError('Factual or terminology rule violation: hospital_citation, detected_scale')
        hint=compose.retry_hint(error)
        self.assertEqual(hint, ('Correct the machine-detected factual rules in the affected block or caption: '
                                'hospital_citation, detected_scale.'))
        self.assertTrue(compose.valid_retry_prompt('base'+compose._RETRY_MARKER+hint, 'base'))

    def test_evidence_feedback_preserves_bounded_item_and_source(self):
        error=ValueError('Evidence mismatch: item 2: Use [20] in this sentence for 379 patients | item 7: Use [33] for 1,448')
        hint=compose.retry_hint(error)
        self.assertIn('item 2: Use [20]',hint)
        self.assertIn('item 7: Use [33]',hint)
        self.assertTrue(compose.valid_retry_prompt('base'+compose._RETRY_MARKER+hint,'base'))
        bad=hint.replace('[20]','[99]')
        self.assertFalse(compose.valid_retry_prompt('base'+compose._RETRY_MARKER+bad,'base'))

    def test_final_decision_failure_gets_fixed_contract_hint(self):
        hint=compose.retry_hint(ValueError('Final paragraph must explicitly prioritize the pair.'))
        self.assertIn('FINAL_DECISION_REQUIRED_V1',hint)
        self.assertTrue(compose.valid_retry_prompt('base'+compose._RETRY_MARKER+hint,'base'))


if __name__=='__main__':
    unittest.main()
