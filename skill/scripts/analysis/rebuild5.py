"""Frozen analysis validation. No network, model, DOCX or changes to frozen outputs in check mode."""
import argparse,csv,hashlib,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
from PIL import Image
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[3]
P=ROOT/'experiment/provenance'
scripts=['audit5.py','charts5.py','net5_analyze.py','h5_analyze.py']
def inputs():
    yield ROOT/'data/classroom_occurrences.csv'
    yield ROOT/'experiment/tables/classroom_mapping.csv'
    for folder in ['review5','detail5','net5','h5']:
        for p in sorted((ROOT/'data'/folder).rglob('*')):
            if p.is_file():yield p
    for path in ('chemical_inventory.csv source_register.csv papers48_screen.csv human_trials.csv human/clinpgx_lookup.csv human/reaction_studies.csv epaextra_edges.csv chembl_human_target_activities.csv pubchem_aop442_neuro_assays.csv aop442_key_event_chain.csv ctd_human_chemical_gene_interactions.csv human/nhanes_2013_adults.csv human/joint/tcpyr.csv human/psych_studies.csv').split():
        yield ROOT/'data'/path
    for key in 'joint_links joint_assay joint_pathways candidate_assessment network48 expanded_pairs expanded_edges expanded_paths audit_mental_unique_links joint_markers'.split():
        yield ROOT/'experiment/tables'/(key+'.csv')
    for file in scripts:yield ROOT/'skill/scripts/analysis'/file
    yield ROOT/'skill/scripts/collection/papers48.py'
    yield ROOT/'experiment/solar5.md'
    for file in ('guidance.json','sections.json'):
        yield ROOT/'skill/references'/file
def outputs(root):
    for folder,suffix in [('tables','csv'),('figures','png')]:
        for group in ('audit5','net5','h5'):
            yield from sorted((root/'experiment'/folder).glob(group+'_*.'+suffix))
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def manifest():
    return {p.relative_to(ROOT).as_posix():digest(p) for p in [*inputs(),*outputs(ROOT),P/'charts5.json']}
def identical(a,b):
    if digest(a)==digest(b):return True
    if a.suffix!='.csv':return False
    # Floating-point output can differ in final digits with different BLAS libraries.
    pd.testing.assert_frame_equal(pd.read_csv(a),pd.read_csv(b),check_exact=False,rtol=1e-9,atol=1e-12)
    return True
def check():
    expected=json.loads((P/'freeze5.json').read_bytes())
    current=manifest()
    diff=[k for k in set(current)|set(expected) if current.get(k)!=expected.get(k)]
    if diff:raise ValueError('Snapshot changed. Review before updating: '+str(diff))
    with tempfile.TemporaryDirectory(prefix='mining-replay-') as tmp:
        w=Path(tmp)
        for p in inputs():
            dest=w/p.relative_to(ROOT)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(p,dest)
        (w/'experiment/figures').mkdir()
        env=dict(os.environ,MPLBACKEND='Agg',MPLCONFIGDIR=str(w/'mpl'),PYTHONHASHSEED='41')
        for name in scripts:
            subprocess.run([sys.executable,'-B','-X','utf8','skill/scripts/analysis/'+name]+(['--check'] if name.startswith('net') else []),
                           cwd=w,env=env,check=True)
        names={p.relative_to(w) for p in outputs(w)}
        if names!={p.relative_to(ROOT) for p in outputs(ROOT)}:raise ValueError('Output inventory differs')
        for rel in sorted(names):
            if not identical(ROOT/rel,w/rel):raise ValueError('Replay differs: '+str(rel))
            if rel.suffix=='.png':
                with Image.open(w/rel) as im: im.verify()
        print('Frozen files:',len(current),'Offline matches:',len(names),'including',sum(x.suffix=='.png' for x in names),'figures')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check',action='store_true')
    group.add_argument('--freeze',action='store_true',help='Developer only, after reviewing changed data and figures')
    if parser.parse_args().check: check()
    else:
        cfg=json.loads((P/'charts5.json').read_bytes())
        for key,v in cfg.items():
            v['sha256']=digest(ROOT/v['source'])
        (P/'charts5.json').write_text(json.dumps(cfg,indent=2)+'\n',encoding='utf8')
        (P/'freeze5.json').write_text(json.dumps(manifest(),indent=2)+'\n',encoding='utf8')
