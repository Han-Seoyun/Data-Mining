"""Optional NCBI refresh into a fresh external directory. Never used during report runs."""
import csv
from datetime import datetime, timezone
import hashlib
import json
import re
from pathlib import Path
import sys
import time
from urllib.parse import urlencode
from urllib.request import urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
ENDPOINT = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
EXTERNAL = "21300677 36621468 29190557 21885384 25688004 32738377 31982683".split()
AUDIT = "23460558 21419823 28385489 23768029 2547381".split()
NEURAL = ('(neuro*[tiab] OR brain[tiab] OR cogniti*[tiab] OR ADHD[tiab] OR seizure*[tiab] '
          'OR mental[tiab] OR headache*[tiab] OR neuron*[tiab] OR paresthesia[tiab] OR "SH-SY5Y"[tiab])')
HUMAN = ('(humans[mh] OR human*[tiab] OR child*[tiab] OR patient*[tiab] OR cohort*[tiab] '
         'OR "SH-SY5Y"[tiab] OR neuroblastoma[tiab])')


def archive(root=ROOT):
    def rows(path):
        with (root / path).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    # Replace both capped pages with the full paginated result. Keep identifiers per pair.
    return ([(r["pair_index"], r["pmid"]) for r in rows("data/papers48_screen.csv")
             if r["pair_index"] not in {"4", "8"} and r["title"]] +
            [(r["pair"], r["pmid"]) for r in rows("experiment/tables/audit5_literature.csv")])


BAYLEY = "https://www.ncbi.nlm.nih.gov/research/bionlp/RESTful/pmcoa.cgi/BioC_xml/PMC3261931/unicode"


def bayley_extract(raw):
    """Extract only numerical comparisons from the two high-Mn interaction rows in Table 2."""
    root = ET.fromstring(raw)
    tab, = [p.findtext("text") for p in root.findall(".//passage")
            if "Manganese (quintile 5) × lead" in p.findtext("text", "") and "\t" in p.findtext("text", "")]
    values = []
    sizes = re.findall(r"[cd]n = (\d+)\.", tab)
    if len(sizes) != 2:
        raise ValueError("Recheck analytic denominators")
    for name in ("MDI", "PDI"):
        section = tab.split("\t" + name + "\t", 1)[1]
        cells = section.split("Manganese (quintile 5) × lead", 1)[1].strip().split("\t\t")[:2]
        for month, size, cell in zip((12,24), sizes, cells, strict=True):
            point, lo, hi = map(float, re.findall(r"-?\d+\.\d+", cell.split(")", 1)[0].replace("–", "-").replace("−", "-")))
            values.append(dict(endpoint=name, month=month, n=int(size), beta=point, ci_low=lo, ci_high=hi))
    return {"pmid":"21885384", "pmcid":"PMC3261931", "table":2, "adjusted_high_Mn_by_lead":values}


def collect(out):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("Choose a new external folder for manual review")
    out.mkdir(parents=True, exist_ok=False)
    log = []

    def request(name, method, **params):
        url = ENDPOINT + method + ".fcgi?" + urlencode(dict(db="pubmed", **params))
        time.sleep(.55)
        with urlopen(url, timeout=50) as response:
            raw = response.read()
        log.append(dict(file=name, url=url, retrieved_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        sha256=hashlib.sha256(raw).hexdigest()))
        (out/name).write_bytes(raw)
        return json.loads(raw) if name.endswith(".json") else ET.fromstring(raw)

    ids = sorted({pid for _, pid in archive() if pid}, key=int)
    found = set()
    for i in range(0, len(ids), 80):
        subset = ids[i:i+80]
        term = "(" + " OR ".join(p+"[uid]" for p in subset) + ") AND " + HUMAN + " AND " + NEURAL
        result = request(f"screen_{i//80+1}.json", "esearch", term=term, retmode="json", retmax=100)["esearchresult"]
        if ("errorlist" in result or not set(result["idlist"]) <= set(subset)
                or int(result["count"]) != len(result["idlist"]) or result.get("warninglist", {}).get("quotedphrasesnotfound")):
            raise ValueError(result)
        found.update(result["idlist"])
    selected = set(EXTERNAL + AUDIT) | found
    args = dict(id=",".join(sorted(selected, key=int)))
    docs = request("bibliography.json", "esummary", retmode="json", **args)["result"]
    review = request("review.xml", "efetch", retmode="xml", **args)
    if set(docs["uids"]) != selected or {
            art.findtext("MedlineCitation/PMID") for art in review.findall("PubmedArticle")} != selected:
        raise ValueError("Reconcile changed PubMed records")
    collect_table(out)
    (out/"requests.json").write_text(json.dumps(log, indent=2)+"\n", encoding="utf8")
    print(len(ids), "distinct PMIDs,", len(found), "human/neural search hits,", len(selected),
          "records with purposive comparators and audit cases. Keep review.xml outside the submission.")


def collect_table(out):
    with urlopen(BAYLEY, timeout=40) as response:
        raw = response.read()
    extract = bayley_extract(raw)
    extract.update(source=BAYLEY, retrieved_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   original_xml_sha256=hashlib.sha256(raw).hexdigest())
    (out/"bayley_table2.json").write_text(json.dumps(extract,indent=2)+"\n",encoding="utf8")


if __name__ == "__main__":
    collect(Path(sys.argv[1]))
