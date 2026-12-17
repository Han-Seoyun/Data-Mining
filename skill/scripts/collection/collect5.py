"""Refresh only to a new destination. Raw API responses retain their original schema."""
from pathlib import Path
import csv, requests, sys, time, hashlib, json, datetime, concurrent.futures
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
root=Path(__file__).resolve().parents[3]
out=Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=False)
def rows(path):
    with (root/path).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def get(k,url,params=None):
    s=requests.Session()
    s.mount('https://',HTTPAdapter(max_retries=Retry(total=2,backoff_factor=1,status_forcelist=[429,500,502,503,504],raise_on_status=False)))
    r=s.get(url,params=params,timeout=50)
    meta=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),url=r.url,status=r.status_code,
              sha256=hashlib.sha256(r.content).hexdigest(),version=r.headers.get('Last-Modified','not supplied'))
    (out/(k+'.meta.json')).write_text(json.dumps(meta,indent=2),encoding='utf8')
    (out/(k+'.json')).write_bytes(r.content)
    print(k,r.status_code,len(r.content),flush=True)
    if r.ok:return r.json()
def epmc():
    url='https://www.ebi.ac.uk/europepmc/webservices/rest/search'
    for i,q in {r['pair_index']:r['query'] for r in rows('data/papers48_screen.csv') if int(r['total_hits'])>100}.items():
        cursor='*'
        n=0
        page=0
        while True:
            page+=1
            res=get(f'papers_{i}_{page}',url,dict(query=q,resultType='core',format='json',pageSize=100,cursorMark=cursor))
            if not res:break
            n+=len(res['resultList']['result'])
            if n>=res['hitCount']:break
            assert cursor!=res['nextCursorMark']
            cursor=res['nextCursorMark']
    pmids='19306908 20019907 18022748 35663546 8132164 26017680 25192380 21300677 12235445 23959805 34672857 23788228 35870501'.split()
    get('refs',url,dict(query='(SRC:MED AND ('+' OR '.join('EXT_ID:'+p for p in pmids)+')) OR PMC_ID:PMC2602940 OR PMC_ID:PMC9893672 OR PMC_ID:PMC11670549',format='json',resultType='core'))
def trial():
    for n in sorted({r['nct_id'] for f in ['human_trials','trials48_shared_studies'] for r in rows('data/'+f+'.csv')}):
        get(n,'https://clinicaltrials.gov/api/v2/studies/'+n)
def pgx():
    for n,r in enumerate(rows('data/human/clinpgx_lookup.csv')):
        get('pgx'+str(n),r['url'])
    get('pgxcontrol','https://api.clinpgx.org/v1/data/chemical?name=warfarin')
def pub():
    for aid in sorted({r['assay_id'] for r in rows('experiment/tables/joint_assay.csv') if r['db']=='PubChem'}):
        get('aid'+aid,'https://pubchem.ncbi.nlm.nih.gov/rest/pug/assay/aid/'+aid+'/description/JSON')
        time.sleep(.42)
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    jobs=[pool.submit(fn) for fn in [epmc,trial,pgx,pub]]
    for j in jobs:j.result()
