"""Supplemental lookups for reference metadata, label history and assay origin."""
import requests,sys,hashlib,json,csv,datetime
from pathlib import Path
out=Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
base=Path(__file__).resolve().parents[3]
urls={'pmcs':'https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=PMC2602940%20OR%20PMC9893672%20OR%20PMC11670549&format=json&resultType=core',
      'activity':'https://www.ebi.ac.uk/chembl/api/data/activity/5066653.json',
      'aop':'https://aopwiki.org/aops/442.json'}
for row in csv.DictReader((base/'data/human_trials.csv').read_text(encoding='utf-8-sig').splitlines()):
    if 'setid=' in row['label_url']:
        uid=row['label_url'].split('setid=')[1]
        urls['label'+uid]='https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/'+uid+'/history.json'
for key,url in reversed(urls.items()):
    if (out/(key+'.json')).exists():continue
    try:r=requests.get(url,timeout=28)
    except requests.RequestException as e:
        print(e)
        continue
    (out/(key+'.json')).write_bytes(r.content)
    (out/(key+'.meta.json')).write_text(json.dumps(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),url=r.url,status=r.status_code,sha256=hashlib.sha256(r.content).hexdigest(),version=r.headers.get('Last-Modified','not supplied')),indent=2))
    print(key,r.status_code,len(r.content))
