"""Build the evidence-typed network for the common-node leader.

The script reads saved extracts only. It deliberately distinguishes database
records and derived overlaps from mechanistic hypotheses.
"""
from __future__ import annotations

import csv
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch


ROOT = Path(__file__).resolve().parents[3]
TABLES = ROOT / "experiment" / "tables"
FIGURES = ROOT / "experiment" / "figures"
EDGE_OUT = TABLES / "priority_network_edges.csv"
SUMMARY_OUT = TABLES / "priority_network_summary.csv"
FIGURE_OUT = FIGURES / "priority_network.png"


def read_rows(name: str) -> list[dict[str, str]]:
    with (TABLES / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_rows(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build() -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    screen_edges = [r for r in read_rows("expanded_edges.csv") if r["tier"] == "screen"]
    gene_sets: dict[str, set[str]] = {}
    gene_sets_reduced: dict[str, set[str]] = {}
    for chemical in ("Piperonyl butoxide", "Prallethrin"):
        gene_sets[chemical] = {r["gene_id"] for r in screen_edges if r["chemical"] == chemical}
        gene_sets_reduced[chemical] = {
            r["gene_id"] for r in screen_edges
            if r["chemical"] == chemical and r["source"] not in {"EPA", "PubChem"}
        }
    shared = gene_sets["Piperonyl butoxide"] & gene_sets["Prallethrin"]
    shared_reduced = gene_sets_reduced["Piperonyl butoxide"] & gene_sets_reduced["Prallethrin"]
    paths = [r for r in read_rows("expanded_paths.csv")
             if r["chemical_a"] == "Piperonyl butoxide" and r["chemical_b"] == "Prallethrin"
             and r["common_gene"] == "True" and r["gene_id"] in shared]
    disease_ids = {r["disease_id"] for r in paths}
    if (len(shared), len(disease_ids), len(shared_reduced)) != (46, 19, 0):
        raise ValueError("Independent focal-pair recount did not reproduce 46 genes, 19 diseases, 0 reduced genes")

    nodes = read_rows("week14_nodes.csv")
    focal = [r for r in nodes if r["a"] == "Piperonyl butoxide" and r["b"] == "Prallethrin"]
    by_scenario = {r["scenario"]: r for r in focal}
    if set(by_scenario) != {"all", "without_EPA_PubChem"}:
        raise ValueError("Expected both focal-pair sensitivity scenarios")
    if (by_scenario["all"]["genes"], by_scenario["all"]["mental_ids"], by_scenario["all"]["rank"]) != ("46", "19", "1/20"):
        raise ValueError("Unexpected focal-pair all-source result")
    if (by_scenario["without_EPA_PubChem"]["genes"], by_scenario["without_EPA_PubChem"]["rank"]) != ("0", "5/12"):
        raise ValueError("Unexpected focal-pair sensitivity result")

    targets = read_rows("chemical_target_evidence_edges.csv")
    cyp = next(r for r in targets if r["chemical"] == "Piperonyl butoxide"
               and r["target"] == "CYP3A4" and r["record_id"] == "5066653")
    assay = next(r for r in read_rows("priority_matched_assays.csv")
                 if (r["a"],r["b"],r["aid"],r["exclude"]) ==
                    ("Piperonyl butoxide","Prallethrin","2283374",""))
    if assay["gene_id"] != "6531" or not any(r["gene_id"]=="6531" and r["disease_id"]=="MESH:D012559"
            and "16762269" in r["disease_pmids"].split("|") for r in paths):
        raise ValueError("Unverified dopamine transporter path")
    with (ROOT/"data/aop442_key_event_chain.csv").open(encoding="utf-8-sig") as source:
        chain = list(csv.DictReader(source))
    if [r["event_id"] for r in chain] != "1353 1977 1983 2005 757 758 402".split():
        raise ValueError("AOP 442 sequence changed")
    with (ROOT/"data/chembl_human_target_activities.csv").open(encoding="utf-8-sig") as source:
        raw = next(r for r in csv.DictReader(source) if r["activity_id"]==cyp["record_id"])
    if (raw["standard_type"],raw["standard_value"],raw["standard_units"],raw["uniprot_accession"]) != ("Potency","501.2","nM","P08684"):
        raise ValueError("ChEMBL endpoint changed")

    def edge(source: str, target: str, evidence_class: str, line_style: str, relation: str,
             source_database: str, record_id: str, source_identifier: str, target_identifier: str,
             species: str, condition: str, source_file: str, source_url: str,
             interpretation: str) -> dict[str, object]:
        return locals().copy()

    edges = [
        edge("PBO\nCID 5794", "Common screen genes\n46 Entrez IDs", "derived-record", "solid",
             "member of set intersection", "EPA CompTox + PubChem", "46 deduplicated IDs",
             "CID 5794", "Entrez gene set", "mixed or record-specific",
             "screen-tier rows; source-specific assay systems", "experiment/tables/expanded_edges.csv", "",
             "Calculated overlap from saved screen rows; it is not a mixture effect."),
        edge("Prallethrin\nCID 9839306", "Common screen genes\n46 Entrez IDs", "derived-record", "solid",
             "member of set intersection", "EPA CompTox + PubChem", "46 deduplicated IDs",
             "CID 9839306", "Entrez gene set", "mixed or record-specific",
             "screen-tier rows; source-specific assay systems", "experiment/tables/expanded_edges.csv", "",
             "Calculated overlap from saved screen rows; it is not a mixture effect."),
        edge("Common screen genes\n46 Entrez IDs", "Mental-disease IDs\n19 MeSH IDs", "derived-record", "solid",
             "same-gene disease paths", "CTD-derived integration", "19 unique MeSH IDs",
             "46 shared Entrez IDs", "19 MeSH IDs", "Homo sapiens gene context",
             "disease IDs reached through shared genes", "experiment/tables/expanded_paths.csv", "",
             "Derived reachability; gene and disease nodes are not independent evidence."),
        edge("PBO\nCID 5794", "CYP3A4\nEntrez 1576", "database-recorded", "solid",
             "potency (P08684)", "ChEMBL", f"activity {cyp['record_id']}; assay {cyp['assay_id']}",
             "CHEMBL1201131", "CHEMBL340; Entrez 1576", cyp["organism"],
             f"Potency {cyp['value']} {cyp['unit']}; {cyp['activity_class']}",
             "experiment/tables/chemical_target_evidence_edges.csv", cyp["source_url"],
             "Observed single-chemical assay; the saved record does not measure a PBO-prallethrin mixture."),
        *[edge(chemical, "SLC6A3\nEntrez 6531", "database-recorded", "solid",
             "separate active records for the same assay", "PubChem", "AID 2283374",
             cid, "Entrez 6531", assay["organism"], assay["endpoint"],
             "data/pubextra_active_targets.csv", assay["url"], "No joint endpoint or disease outcome.")
          for chemical,cid in [("PBO\nCID 5794","CID 5794"),("Prallethrin\nCID 9839306","CID 9839306")]],
        edge("SLC6A3\nEntrez 6531","Schizophrenia\nMeSH D012559","database-recorded","solid",
             "gene-disease literature association","CTD","PMID 16762269","Entrez 6531","MESH:D012559",
             "human gene mapping; study context separate","disease annotation",
             "experiment/tables/expanded_paths.csv","https://pubmed.ncbi.nlm.nih.gov/16762269/",
             "Gene-disease context only. The PMID does not describe either chemical assay."),
        edge("Prallethrin\nCID 9839306", "AOP 442 MIE 1353\nVGSC binding", "analyst-inferred", "dashed",
             "pyrethroid class-to-AOP hypothesis", "AOP-Wiki", "AOP 442; event 1353",
             "CID 9839306", "AOP event 1353", "AOP human applicability: high",
             "prototypical stressor class: pyrethrins and pyrethroids",
             "data/aop442_key_event_chain.csv", "https://aopwiki.org/events/1353",
             "Class-level AOP applicability; no saved prallethrin-specific MIE record."),
        edge("AOP 442 MIE 1353\nVGSC binding", "AOP 442 AO 402\nDecreased cognition", "database-recorded", "solid",
             "curated AOP chain via KE 1977, 1983, 2005, 757 and 758", "AOP-Wiki",
             "AOP 442; KER page IDs " + ", ".join(r["ker_page_id"] for r in chain[:-1]), "AOP event 1353", "AOP event 402",
             "Human applicability by event: " + ", ".join(
                 r["event_id"]+" "+r["human_applicability"] for r in chain),
             "Developmental sequence. KE 758 to AO 402 via KER 748.",
             "data/aop442_key_event_chain.csv", "https://aopwiki.org/aops/442",
             "Curated AOP sequence; it does not demonstrate this mixture's effect."),
        edge("CYP3A4\nEntrez 1576", "Prallethrin exposure\nchange", "analyst-inferred", "dashed",
             "metabolic interaction hypothesis", "Integrated interpretation", "unmeasured mixture endpoint",
             "Entrez 1576", "prallethrin internal exposure", "Homo sapiens hypothesis",
             "matched mixture pharmacokinetics absent", "data/chembl_human_target_activities.csv", "",
             "Requires a matched metabolism or toxicokinetic experiment."),
    ]
    summary = [
        {"scenario": "all screen sources", "evaluable_pairs": 20, "shared_genes": 46,
         "mental_ids_via_shared_genes": 19, "total_nodes": 65, "rank": "1/20",
         "interpretation": "Common-node leader, driven by EPA/PubChem screen-tier overlap."},
        {"scenario": "exclude EPA and PubChem", "evaluable_pairs": 12, "shared_genes": 0,
         "mental_ids_via_shared_genes": 0, "total_nodes": 0, "rank": "5/12",
         "interpretation": "Lead does not survive removal of the two screen sources."},
    ]
    return edges, summary


def draw(edges, summary):
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11})
    navy, teal, amber = "#17314C","#147871","#B24D19"
    fig, ax = plt.subplots(figsize=(10,5.5),dpi=150)
    fig.subplots_adjust(left=.01,right=.99,bottom=.12,top=.81)
    fig.suptitle("PBO and prallethrin share a dopamine transporter assay",
                 x=.5,y=.974,fontsize=16,color=navy,weight="bold")
    fig.text(.5,.87,"Separate active records in human-target assay AID 2283374  •  Disease links come from CTD",
             ha="center",color=navy,fontsize=11)
    ax.set(xlim=(0,1),ylim=(0,1))
    ax.axis("off")
    nodes = {
        "PBO\nCID 5794": (.105,.74,"#FFE3B7","PBO\nCID 5794"),
        "Prallethrin\nCID 9839306": (.105,.26,"#FFE3B7","Prallethrin\nCID 9839306"),
        "CYP3A4\nEntrez 1576": (.47,.89,"#CBEAE6","CYP3A4  •  P08684\nPotency 501.2 nM"),
        "Prallethrin exposure\nchange": (.84,.89,"#FFF1E6","Hypothesis\nAltered internal exposure"),
        "SLC6A3\nEntrez 6531": (.47,.63,"#CBEAE6","SLC6A3  •  Entrez 6531\nDopamine transporter"),
        "Schizophrenia\nMeSH D012559": (.84,.63,"#E7DFFA","Schizophrenia\nMeSH D012559"),
        "Common screen genes\n46 Entrez IDs": (.47,.37,"#E0ECEE","46 shared genes\nAll screening sources"),
        "Mental-disease IDs\n19 MeSH IDs": (.84,.37,"#E7DFFA","19 psychiatric terms\nvia shared genes"),
        "AOP 442 MIE 1353\nVGSC binding": (.47,.11,"#D9E8F9","AOP 442  •  Event 1353\nSodium channel binding"),
        "AOP 442 AO 402\nDecreased cognition": (.84,.11,"#D9E8F9","Event 402\nDecreased cognition"),
    }
    patches = {}
    for key,(x,y,fill,label) in nodes.items():
        text=ax.text(x,y,label,ha="center",va="center",color=navy,fontsize=11.5,
                     bbox=dict(boxstyle="round,pad=0.52",facecolor=fill,edgecolor="none"),zorder=2)
        patches[key]=text.get_bbox_patch()
    fig.canvas.draw()
    for r in edges:
        a,b=r["source"],r["target"]
        inferred=r["line_style"]=="dashed"
        col=amber if inferred else (teal if r["evidence_class"]=="derived-record" else navy)
        ax.add_patch(FancyArrowPatch(nodes[a][:2],nodes[b][:2],patchA=patches[a],patchB=patches[b],
                     arrowstyle="-|>",mutation_scale=14,linewidth=1.7,linestyle="--" if inferred else "-",
                     color=col,shrinkA=3,shrinkB=3,zorder=1))
    fig.legend(handles=[Line2D([0],[0],color=c,ls=ls,lw=2,label=l) for c,ls,l in
               [(navy,"-","Database record or curated chain"),(teal,"-","Calculated overlap"),
                (amber,"--","Proposed link")]],loc="lower center",ncol=3,frameon=False,
               bbox_to_anchor=(.5,.012),fontsize=10.5)
    FIGURE_OUT.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(FIGURE_OUT,dpi=300)
    plt.close(fig)


