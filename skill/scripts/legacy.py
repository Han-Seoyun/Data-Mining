"""Read-only decoder for the archived MAX run. No authoring or prompt generation."""
from compose import verify, sha, read, here, records
import json

def collect(job,name):
    pins=json.loads(read(here.parent/'references/legacy-audits.json'))
    doc={}
    logs=[]
    keys=parts[name][0].split()
    folders=[job/name]+sorted(job.glob('pass-*/'+name))
    expected={k for k in pins if k.split('/')[-1]==name}
    if {p.relative_to(job).as_posix() for p in folders}!=expected:
        raise ValueError('Incomplete historical sessions')
    for folder in folders:
        if sha(folder/'audit.json')!=pins[folder.relative_to(job).as_posix()]:
            raise ValueError('Changed historical record')
        values=verify(folder,name,custom=read(folder/'prompt.txt'),expected=keys if folder==job/name else set(json.loads(read(folder.parent/'brief.json'))[name])-{'key_facts'})
        if not set(values)<=set(keys):raise ValueError('Historical schema mismatch')
        doc.update(values)
        if folder!=job/name:logs.append(json.loads(read(folder/'audit.json')))
    return doc,logs

parts = {
 'sources': ('title short summary heading methods table coverage', 'experiment/tables/join_audit.csv experiment/tables/pubchem_assay_context_counts.csv experiment/coverage_review.md'),
 'choice': ('heading selection caption surveillance counter', 'data/pair_human_review.csv experiment/candidate_review.md'),
 'genes': ('heading assay table pathway geo', 'experiment/tables/joint_assay.csv experiment/tables/joint_links.csv experiment/human_joint.md data/human/joint/tissue.csv'),
 'network': ('heading caption1 restriction caption2 expansion', 'experiment/expanded_review.md experiment/tables/audit_pair_diseases.csv'),
 'variation': ('heading population caption severity adhd development', 'data/human/reaction_studies.csv experiment/tables/human_observations.csv'),
 'survey': ('heading design caption estimate interpretation', 'experiment/tables/joint_markers.csv experiment/tables/survey_estimates.csv experiment/human_joint.md'),
 'end': ('heading finding inference outlook references', 'experiment/human_joint.md data/pair_human_review.csv experiment/expanded_review.md'),
 'refs': ('r1 r2 r3 r4 r5 r6 r7 r8 r9 r10 r11 r12 r13 r14 r15 r16', 'data/pair_human_review.csv')
}
ids=['NPIC','MMWR 49(22)','PMID 19306908','PMID 20019907','PMID 18022748','GSE53987','GSE251778','PMID 35663546','PMID 8132164','PMC2602940','PMID 26017680','PMID 25192380','PMID 21300677','UPHOPM_H','DPQ_H','PMC9893672']

def assemble(job):
    doc={}
    logs={}
    for name in parts:
        folder=job/name
        doc[name],revisions=collect(job,name)
        logs[name]=json.loads(read(folder/'audit.json'))
        logs[name]['revisions']=revisions
    if len({x['session'] for x in logs.values()})!=len(parts):
        raise ValueError('Expected independent section sessions')
    (job/'provenance.json').write_text(json.dumps(logs,indent=2),encoding='utf8')
    a,b,c,d,e,f,g,r=[doc[n] for n in parts]
    lines=[]
    def emit(tag,*data):lines.append((tag,*data))
    def para(v):emit('P',v)
    def section(v):emit('H',v['heading'])
    def figure(key,t):emit('FIG',key,t)
    emit('TITLE',a['title'])
    emit('SHORT',a['short'])
    from article_structure import SUMMARY
    emit('H',SUMMARY)
    para(a['summary'])
    section(a)
    para(a['methods'])
    emit('TABLE',a['table'])
    emit('ROW','Source','Matching key','Matched / input')
    labels=[('CTD chemical–gene','CAS registry number'),('ChEMBL activities','Name + ChEMBL ID'),
            ('PubChem assays','CID or chemical name'),('CTD gene–disease','Entrez Gene ID'),
            ('GEO / Expression Atlas','HGNC symbol'),('g:Profiler pathways','Symbol + pathway ID')]
    rows=records('experiment/tables/join_audit.csv')
    for i,((source,key),row) in enumerate(zip(labels,rows,strict=True),1):
        if row['join_id']!=f'J{i:02d}': raise ValueError('Unexpected join order')
        emit('ROW',source,key,f"{int(row['matched_left_ids']):,} / {int(row['left_unique_ids']):,} "+('chemicals' if i<4 else 'genes'))
    para(a['coverage'])
    section(b)
    para(b['selection'])
    figure('candidate_comparison',b['caption'])
    para(b['surveillance'])
    para(b['counter'])
    section(c)
    para(c['assay'])
    emit('TABLE',c['table'])
    emit('ROW','Gene','PBO sources','Pyrethrins sources')
    for row in records('experiment/tables/joint_links.csv'):
        if row['shared']=='True':
            emit('ROW',row['gene'],row['pbo'].replace('|',', '),row['pyrethrins'].replace('|',', '))
    para(c['pathway'])
    para(c['geo'])
    section(d)
    figure('mental_sensitivity',d['caption1'])
    para(d['restriction'])
    figure('mental_overview',d['caption2'])
    para(d['expansion'])
    section(e)
    para(e['population'])
    figure('human_variability',e['caption'])
    for k in ['severity','adhd','development']:para(e[k])
    section(f)
    para(f['design'])
    figure('joint_markers',f['caption'])
    para(f['estimate'])
    para(f['interpretation'])
    section(g)
    for k in ['finding','inference','outlook']:para(g[k])
    emit('H',g['references'])
    for i,ident in enumerate(ids,1):
        emit('REF',f"[{i}]  {ident}   ·   "+r['r'+str(i)])
    return lines
