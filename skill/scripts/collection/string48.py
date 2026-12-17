"""Optional refresh after network48_diseases.csv has been calculated."""
from pathlib import Path
from datetime import date
import sys
import io
import requests
import pandas as pd

root = Path(__file__).resolve().parents[3]
links = pd.read_csv(root/"experiment/tables/network48_diseases.csv")
genes = sorted(set("|".join(links.genes_a.tolist()+links.genes_b.tolist()).split("|")))
url = "https://version-12-5.string-db.org/api/tsv/network"
resp = requests.get(url, params={"identifiers":"\r".join(genes),"species":9606,
                    "required_score":700,"add_nodes":0},timeout=25)
resp.raise_for_status()
edges = pd.read_csv(io.StringIO(resp.text),sep="\t")
if not edges.ncbiTaxonId.eq(9606).all() or not edges.score.ge(.7).all():
    raise ValueError("Check organism/threshold")
print(len(genes),len(edges),set(genes)-set(edges.preferredName_A)-set(edges.preferredName_B))
edges.assign(retrieved=date.today(),query=resp.url).to_csv(sys.argv[1],index=False,mode="x")