def event_audit() -> None:
    """Compare single-agent rat MEA annotations for the lead without inferring response direction."""
    names = ("Piperonyl butoxide", "Prallethrin")
    by_aid = {name: {} for name in names}
    with (ROOT/"data/pubchem_aop442_neuro_assays.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            name = r["chemical_name"]
            if name not in names or r["aop442_event_id"] != "1983":
                continue
            if r["aid"] in by_aid[name]:
                raise ValueError("Resolve duplicate assay or substance IDs before comparing outcomes")
            by_aid[name][r["aid"]] = r
    a, b = (by_aid[n] for n in names)
    audit = []
    for aid in sorted(a.keys() & b.keys()):
        left, right = a[aid], b[aid]
        if (any(left[k]!=right[k] for k in ("assay_name","system_organism","system_type","evidence_tier"))
                or (left["cid"],right["cid"]) != ("5794","9839306")):
            raise ValueError("Check MEA endpoint and ingredient identities")
        control = "cytotoxicity" in left["assay_name"].lower()
        outcomes = {left["activity_outcome"], right["activity_outcome"]}
        if not outcomes <= {"Active","Inactive","Inconclusive"}:
            raise ValueError("Unrecognized assay classification")
        category = ("inconclusive" if "Inconclusive" in outcomes else
                    "discordant" if len(outcomes)==2 else
                    "both active" if "Active" in outcomes else "both inactive")
        audit.append(dict(aid=aid, event_id=left["aop442_event_id"], assay=left["assay_name"],
                          species=left["system_organism"], system=left["system_type"],
                          cid_a=left["cid"], cid_b=right["cid"], sid_a=left["sid"], sid_b=right["sid"],
                          pbo=left["activity_outcome"], prallethrin=right["activity_outcome"],
                          status=category, excluded="cytotoxicity control" if control else "",
                          direction="unavailable", mixture="unavailable", mapping=left["mapping_method"],
                          url=left["source_url"]))
    write_rows(TABLES/"priority_event_audit.csv", audit)


def main() -> None:
    edges, summary = build()
    event_audit()
    write_rows(EDGE_OUT, edges)
    write_rows(SUMMARY_OUT, summary)
    draw(edges, summary)
    print(f"wrote {len(edges)} edges, {len(summary)} scenarios, {FIGURE_OUT}")


if __name__ == "__main__":
    main()
