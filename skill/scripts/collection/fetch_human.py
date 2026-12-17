"""Optional online refresh. Run in a fresh directory with --out. Uses requests."""
import argparse
import hashlib
import io
from pathlib import Path
from datetime import date
import pandas as pd
import requests

parser = argparse.ArgumentParser()
parser.add_argument("--out", type=Path, required=True)
out = parser.parse_args().out
out.mkdir(parents=True, exist_ok=False)
log = []


def get(url):
    r = requests.get(url, timeout=45)
    r.raise_for_status()
    log.append([date.today().isoformat(), url, r.headers.get("X-UniProt-Release", ""),
                hashlib.sha256(r.content).hexdigest()])
    return r


fields = {"UPHOPM": "WTSC2YR URXOPM URDOPMLC", "DEMO": "RIDAGEYR RIAGENDR DMDEDUC2 SDMVSTRA SDMVPSU",
          "DPQ": " ".join(f"DPQ0{i}0" for i in range(1, 10)), "CFQ": "CFDDS CFDAST CFDDPP CFDAPP",
          "ALB_CR": "URXUCR"}
for key, columns in fields.items():
    r = get(f"https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2013/DataFiles/{key}_H.xpt")
    frame = pd.read_sas(io.BytesIO(r.content), format="xport")[["SEQN"] + columns.split()]
    frame = frame.mask(frame.abs() < 1e-60, 0)
    merged = frame if key == "UPHOPM" else merged.merge(frame, on="SEQN", how="left", validate="1:1")
merged.loc[merged.RIDAGEYR >= 18].to_csv(out / "nhanes_2013_adults.csv", index=False)

genes = {"3553":"P01584", "207":"P31749", "837":"P49662", "1543":"P04798", "1544":"P05177", "1555":"P20813"}
kegg = "https://rest.kegg.jp/"
react = "https://reactome.org/ContentService/data/"
version = get(react+"database/version").text.strip()
release = get(kegg+"info/pathway").text.splitlines()[2].strip()
names = dict(line.split("\t") for line in get(kegg+"list/pathway/hsa").text.splitlines())
edges = get(kegg+"link/pathway/" + "+".join("hsa:"+g for g in genes)).text.splitlines()
rows, proteins = [], []
for gid, acc in genes.items():
    u = get(f"https://rest.uniprot.org/uniprotkb/{acc}.json").json()
    symbol = u["genes"][0]["geneName"]["value"]
    ids = [a["id"] for a in u["uniProtKBCrossReferences"] if a["database"] == "GeneID"]
    if gid not in ids or u["organism"]["taxonId"] != 9606 or acc != u["primaryAccession"]:
        raise ValueError((gid, acc, ids))
    proteins.append([gid, symbol, acc, 9606, u["entryType"], u["entryAudit"]["entryVersion"]])
    for item in get(react+"mapping/UniProt/"+acc+"/pathways").json():
        if item["stId"].startswith("R-HSA-"):
            rows.append([gid, symbol, acc, "Reactome", version, item["stId"], item["displayName"]])
    for line in edges:
        gene, pathway = line.split("\t")
        if gene == "hsa:"+gid:
            pid = pathway.split(":")[-1]
            rows.append([gid, symbol, acc, "KEGG", release, pid, names[pid]])
pd.DataFrame(proteins, columns="entrez gene uniprot taxon status entry_version".split()).to_csv(out/"human_proteins.csv",index=False)
pd.DataFrame(rows, columns="entrez gene uniprot db release pathway title".split()).drop_duplicates().sort_values(
    ["db","gene","pathway"]).to_csv(out/"human_pathways.csv",index=False)
pd.DataFrame(log, columns="retrieved url uniprot_release sha256".split()).to_csv(out/"human_sources.csv", index=False)
