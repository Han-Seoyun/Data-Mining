import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import compose
import editorial_audit
import manuscript
import pipeline


def fake_response(folder,name,prompt,answer,session):
    folder.mkdir(parents=True,exist_ok=False)
    (folder/'prompt.txt').write_text(prompt,encoding='utf8')
    event=dict(type='text',sessionID=session,part=dict(text=answer))
    (folder/'response.jsonl').write_text(json.dumps(event)+'\n',encoding='utf8')
    (folder/'answer.txt').write_text(answer,encoding='utf8')
    meta=dict(provider='upstage',model='solar-mini-4-5',variant='max',outcome='succeeded',session=session,
              hash={name:compose.sha(folder/name) for name in ('prompt.txt','response.jsonl','answer.txt')})
    (folder/'audit.json').write_text(json.dumps(meta),encoding='utf8')


class ReliabilityTests(unittest.TestCase):
    def test_transaction_retries_and_only_publishes_verified_response(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            calls=[]
            def invoke(folder,name,prompt):
                calls.append(folder)
                answer='not json' if len(calls)==1 else '[["P","Evidence [1]."]]'
                fake_response(folder,name,prompt,answer,'session-'+str(len(calls)))
            value=compose.author(job,'section-1','fixed prompt',max_attempts=2,invoke=invoke)
            self.assertEqual(value,[['P','Evidence [1].']])
            self.assertTrue((job/'section-1/audit.json').is_file())
            self.assertTrue((job/'attempts/section-1/1/answer.txt').is_file())
            self.assertFalse((job/'attempts/section-1/2').exists())
            ledger=[json.loads(line) for line in (job/'attempts.jsonl').read_text().splitlines()]
            self.assertEqual([row['status'] for row in ledger],['rejected','accepted'])

    def test_invalid_existing_response_is_quarantined_before_recovery(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            bad=job/'section-1'
            fake_response(bad,'section-1','fixed prompt','bad','old-session')
            def invoke(folder,name,prompt):
                fake_response(folder,name,prompt,'[["P","Evidence [1]."]]','new-session')
            compose.ensure_authored(job,'section-1','fixed prompt',max_attempts=1,invoke=invoke)
            self.assertEqual(json.loads((job/'section-1/audit.json').read_text())['session'],'new-session')
            self.assertTrue((job/'attempts/section-1/1/answer.txt').is_file())

    def test_unknown_citation_is_rejected_and_registry_is_contiguous(self):
        registry=compose.source_registry()
        self.assertEqual(sorted(registry),list(range(1,max(registry)+1)))
        self.assertEqual(max(registry),55)
        with self.assertRaisesRegex(ValueError,'Unknown source citation'):
            compose.parse('[["P","Unsupported [99]."]]','section-1')

    def test_per_source_forbidden_context_blocks_mismatched_citation(self):
        registry={5:dict(id='PMID 18022748',label='Hepatocyte mRNA',forbidden_patterns=['hospital cohort']),
                  20:dict(id='PMC11670549',label='Hospital cohort',forbidden_patterns=[])}
        with patch.object(compose,'source_registry',return_value=registry):
            with self.assertRaisesRegex(ValueError,'Citation context mismatch'):
                compose.validate_citations('A hospital cohort was evaluated [5].')
            compose.validate_citations(['A hospital cohort was evaluated [20].',
                                        'Hepatocyte mRNA was measured [5].'])

    def test_reference_text_is_deterministic_not_model_generated(self):
        plan=dict(title='Title',short='Short',overview=['Overview [1].'],
                  sections=[dict(heading='Finding',focus='Evidence')],references='References',
                  labels={'1':'Solar supplied replacement'})
        lines=manuscript.blocks(plan,[[['P','Result [1].']]])
        reference=[line[1] for line in lines if line[0]=='REF'][0]
        self.assertNotIn('Solar supplied replacement',reference)
        self.assertIn('NPIC',reference)
        self.assertIn('Piperonyl butoxide general fact sheet',reference)

    def test_audit5_replaces_legacy_clinical_extract_in_packet(self):
        prompt=compose.packet('plan')
        self.assertIn('SOURCE experiment/tables/audit5_clinical.csv',prompt)
        self.assertNotIn('SOURCE data/human/reaction_studies.csv',prompt)
        self.assertIn('48-pair recheck',prompt)
        self.assertIn('suppress the unresolved percentage',prompt)

    def test_editorial_signals_separate_blockers_from_style(self):
        review=editorial_audit.review_text('This curated signal does not establish causation. It cannot predict a person.')
        self.assertEqual(review['ambiguous_terms'],['curated','signal'])
        self.assertTrue(review['multiple_negative_sentences'])
        self.assertFalse(review['factual_flags'])
        hard=editorial_audit.review_text('Seven psychiatric-term connections.')
        self.assertIn('wrong_unit',hard['factual_flags'])

    def test_check_preflight_records_versions_without_credentials(self):
        with patch.object(pipeline.importlib.util,'find_spec',return_value=object()), \
             patch.object(pipeline.importlib.metadata,'version',return_value='1.0'):
            result=pipeline.preflight('check')
        self.assertNotIn('api_key',result['runtime_config'])
        self.assertIn('api_key_present',result['runtime_config'])
        self.assertIsNone(result['opencode'])

    def test_recovery_revises_blockers_and_rechecks(self):
        plan=dict(sections=[dict(heading='A',focus='B')])
        issue={'core_corrections':{'add.priority_network':['Missing network figure']}}
        with TemporaryDirectory() as tmp, \
             patch.object(pipeline,'content_review',side_effect=[{'section-1':[issue]},{'section-1':[]}]), \
             patch('refine.revise') as revise:
            result=pipeline.recover_content(Path(tmp),plan)
        revise.assert_called_once()
        self.assertEqual(result,{'section-1':[]})

    def test_unresolved_factual_issue_blocks_release_but_style_remains_reviewable(self):
        plan=dict(sections=[dict(heading='A',focus='B')])
        factual={'core_corrections':{'s0.b0':['Full-screen score reversed']}}
        style={'block':0,'ambiguous_terms':['signal'],'multiple_negative_sentences':True,'duplicate_display':'chart'}
        with TemporaryDirectory() as tmp, patch.object(pipeline,'content_review',return_value={'section-1':[factual]}):
            with self.assertRaisesRegex(ValueError,'Unresolved factual'):
                pipeline.recover_content(Path(tmp),plan,max_passes=0)
        with TemporaryDirectory() as tmp, patch.object(pipeline,'content_review',return_value={'section-1':[style]}):
            self.assertEqual(pipeline.recover_content(Path(tmp),plan,max_passes=0),{'section-1':[style]})


if __name__=='__main__':unittest.main()
