"""Frozen inputs and offline replay for the candidate re-evaluation."""
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
EXP = ROOT/'experiment'
LOCK = EXP/'provenance/priority.json'
SCRIPTS = ['recheck_nodes','priority_assays','priority_string','priority_network','bliss_screen','neuro_comparison','priority_ranks','nhanes_product_modifiers','human_priority','priority_panels','visual_comparisons']
FIGURES = {
    'priority_coverage': ('visual_comparisons','Identifier matches and the scope of human assay evidence',
                          'The first four joins have different denominators. The 547 single-substance SID × AID rows include repeated identifiers.',
                          'pubchem_assay_context_counts join_audit data/pubchem_aop442_neuro_assays.csv'),
    'priority_survey': ('visual_comparisons','Urinary biomarkers and adult PHQ-9 scores',
                        'Full sample n=1,640 with Taylor and BRR intervals. Both detected n=1,448 with Taylor only. Bold marks the product term.',
                        'priority_survey h5_nhanes_validation joint_markers'),
    'priority_ranks': ('priority_ranks','Candidate ranks depend on the screening sources',
                       'Three examples are plotted. Parentheses show ranks among 20 evaluable pairs in A and the same 12 in every scenario in B.',
                       'recheck_node_sensitivity recheck_coverage recheck_hub_impact'),
    'priority_network': ('priority_network','PBO–prallethrin evidence map and curated AOP sequence',
                         'Solid lines are observed, curated or computed evidence; dashed lines are inferred hypotheses. Edge IDs E01–E10 resolve to identifiers, species and conditions in priority_network_edges.csv. The AOP IDs are a curated event sequence. ChEMBL activities 5066653 and 17706609 measure different endpoints.',
                         'priority_network_edges priority_network_summary priority_event_audit data/pubchem_aop442_neuro_assays.csv priority_matched_assays expanded_edges expanded_paths chemical_target_evidence_edges data/aop442_key_event_chain.csv data/chembl_human_target_activities.csv data/pubextra_active_targets.csv data/interaction/P08684.json data/interaction/activity_17706609.json data/interaction/activity_5066653.json'),
    'priority_assays': ('priority_panels','Single-agent assays and the Bliss reference',
                        'AID counts and the rat-cell activity classes use separate denominators. A and B show separate single-agent tests. C illustrates Bliss with hypothetical inputs only [43]. No comparable triplet in the archived 48-pair screen [44].',
                        'priority_assay_sensitivity priority_event_audit priority_bliss_screen priority_bliss_example interaction_literature_review data/interaction/requests.json data/papers48_review.csv data/trials48_pair_screen.csv data/pair_human_review.csv'),
    'priority_interactions': ('priority_panels','Neurotoxicity findings across seven studies',
                              'Different nulls. Human associations, cell-line mixture responses and pair identity are separate comparisons. No Bliss labels transfer.',
                              'priority_interactions priority_bliss_screen recheck_node_sensitivity data/neuro_comparison/study_extract.csv data/neuro_comparison/bayley_table2.json data/neuro_comparison/archive_review.csv data/neuro_comparison/bibliography.json data/neuro_comparison/requests.json'),
    'priority_sensitivity': ('priority_panels','How evidence filters and gene pools change the results',
                             'Separate STRING functional and physical queries. Bold 46/133 is primary; project-background rows are sensitivity analyses.',
                             'priority_string priority_pathway_summary'),
    'priority_geo': ('priority_panels','Psychiatric case–control contrasts in brain and blood',
                     'Tested is candidate-pair coverage; BH families contain all genes in each contrast: 20,848 brain and 16,333 blood. No exposure data.',
                     'priority_human_geo h5_geo_set_results'),
    'priority_human': ('human_priority','Human evidence and potential sources of individual variation',
                       'CTD terms, GEO diagnosis contrasts and NHANES modifiers have distinct units. GEO has no pesticide exposure measurement; every modifier interval crosses zero. PGX01–PGX04 map PBO, CYP3A4, its variant and drug evidence. The dashed prallethrin link is conditional. No pesticide genotype effect is measured.',
                       'priority_human priority_human_geo priority_pgx priority_pgx_edges priority_network_edges data/chembl_human_target_activities.csv data/priority_pgx/pmid21903774.json data/priority_pgx/rs35599367.json data/priority_pgx/piperonyl_butoxide.json data/priority_pgx/prallethrin.json audit_pair_diseases h5_nhanes_modifiers nhanes_product_modifiers data/pair_human_review.csv data/priority_pgx/sources.csv'),
}
OUTPUTS = ['priority_survey'] + ['recheck_'+k for k in 'node_sensitivity hub_impact source_support coverage decision'.split()]
OUTPUTS += ['nhanes_product_modifiers','priority_bliss_screen','priority_bliss_example','priority_interactions']
OUTPUTS += ['priority_'+k for k in 'network_edges network_summary event_audit matched_assays assay_sensitivity pathways pathway_summary human human_geo pgx pgx_edges string string_mapping'.split()]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest():
    inputs = [ROOT/'data'/f for f in (
        'expanded_uniprot ctd_neuro_mental_gene_disease chemical_inventory pubextra_active_targets '
        'chembl_human_target_activities pubchem_aop442_neuro_assays aop442_key_event_chain pair_human_review papers48_review '
        'trials48_pair_screen trials48_shared_studies ctd_human_chemical_gene_interactions human_neurotox_gene_priority pubextra_edges'
    ).replace('  ',' ').split()]
    inputs = [p.with_suffix('.csv') for p in inputs]
    inputs += [ROOT/'data/human/nhanes_2013_adults.csv', ROOT/'data/human/joint/tcpyr.csv']
    inputs += [ROOT/'skill/scripts/collection/collect_interaction.py', EXP/'tables/interaction_literature_review.csv']
    inputs += [ROOT/'skill/scripts/collection/collect_neuro_comparison.py', ROOT/'data/papers48_screen.csv']
    for folder in ['neuro_comparison','interaction','priority_pgx','priority_string','priority_string/resolved','h5','net5']:
        inputs.extend(p for p in sorted((ROOT/'data'/folder).glob('*')) if p.is_file() and not p.name.startswith('.'))
    inputs += [EXP/'tables'/(k+'.csv') for k in (
        'network48 expanded_edges expanded_paths audit5_ranking audit5_literature audit5_screen week14_nodes chemical_target_evidence_edges '
        'audit_pair_diseases audit5_labels audit5_visits h5_nhanes_modifiers h5_geo_set_results '
        'pubchem_assay_context_counts join_audit h5_nhanes_validation joint_markers').split()]
    inputs += [ROOT/'skill/scripts/analysis'/(k+'.py') for k in SCRIPTS+['net5_analyze','h5_analyze','collect_priority_pgx','collect_priority_string']]
    outputs = [EXP/'tables'/(k+'.csv') for k in OUTPUTS]+[EXP/'figures'/(k+'.png') for k in FIGURES]
    return {key:{p.relative_to(ROOT).as_posix():digest(p) for p in paths}
            for key,paths in [('inputs',inputs),('outputs',outputs)]}


