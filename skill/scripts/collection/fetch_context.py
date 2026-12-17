"""Refresh STRING and ClinPGx lookups into an explicitly chosen output folder."""
import sys
from datetime import date
from pathlib import Path
import requests
import pandas as pd
import io

out = Path(sys.argv[1])
out.mkdir(exist_ok=True, parents=True)
url = "https://string-db.org/api/tsv/"
version = requests.get(url+"version",timeout=30)
version.raise_for_status()
v = pd.read_csv(io.StringIO(version.text),sep="\t").string_version.iloc[0]
r = requests.get(url+"network?identifiers=IL1B%0DAKT1%0DCASP4%0DCYP1A1%0DCYP1A2%0DCYP2B6&species=9606&required_score=700&add_nodes=0",timeout=30)
r.raise_for_status()
frame = pd.read_csv(io.StringIO(r.text),sep="\t")
frame.assign(version=v,retrieved=date.today(),url=r.url).to_csv(out/"human_string.csv",index=False,mode="x")
rows = []
for q in ["piperonyl butoxide","pyrethrins","pyrethrin","Pyrethrum","permethrin","warfarin"]:
    r = requests.get("https://api.clinpgx.org/v1/data/chemical?name="+q,timeout=30)
    if r.status_code==404 and "No results matching criteria" in r.text:
        ids = "no matching chemical"
    else:
        r.raise_for_status()
        ids = "|".join(item["id"] for item in r.json()["data"])
    rows.append([date.today(),q,r.status_code,ids,r.url])
pd.DataFrame(rows,columns=["retrieved","name","status","result","url"]).to_csv(out/"clinpgx_lookup.csv",index=False,mode="x")
