"""Collect a fresh, separate human STRING snapshot. Offline replay uses the archived TSVs."""
import csv
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import sys
import time
import requests

ROOT=Path(__file__).resolve().parents[3]


def collect(out, mapping=None):
    with (ROOT/'experiment/tables/recheck_source_support.csv').open(encoding='utf-8-sig') as f:
        genes=sorted({r['symbol'] for r in csv.DictReader(f)
                      if (r['a'],r['b'])==('Piperonyl butoxide','Prallethrin')})
    if len(genes)!=46:
        raise ValueError('Expected 46 symbols')
    if mapping:
        with mapping.open(encoding='utf8') as f:
            genes=sorted({r['stringId'] for r in csv.DictReader(f,delimiter='\t')
                          if r['queryItem']==r['preferredName'] and r['ncbiTaxonId']=='9606'})
        if len(genes)!=44:
            raise ValueError('Review human identifiers before recollection')
    base='https://version-12-5.string-db.org/api/tsv/'
    query=dict(identifiers='\r'.join(genes),species=9606)
    sources=[]
    payloads={}
    for key in (('functional','physical') if mapping else ('mapping','functional','physical')):
        if key=='mapping':
            url,params=base+'get_string_ids',dict(query,limit=1,echo_query=1)
        else:
            url,params=base+'network',dict(query,required_score=700,add_nodes=0,network_type=key)
        r=requests.get(url,params=params,timeout=40)
        r.raise_for_status()
        if 'ncbiTaxonId' not in r.text.splitlines()[0]:
            raise ValueError('Invalid response')
        print(key,len(r.text.splitlines())-1,flush=True)
        payloads[key]=r.content
        sources.append(dict(file=key+'.tsv',source='STRING',release='12.5',retrieved_utc=datetime.now(timezone.utc).isoformat(),
                            url=r.url,sha256=hashlib.sha256(r.content).hexdigest()))
        time.sleep(1)
    out.mkdir(parents=True,exist_ok=False)
    for key,body in payloads.items():
        (out/(key+'.tsv')).write_bytes(body)
    with (out/'sources.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(sources[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(sources)


if __name__=='__main__':
    raw=Path(sys.argv[1])
    if not raw.exists():
        collect(raw)
    collect(raw/'resolved',raw/'mapping.tsv')
