"""Optional refresh of bounded public metadata. Supply a new scratch location for manual review."""
import datetime
import hashlib
import json
from pathlib import Path
import sys
import time
import xml.etree.ElementTree as ET
from urllib.parse import urlencode
from urllib.request import urlopen

SEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
PAIR = '("piperonyl butoxide"[tiab] OR "PBO"[tiab])'
HUMAN = '(humans[mh] OR human*[tiab] OR patient*[tiab] OR epidemiolog*[tiab] OR child*[tiab])'
TERMS = {
    "lead": 'prallethrin[tiab] AND ' + PAIR + ' AND ' + HUMAN,
    "alternative": 'prallethrin[tiab] AND permethrin[tiab] AND ' + HUMAN,
    "surveillance": '("pyrethrins"[tiab] OR "pyrethrin"[tiab]) AND ' + PAIR + ' AND ' + HUMAN +
                    ' AND (neurolog*[tiab] OR neurotoxic*[tiab] OR cognition[tiab] OR illness*[tiab] OR symptom*[tiab] OR poisoning[tiab])',
    "clearance": 'prallethrin[tiab] AND (CYP3A4[tiab] OR "human liver"[tiab] OR "human metabolism"[tiab])',
    "methods": "31849651[uid] OR 25741385[uid]",
}


def collect(out):
    out.mkdir(parents=True,exist_ok=False)
    audit = []
    def fetch(name, address):
        time.sleep(.5)
        with urlopen(address,timeout=25) as r:
            body = r.read()
            release = r.headers.get("X-UniProt-Release","")
        record = json.loads(body)
        audit.append(dict(name=name, accessed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                          url=address, release=release, sha256=hashlib.sha256(body).hexdigest()))
        (out/(name+".json")).write_bytes(body)
        return record

    ids = set()
    for name,term in TERMS.items():
        args = dict(db="pubmed", term=term,retmode="json", retmax=100)
        result = fetch(name,SEARCH+"esearch.fcgi?"+urlencode(args))["esearchresult"]
        print(name,result["count"],result.get("errorlist"),flush=True)
        if (int(result["count"])!=len(set(result["idlist"])) or "errorlist" in result
                or result.get("warninglist",{}).get("quotedphrasesnotfound")):
            raise ValueError("Retrieval scope or field error")
        ids.update(result["idlist"])
    if len(ids)>100:
        raise ValueError("Review search scope")
    args = dict(db="pubmed",id=",".join(sorted(ids)),retmode="json")
    records = fetch("bibliography",SEARCH+"esummary.fcgi?"+urlencode(args))["result"]
    if set(records["uids"])!=ids:
        raise ValueError("Missing bibliographic records")
    # Keep abstracts outside the submission. The request log and hashes identify the review set.
    address = SEARCH+"efetch.fcgi?"+urlencode(dict(db="pubmed",id=",".join(sorted(ids)),retmode="xml"))
    time.sleep(.5)
    with urlopen(address,timeout=25) as response:
        xml = response.read()
    articles = ET.fromstring(xml).findall("PubmedArticle")
    if {article.findtext("MedlineCitation/PMID") for article in articles}!=ids:
        raise ValueError("Incomplete abstract set")
    audit.append(dict(name="abstract review, not redistributed",accessed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                      url=address,release="PubMed XML",sha256=hashlib.sha256(xml).hexdigest()))
    out.with_suffix(".review.xml").write_bytes(xml)
    fetch("P08684","https://rest.uniprot.org/uniprotkb/P08684.json")
    base = "https://www.ebi.ac.uk/chembl/api/data/"
    fetch("chembl_status",base+"status.json")
    for aid in (17706609,5066653):
        fetch("activity_"+str(aid),base+"activity/"+str(aid)+".json")
    (out/"requests.json").write_text(json.dumps(audit,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    collect(Path(sys.argv[1]))