def check(replay=False):
    saved = json.loads(LOCK.read_bytes())
    current = manifest()
    for group in saved:
        changed = [k for k in saved[group].keys()|current[group].keys() if saved[group].get(k)!=current[group].get(k)]
        if changed:
            raise ValueError('Priority evidence changed: '+str(changed))
    if not replay:
        return
    from pandas import read_csv, testing
    with tempfile.TemporaryDirectory(prefix='candidate-replay-') as tmp:
        work = Path(tmp)
        for key in saved['inputs']:
            (work/key).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(ROOT/key,work/key)
        (work/'experiment/figures').mkdir()
        for name in SCRIPTS:
            subprocess.run([sys.executable,'-B','-X','utf8','skill/scripts/analysis/'+name+'.py'],
                           check=True,cwd=work,env=dict(os.environ,MPLBACKEND='Agg'))
        for key,expected in saved['outputs'].items():
            if digest(work/key)!=expected:
                if not key.endswith('.csv'):
                    raise ValueError('Chart replay mismatch: '+key)
                testing.assert_frame_equal(read_csv(work/key),read_csv(ROOT/key),rtol=1e-9,atol=1e-12,check_exact=False)
    print('Verified priority tables and figures:',len(saved['outputs']))


def facts():
    def rows(key):
        with (EXP/'tables'/(key+'.csv')).open(encoding='utf-8-sig',newline='') as f:
            return list(csv.DictReader(f))
    lead = ('Piperonyl butoxide','Prallethrin')
    matrix = rows('recheck_node_sensitivity')
    if len(matrix)!=192 or len({(r['a'],r['b'],r['scenario']) for r in matrix})!=192:
        raise ValueError('Expected 48 pairs across four scenarios')
    for scenario,expected in [('all',(20,65,'1/12')),('without_PubChem',(18,50,'1/12')),
                              ('without_EPA',(17,65,'1/12')),('without_EPA_PubChem',(12,0,'5/12'))]:
        pool = [r for r in matrix if r['scenario']==scenario and r['evaluable']=='1']
        r, = [r for r in pool if (r['a'],r['b'])==lead]
        fixed = [p for p in pool if p['fixed12']=='1']
        if len(fixed)!=12 or (len(pool),int(r['combined_nodes']),r['combined_rank_fixed12'])!=expected:
            raise ValueError('Review cohort and lead: '+scenario)
        first, = [x for x in pool if x['combined_rank_available'].startswith('1/')]
        winner = ('Permethrin','Prallethrin') if scenario=='without_EPA_PubChem' else lead
        if (first['a'],first['b'])!=winner or (winner!=lead and first['combined_nodes']!='6'):
            raise ValueError('Unexpected common-node leader')
        for row in pool:
            n=int(row['combined_nodes'])
            if n!=int(row['shared_genes'])+int(row['mental_nodes']):
                raise ValueError('Node count mismatch')
            for group,key in [(pool,'combined_rank_available'),(fixed,'combined_rank_fixed12')]:
                if row in group and row[key]!=f"{1+sum(int(x['combined_nodes'])>n for x in group)}/{len(group)}":
                    raise ValueError('Rank mismatch')
    assay, = [r for r in rows('priority_assay_sensitivity') if (r['a'],r['b'])==lead]
    if [assay[k] for k in ('matched_aids','retained_aids','genes','mental','nodes','nodes_rank')]!=['57','48','31','14','45','1/9']:
        raise ValueError('Check AID sensitivity')
    events = rows('priority_event_audit')
    kept = [r for r in events if not r['excluded']]
    counts = {key:sum(r['status']==key for r in kept)
              for key in ('both active','both inactive','discordant','inconclusive')}
    if (len(events)!=19 or len(kept)!=17 or tuple(counts.values())!=(2,10,5,0)
        or any(r['species']!='Rattus norvegicus' or r['event_id']!='1983' for r in events)):
        raise ValueError('Check rat MEA comparison and non-neural controls')
    cohort = rows('priority_bliss_screen')
    examples = rows('priority_bliss_example')
    if (len(cohort)!=48 or len({(r['a'],r['b']) for r in cohort})!=48
            or any(r['direction']!='not estimable' or r['eligible_triplets']!='0'
                   or any(r[k] for k in ('effect_a','effect_b','joint_effect','expected','delta')) for r in cohort)
            or [float(r['delta']) for r in examples]!=[-.18,0,.17]
            or any(r['scope']!='teaching example only' or float(r['expected'])!=.58 for r in examples)):
        raise ValueError("Recheck method example and actual matched-response eligibility")
    network_edges = rows('priority_network_edges')
    expected_ids = {f'E{i:02d}' for i in range(1,11)}
    styles = {'database-recorded': ('solid','observed-or-curated record'),
              'derived-record': ('solid','computed overlap'),
              'analyst-inferred': ('dashed','inferred hypothesis')}
    if (len(network_edges) != len(expected_ids) or {r['edge_id'] for r in network_edges} != expected_ids or
        any(not r[k].strip() for r in network_edges for k in
            ('record_id','source_identifier','target_identifier','species','condition')) or
        any(styles.get(r['evidence_class']) != (r['line_style'],r['statement_type'])
            for r in network_edges) or
        {r['edge_id'] for r in network_edges if r['line_style']=='dashed'} != {'E08','E10'}):
        raise ValueError('Check network edge IDs, species, conditions and evidence styles')
    string = [r for r in rows('priority_string') if r['screen']=='full']
    if {(r['network'],r['channel_filter']):(r['mapped'],int(r['edges'])) for r in string} != {
        ('functional','combined_700'):('44',120), ('functional','nontext_support'):('44',115),
        ('functional','experimental_support'):('44',68), ('functional','experimental_700'):('44',18),
        ('physical','combined_700'):('44',26)}:
        raise ValueError('Check STRING mapping or evidence filters')
    human=rows('priority_human')
    detail=rows('priority_human_geo')
    geo_panel={}
    for entry in detail:
        contrast=entry['study_id']+' '+entry['contrast']
        key=entry['chemical_a']+' + '+entry['chemical_b']
        metrics=geo_panel.setdefault(contrast,{}).setdefault(key,[0,0,0])
        metrics[0]+=int(float(entry['p_value'])<.05)
        metrics[1]+=int(float(entry['contrast_wide_fdr_bh'])<.05)
        metrics[2]+=1
    for r in human:
        subset=[x for x in detail if all(x[k]==r[k] for k in ('chemical_a','chemical_b'))]
        if (len(subset)!=int(r['geo_contrast_gene_tests']) or
            len({x['gene_symbol'] for x in subset})!=int(r['geo_shared_genes_tested_any']) or
            sum(float(x['contrast_wide_fdr_bh'])<.05 for x in subset)!=int(r['geo_contrast_fdr_lt_0_05'])):
            raise ValueError('Check GEO denominator')
    return {
        'recheck_decision.csv':[
            {**r, 'source': '[23] product co-listings' if r['criterion']=='human_symptom_surveillance'
             else '[26] network ranking'} for r in rows('recheck_decision')],
        'assay figure [28]':[{k:r[k] for k in ('a','b','matched_aids','retained_aids','nodes','nodes_rank')}
                             for r in rows('priority_assay_sensitivity') if r['nodes_rank'] in ('1/9','2/9')],
        'lead assay [28]':'57 same human-target PubChem AIDs, 48 AIDs after filters, 31 genes + 14 terms = 45 nodes, rank 1/9. Separate single-agent records.',
        'lead example [28] [27]':'AID 2283374, CIDs 5794 and 9839306, SLC6A3 Entrez 6531. Separate CTD disease edge to schizophrenia D012559, PMID 16762269.',
        'Bliss eligibility [44]':dict(scope='48 pairs in the archived extracts only. No complete same-endpoint single/single/joint fractional response set. No type assigned.',
            targeted=[{k:r[k] for k in ('a','b','targeted_query','reason','eligible_triplets')} for r in cohort if r['targeted_query']],
            illustration_only_method_43=examples),
        'network edge register [26] [27] [28] [29]':network_edges,
        'lead AOP [29]':dict(scope='PBO + prallethrin only, priority_assays. KE 1983 keyword matches in rat cells only. Separate assay calls, direction unknown. 19 paired AIDs before removing 2 cytotoxicity readouts.',retained=counts),
        'lead STRING [30]':[{k:r[k] for k in ('network','channel_filter','mapped','edges')} for r in string],
        'lead pathway [31]':rows('priority_pathway_summary'),
        'priority_geo [32] counts by contrast and pair [nominal p < .05, contrast-wide BH q < .05, tested]':geo_panel,
        'human [27] [32] [34]':[{k:r[k] for k in ('chemical_a','chemical_b','broad_shared_disorders','strict_shared_disorders','geo_shared_genes_tested_any','geo_shared_genes_with_any_fdr_lt_0_05','geo_contrast_gene_tests','trial_direct_pair_neuro_or_psychiatric')} for r in human],
        'NHANES [33] exploratory differences in the two-marker product coefficient, separate three-test BH family':[
            {k:r[k] for k in ('modifier','n','term','beta','taylor_ci_low_t15','taylor_ci_high_t15','taylor_fdr_bh_3_tests')}
            for r in rows('nhanes_product_modifiers')],
        'PGx [34] and drug study [42]':rows('priority_pgx'),
        'SOURCE experiment/tables/priority_pgx_edges.csv [28] [34] [42]':rows('priority_pgx_edges')
    }
