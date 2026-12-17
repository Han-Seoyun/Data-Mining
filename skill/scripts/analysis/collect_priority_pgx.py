"""Optional refresh of the individual-variation evidence into a new folder."""
import csv
import hashlib
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
import requests


def collect(out):
    out.mkdir(parents=True, exist_ok=False)
    base = 'https://api.clinpgx.org/v1/data/'
    urls = {name.replace(' ', '_'):base+'chemical?name='+name.replace(' ','%20')
            for name in ['piperonyl butoxide','prallethrin','pyrethrins','permethrin','warfarin']}
    urls['rs35599367'] = base+'variant?symbol=rs35599367'
    urls['pmid21903774'] = ('https://www.ebi.ac.uk/europepmc/webservices/rest/search?'
                             'query=EXT_ID:21903774%20AND%20SRC:MED&format=json&resultType=core')
    rows = []
    for key,url in urls.items():
        r = requests.get(url, timeout=30)
        body = r.json()
        if r.status_code != 200 and not (r.status_code==404 and 'No results matching criteria' in r.text):
            r.raise_for_status()
        path = out/(key+'.json')
        path.write_bytes(r.content)
        rows.append(dict(file=path.name,source='Europe PMC' if key.startswith('pmid') else 'ClinPGx',
                         retrieved_kst=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds'),
                         version=body.get('version','API v1; release unspecified'),url=r.url,
                         http=r.status_code,sha256=hashlib.sha256(r.content).hexdigest()))
    with (out/'sources.csv').open('w',encoding='utf8',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


if __name__ == '__main__':
    collect(Path(sys.argv[1]))
