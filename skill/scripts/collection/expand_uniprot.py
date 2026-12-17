"""Refresh the reviewed human protein crosswalk into a NEW file only."""
from datetime import date
from pathlib import Path
import io, sys
import pandas as pd
import requests

D = Path(__file__).resolve().parents[3]/'data'
def load(name):
    return pd.read_csv(D/(name+'.csv'), dtype=str, keep_default_na=False)
dx = load('ctd_neuro_mental_gene_disease')
mental = dx[dx.slim_mappings.str.contains('Mental disorder') & ~dx.slim_mappings.str.contains('Nervous system disease')]
symbols = set(mental.gene_symbol)
genes = set(load('ctd_human_chemical_gene_interactions').gene_symbol)
genes.update(load('pubextra_edges').gene_symbol)
if (D/'epaextra_edges.csv').exists():
    genes.update(load('epaextra_edges').gene_symbol)
genes = sorted((genes & symbols) | set(load('chembl_human_target_activities').query("activity_evidence_class=='active'").gene_symbol) | {'ABCB1','CASP3','CCND1'})
rows = []
for start in range(0,len(genes),32):
    query = 'organism_id:9606 AND reviewed:true AND ('+' OR '.join('gene_exact:'+s for s in genes[start:start+32])+')'
    res = requests.get('https://rest.uniprot.org/uniprotkb/search',params=dict(query=query,format='tsv',size=500,fields='accession,gene_primary,xref_geneid,organism_id'),timeout=30)
    res.raise_for_status()
    df = pd.read_csv(io.StringIO(res.text),sep='\t',dtype=str).fillna('')
    assert len(df)==int(res.headers['x-total-results'])
    rows.append(df.assign(query=query,release=res.headers.get('x-uniprot-release','unknown'),retrieved=date.today()))
out = pd.concat(rows)
out.to_csv(sys.argv[1],index=False,mode='x')
print(len(genes),len(out),set(genes)-set(out['Gene Names (primary)']))
