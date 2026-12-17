"""Offline evidence audit. Run from any directory with python -B -X utf8."""
from pathlib import Path
import csv, re, json, hashlib, itertools, sys, collections, math
import networkx as nx
import pandas as pd
R=Path(__file__).resolve().parents[3]
D=R/'data'
T=R/'experiment/tables'
F=R/'experiment/figures'
A,B='Piperonyl butoxide','Pyrethrins'
def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def save(key,rows):
    assert len(rows),key
    with (T/f'audit5_{key}.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def raw(key,sub='review5'):
    return json.loads((D/sub/(key+'.json')).read_bytes())
def verify():
    entries=[]
    for folder in ['review5','detail5']:
        for f in sorted((D/folder).glob('*.meta.json')):
            meta=json.loads(f.read_bytes())
            path=f.with_name(f.name.replace('.meta',''))
            assert hashlib.sha256(path.read_bytes()).hexdigest()==meta['sha256']
            entries.append(dict(file=path.relative_to(R).as_posix(),**meta))
    save('retrieval',entries)
    old=read(D/'source_register.csv')
    for x in old:
        x['needs_date']=bool(re.search('미상|unknown',x['retrieved_at'],re.I))
        x['needs_version']=bool(re.search('미상|unknown',x['release_or_record'],re.I))
        x['role']='derived' if re.search('파생|priority|enrichment|summary',x['level']+x['files']) else 'see original level'
    save('legacy',old)
def literature():
    sys.path.insert(0,str(R/'skill/scripts/collection'))
    from papers48 import HUMAN,NEURO,EXPOSURE
    old=read(D/'papers48_screen.csv')
    records=[]
    for i in ('4','8'):
        seen=set()
        previous={r['pmid'] or r['title'].lower() for r in old if r['pair_index']==i}
        for f in sorted((D/'review5').glob(f'papers_{i}_[0-9].json')):
            page=json.loads(f.read_bytes())
            for r in page['resultList']['result']:
                title=r.get('title','')
                text=title+' '+r.get('abstractText','')
                id=r['source']+':'+r['id']
                assert id not in seen
                seen.add(id)
                records.append(dict(pair=i,source_id=id,pmid=r.get('pmid',''),doi=r.get('doi',''),year=r.get('pubYear',''),
                    title=title,source_file=f.name,previous=(r.get('pmid') or title.lower()) in previous,
                    keywords=all(p.search(text) for p in (HUMAN,NEURO,EXPOSURE)),
                    url='https://europepmc.org/article/'+id.replace(':','/')))
        assert len(seen)==page['hitCount']
    save('literature',records)
    decisions={r['pmid']:r for r in read(D/'review5/decisions.csv')}
    selected=[]
    for r in records:
        if r['previous'] or not (r['keywords'] or r['pmid'] in decisions):continue
        info=decisions.get(r['pmid'],dict(category='other biological or vector study',scope='Title screen only. No matched human neurological comparison identified in title.'))
        selected.append(dict(**r,category=info['category'],scope=info['scope']))
    save('screen',selected)
    save('literature_unique',list({r['source_id']:r for r in records}.values()))
    print('Literature',collections.Counter((r['pair'],r['previous'],r['keywords']) for r in records))
def trials():
    cleaned=read(D/'human/reaction_studies.csv')
    for row in cleaned:
        key=row['study_id']
        for old,new in [('Kim2013','Cha2014'),('Iyadurai2021','Jacob2022'),('Iyadurai2023','Iyadurai2024')]:
            if key.startswith(old):
                row['study_id']=key.replace(old,new)
                row['year']=new[-4:]
        if key=='Kim2013':
            row.update(estimate='withheld',denominator='unresolved',uncertainty='Abstract count and percentage disagree. Omit rate pending source table.')
    save('clinical',cleaned)
    original={r['nct_id']:r for r in read(D/'human_trials.csv')}
    trials=[]
    visits=[]
    for f in sorted((D/'review5').glob('NCT*[0-9].json')):
        j=json.loads(f.read_bytes())
        p=j['protocolSection']
        assert p['identificationModule']['nctId']==f.stem
        old=original.get(f.stem,{})
        for a in p['armsInterventionsModule']['armGroups']:
            trials.append(dict(nct=f.stem,arm=a['label'],intervention='|'.join(a.get('interventionNames',[])),
                status=p['statusModule']['overallStatus'],start=p['statusModule']['startDateStruct']['date'],
                enrollment=p['designModule']['enrollmentInfo']['count'],age=p['eligibilityModule'].get('minimumAge',''),
                posted=j['hasResults'],prior_label_arm=old.get('selected_pair_arm',''),label=old.get('label_url',''),
                scope='product follow-up' if old else 'other formulation',
                endpoints='|'.join(x['measure'] for k in ('primaryOutcomes','secondaryOutcomes') for x in p['outcomesModule'].get(k,[]))))
        for x in j.get('resultsSection',{}).get('outcomeMeasuresModule',{}).get('outcomeMeasures',[]):
            if 'paraesthesia' not in x['title'].lower(): continue
            for g in x['groups']:
                def find(lst):return next(y['value'] for y in lst if y['groupId']==g['id'])
                for c in x['classes']:
                    visits.append(dict(nct=f.stem,arm=g['description'],visit=c['title'],events=find(c['categories'][0]['measurements']),n=find(x['denoms'][0]['counts'])))
    assert all(r['events']=='0' and r['n']=='35' for r in visits)
    save('arms',trials)
    from datetime import datetime
    dated=[]
    for n,r in original.items():
        label=raw('label'+r['label_url'].split('setid=')[1],'detail5')['data']
        first=min(datetime.strptime(x['published_date'],'%b %d, %Y').date().isoformat() for x in label['history'])
        start=next(a['start'] for a in trials if a['nct']==n)
        dated.append(dict(nct=n,start=start,first_available_label=first,label_after_start=first>start,
                          title=label['spl']['title'],setid=label['spl']['setid'],arm=r['selected_pair_arm']))
    save('labels',dated)
    save('visits',visits)
    rows=[]
    for i,o in enumerate(read(D/'human/clinpgx_lookup.csv')):
        j=raw('pgx'+str(i))
        code=raw('pgx'+str(i)+'.meta')['status']
        if code==404:assert 'No results matching criteria' in str(j)
        else:assert code==200 and j['data'][0]['id']==o['result']
        rows.append(dict(name=o['name'],http=code,result=o['result'],url=o['url']))
    assert raw('pgxcontrol')['data'][0]['id']=='PA451906'
    save('pgx',rows)
def assay():
    inventory={r['chemical_name']:r for r in read(D/'chemical_inventory.csv')}
    epa={(x['chemical_name'],x['aid']):x for x in read(D/'epaextra_edges.csv')}
    chem=next(r for r in read(D/'chembl_human_target_activities.csv') if r['activity_id']=='5066653')
    current=raw('activity','detail5')
    assert all(str(current[k])==chem[k] for k in ['standard_type','standard_relation','standard_units','target_chembl_id','assay_chembl_id'])
    assert float(current['standard_value'])==float(chem['standard_value'])
    rows=[]
    for row in read(T/'joint_assay.csv'):
        db,k,c,g=row['db'],row['assay_id'],row['chemical'],row['gene']
        sid=k
        ids=version=val=unit=relation=system=action=''
        if db=='PubChem':
            ds=raw('aid'+k)['PC_AssayContainer'][0]['assay']['descr']
            assert str(ds['aid']['id'])==k
            version=ds['aid']['version']
            ids='|'.join(sorted(set(re.findall(r'"gene_id": (\d+)',json.dumps(ds.get('target',[]))))))
            provider=ds['aid_source']['db']
            orig=provider['source_id']['str']
            if provider['name']=='30476' and (c,orig) in epa and ds['name'].split(':')[0]==epa[c,orig]['assay_endpoint']:
                dbkey='EPA:'+orig
            else:dbkey='PubChem:'+k
            if ids and row['entrez'] not in ids.split('|'):action='review gene ID'
        elif db=='EPA':
            version=epa[c,k]['release']
            dbkey='EPA:'+k
        else:
            dbkey='ChEMBL:5066653'
            assert chem['assay_chembl_id']==k
            val,unit,relation,system=[chem[s] for s in ('standard_value','standard_units','standard_relation','target_organism')]
        if 'CLD_CYP2B6' in row['endpoint'] and '(CYP1A2)' in row['endpoint']:
            assert '1555' in ids.split('|')
            action='discordant title, structured CYP2B6; exclude entire endpoint in sensitivity'
        rows.append(dict(**row,cas=inventory[c]['cas'],origin=dbkey,raw_gene_ids=ids,version=version,flag=action,
                         target_species=system,relation=relation,value=val,unit=unit))
    blocked={r['origin'] for r in rows if r['flag']}
    for r in rows:r['retained']=r['origin'] not in blocked
    save('assays',rows)
    unique={(r['chemical'],r['gene'],r['origin']) for r in rows}
    counts=[]
    for gene in read(T/'joint_links.csv'):
        if gene['shared']!='True':continue
        g=gene['gene']
        sides=[]
        for c,side in [(A,'pbo'),(B,'pyrethrins')]:
            ids={r['origin'] for r in rows if r['chemical']==c and r['gene']==g and r['retained']}
            if 'CTD' in gene[side].split('|'):ids.add('CTD')
            sides.append('|'.join(sorted(ids)))
        counts.append(dict(gene=g,entrez=gene['entrez'],uniprot=gene['accession'],left=sides[0],right=sides[1],retained=all(sides)))
    save('stable',counts)
    print('Assay',len(rows),len(unique),blocked,sum(x['retained'] for x in counts))

def ranking():
    sets={r['chemical_name']:set(re.findall(r'C-\d+',r['source_case_ids'])) for r in read(D/'chemical_inventory.csv')}
    N=len(set.union(*sets.values()))
    assert (N,len(sets))==(111,36)
    tests=[]
    for a,b in itertools.combinations(sorted(sets),2):
        m,n=len(sets[a]),len(sets[b])
        k=len(sets[a]&sets[b])
        p=sum(math.comb(m,t)*math.comb(N-m,n-t) for t in range(k,min(m,n)+1))/math.comb(N,n)
        tests.append((p,(a,b),k,N*k/(m*n)))
    q=1
    adjusted={}
    for i,(p,pair,k,lift) in reversed(list(enumerate(sorted(tests),1))):
        q=min(q,p*len(tests)/i)
        if k:adjusted[pair]=(k,lift,p,q)
    assert len(adjusted)==48
    key=lambda r:tuple(sorted((r['chemical_a'],r['chemical_b'])))
    base={key(r):r for r in read(T/'network48.csv')}
    original={key(r) for r in read(T/'candidate_assessment.csv')}
    allrows=read(T/'expanded_pairs.csv')
    cols=['shared_genes','common_without_PubChem','common_without_EPA','common_without_PubChem_EPA']
    out=[]
    for r in allrows:
        pair=key(r)
        k,lift,p,q=adjusted[pair]
        assert k==int(base[pair]['cases'])
        j=''
        if r['shared_genes']:
            s=int(r['shared_genes'])
            j=s/(int(r['genes_a'])+int(r['genes_b'])-s)
        out.append(dict(a=r['chemical_a'],b=r['chemical_b'],cases=k,lift=lift,p=p,q=q,
            original=pair in original,status=r['status'],ctd=base[pair]['shared_genes'],
            **{col:r[col] for col in cols},jaccard=j,human_screen=base[pair]['manual_evidence_class']))
    for r in out:
        for col in cols+['jaccard']:
            for fixed in [False,True]:
                valid=[x for x in out if x[col]!='' and (not fixed or all(x[c]!='' for c in cols))]
                r[col+('_fixed' if fixed else '_rank')]=str(1+sum(float(x[col])>float(r[col]) for x in valid))+'/'+str(len(valid)) if r in valid else ''
    save('ranking',out)
def network():
    rows=read(D/'pubchem_aop442_neuro_assays.csv')
    chain=read(D/'aop442_key_event_chain.csv')
    current=raw('aop','detail5')
    assert {int(r['event_id']) for r in chain}=={x['event_id'] for k in ('aop_mies','aop_kes','aop_aos') for x in current[k]}
    graph=nx.MultiDiGraph()
    def edge(u,v,relation,source,scope):
        graph.add_edge(u,v,relation=relation,source=source,scope=scope)
    for x in chain:
        if x['next_event_id']:edge('KE'+x['event_id'],'KE'+x['next_event_id'],'AOP 442 KER',x['ker_page_id'],'general event sequence')
    for r in rows:
        if r['chemical_name'] in [A,B]:
            edge(r['chemical_name'],'AID'+r['aid'],r['activity_outcome'],r['source_url'],r['system_organism'])
            edge('AID'+r['aid'],'KE'+r['aop442_event_id'],'context map',r['mapping_method'],r['evidence_tier'])
    for r in read(T/'joint_links.csv'):
        if r['shared']!='True':continue
        for c,key in [(A,'pbo'),(B,'pyrethrins')]:
            edge(c,r['gene'],'gene annotation',r[key],'expanded')
        edge(r['gene'],r['accession'],'protein',r['entrez'],'human')
    for r in read(T/'joint_pathways.csv'):
        if r['accession'] in graph:edge(r['accession'],r['reactome_id'],'membership','Reactome',r['pathway'])
    for r in read(T/'audit_mental_unique_links.csv'):
        if r['chemical'] in [A,B] and r['standalone']=='True' and r['mental_only_scope']=='True' and r['disease_id'] in ['MESH:D000067877','MESH:D012559']:
            edge(r['chemical'],r['gene_symbol'],'CTD standalone',r['entrez_gene_id'],'CTD')
            edge(r['gene_symbol'],r['disease_id'],'disease annotation',r['pmids'],r['disease_name'])
    save('network',[dict(start=u,end=v,**attrs) for u,v,attrs in graph.edges(data=True)])
    hits=[]
    for x in chain:
        for c in [A,B]:
            obs=[r for r in rows if r['chemical_name']==c and r['aop442_event_id']==x['event_id']]
            hits.append(dict(chemical=c,event=x['event_id'],event_title=x['event_title'],records=len(obs),
                             active=sum(r['activity_outcome']=='Active' for r in obs) if obs else '',
                             human_system=sum(r['system_is_human']=='True' for r in obs) if obs else '',
                             species='|'.join(sorted(set(r['system_organism'] for r in obs))),joint_test='unavailable'))
    save('events',hits)
    paths=[r for r in read(T/'expanded_paths.csv') if (r['chemical_a'],r['chemical_b'])==(A,B) and r['common_gene']=='True']
    def terms(exclude='',paper=''):
        return {r['disease_id'] for r in paths if r['symbol']!=exclude and set(r['disease_pmids'].split('|'))-{'',paper}}
    save('influence',[dict(omit_gene=g,omit_pmid=p,n_remaining=len(terms(g,p)),lost='|'.join(sorted(terms()-terms(g,p))))
       for g,p in [('','')]+[(s,'') for s in sorted({x['symbol'] for x in paths})]+[('',p) for p in sorted({p for x in paths for p in x['disease_pmids'].split('|') if p})]])
if __name__=='__main__':
    verify()
    literature()
    trials()
    assay()
    ranking()
    network()
