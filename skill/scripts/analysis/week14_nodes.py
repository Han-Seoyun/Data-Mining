"""Recount unique Entrez genes and MeSH terms reached through the same gene."""
import argparse
import csv
import io
from collections import defaultdict
from pathlib import Path

TABLES = Path(__file__).resolve().parents[3] / 'experiment'/"tables"
OUTPUT = TABLES/"week14_nodes.csv"
SCENARIOS = {"all":set(), "without_EPA_PubChem":{"EPA","PubChem"}}


def read(name):
    with (TABLES/name).open(encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream))


def calculate():
    pairs=read("expanded_pairs.csv")
    edges=read("expanded_edges.csv")
    links=defaultdict(set)
    for row in read("expanded_paths.csv"):
        if row["common_gene"]=="True":
            key=(row["chemical_a"],row["chemical_b"],row["gene_id"])
            links[key].add(row["disease_id"])
    result=[]
    if len({(p["chemical_a"],p["chemical_b"]) for p in pairs})!=48 or len(pairs)!=48:
        raise ValueError("Expected 48 unique observed product pairs")
    for label,excluded in SCENARIOS.items():
        genes=defaultdict(set)
        for e in edges:
            if e["tier"]=="screen" and e["source"] not in excluded:
                genes[e["chemical"]].add(e["gene_id"])
        for p in pairs:
            a,b=p["chemical_a"],p["chemical_b"]
            available=bool(genes[a] and genes[b])
            shared=genes[a] & genes[b]
            terms={d for g in shared for d in links[a,b,g]}
            expected=p["common_without_PubChem_EPA" if excluded else "shared_genes"]
            if (str(len(shared)) if available else "")!=expected:
                raise ValueError((a,b,label,"gene denominator"))
            if not excluded and len(terms)!=len(set(p["same_gene_mental"].split("|"))-{""}):
                raise ValueError((a,b,label,"MeSH denominator"))
            result.append(dict(a=a,b=b,scenario=label,evaluable=int(available),
                               genes=len(shared) if available else "",mental_ids=len(terms) if available else "",
                               nodes=len(shared)+len(terms) if available else "",
                               gene_ids="|".join(sorted(shared)),mesh_ids="|".join(sorted(terms))))
    fixed={(r["a"],r["b"]) for r in result if r["scenario"]!="all" and r["evaluable"]}
    for row in result:
        group=[r for r in result if r["scenario"]==row["scenario"] and r["evaluable"]]
        common=[r for r in group if (r["a"],r["b"]) in fixed]
        for key,pool in (("rank",group),("fixed_rank",common)):
            row[key]=(str(1+sum(r["nodes"]>row["nodes"] for r in pool))+"/"+str(len(pool))
                      if row in pool else "")
    return result


def serialize(rows):
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    rows=calculate()
    data=serialize(rows)
    if args.check:
        if OUTPUT.read_bytes()!=data:
            raise ValueError("week14_nodes.csv differs from recomputation")
    else:
        OUTPUT.write_bytes(data)
    for row in rows:
        if row["rank"].startswith("1/") or (row["a"],row["b"]) in {
                ("Piperonyl butoxide","Pyrethrins"),("Permethrin","Prallethrin"),
                ("Piperonyl butoxide","Prallethrin")}:
            print(*(row[k] for k in ("scenario","a","b","genes","mental_ids","nodes","rank","fixed_rank")))

