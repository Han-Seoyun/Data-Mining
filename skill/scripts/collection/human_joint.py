"""Retrieve reviewed protein mappings, tissue context and an additional survey marker."""
from pathlib import Path
import sys, hashlib, io, json, time
from datetime import date
import pandas as pd
import requests

out=Path(sys.argv[1])
out.mkdir(exist_ok=False,parents=True)
D=Path(__file__).resolve().parents[3]/'data/human'
log=[]
def fetch(url):
    for attempt in range(3):
        try:
            r=requests.get(url,timeout=20)
            r.raise_for_status()
            break
        except requests.RequestException:
            if attempt==2: raise
            time.sleep(2)
    log.append([date.today(),url,r.headers.get('x-uniprot-release','not given'),hashlib.sha256(r.content).hexdigest()])
    return r
u='https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2013/DataFiles/UPHOPM_H.xpt'
a=fetch(u)
assert log[-1][-1]==pd.read_csv(D/'human_sources.csv').set_index('url').loc[u,'sha256']
x=pd.read_sas(io.BytesIO(a.content),format='xport')
people=pd.read_csv(D/'nhanes_2013_adults.csv')
b=people[['SEQN']].merge(x[['SEQN','URXCPM','URDCPMLC']],validate='1:1')
assert len(b)==len(people)
b.to_csv(out/'tcpyr.csv',index=False)
genes='CYP2B6 CYP3A4 ESR1 NR3C1 REV3L NR1I2 CD40 CYP1A1 CYP1A2 IL1B AKT1 CASP4'.split()
q='organism_id:9606 AND reviewed:true AND ('+' OR '.join('gene_exact:'+g for g in genes)+')'
res=fetch(requests.Request('GET','https://rest.uniprot.org/uniprotkb/search',params={'query':q,'size':100,'format':'json','fields':'accession,gene_primary,organism_id,xref_geneid,xref_reactome,xref_hpa,protein_name'}).prepare().url)
rows=[]
for p in res.json()['results']:
    g=p['genes'][0]['geneName']['value']
    if g not in genes: continue
    links=p['uniProtKBCrossReferences']
    get=lambda db:[v for v in links if v['database']==db]
    if len(get('GeneID'))!=1 or len(get('HPA'))!=1: continue
    i=get('GeneID')[0]['id']
    h=get('HPA')[0]['id']
    name=p['proteinDescription']['recommendedName']['fullName']['value']
    paths={v['id']:v['properties'][0]['value'] for v in get('Reactome') if v['id'].startswith('R-HSA-')}
    rows.append([g,i,p['primaryAccession'],name,h,json.dumps(paths,sort_keys=True)])
protein=pd.DataFrame(rows,columns='gene entrez accession protein ensembl reactome'.split()).sort_values('gene')
print(protein.iloc[:,:3],flush=True)
assert set(protein.gene)==set(genes) and len(protein)==12
protein.to_csv(out/'proteins.csv',index=False)
tissue=[]
for p in protein.itertuples():
    url=f'https://www.proteinatlas.org/{p.ensembl}.json'
    j=fetch(url).json()
    assert j['Gene']==p.gene and j['Ensembl']==p.ensembl
    tissue.append([p.ensembl,p.gene,j.get('Evidence'),j.get('RNA tissue specificity'),j.get('RNA tissue distribution'),j.get('RNA brain regional specificity'),j.get('RNA brain regional distribution'),url])
pd.DataFrame(tissue,columns='ensembl gene evidence specificity distribution brain_specificity brain_distribution url'.split()).to_csv(out/'tissue.csv',index=False)
pd.DataFrame(log,columns='date url release sha256'.split()).to_csv(out/'sources.csv',index=False)
