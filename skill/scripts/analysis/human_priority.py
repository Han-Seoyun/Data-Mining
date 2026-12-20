"""Compare human-context evidence for three priority mixture candidates.

The script consumes only fixed project extracts.  Counts remain separate by
evidence type because molecular bridge counts, disease bridges, clinical
records, and ClinPGx identifiers answer different questions.
"""

from __future__ import annotations

import csv, json, hashlib
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import h5_analyze


ROOT = Path(__file__).resolve().parents[3]
TABLES = ROOT / "experiment" / "tables"
FIGURES = ROOT / "experiment" / "figures"
DATA = ROOT / "data"

PAIRS = [
    ("Piperonyl butoxide", "Prallethrin", "Molecular leader"),
    ("Piperonyl butoxide", "Pyrethrins", "Surveillance priority"),
    ("Permethrin", "Prallethrin", "Sensitivity leader"),
]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def pair_key(a: str, b: str) -> frozenset[str]:
    return frozenset((a, b))


def integer(value: str | None) -> int:
    return int(float(value or 0))


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def pgx_lookup():
    directory = DATA / "priority_pgx"
    lookup = defaultdict(list)
    rows = []
    for source in read_csv(directory / "sources.csv"):
        file = directory / source["file"]
        if hashlib.sha256(file.read_bytes()).hexdigest() != source["sha256"]:
            raise ValueError("Altered source: " + file.name)
        body = json.loads(file.read_bytes())
        key = file.stem.replace("_", " ")
        if source["source"] == "Europe PMC":
            article, = body["resultList"]["result"]
            abstract = article["abstractText"]
            if article["id"] != "21903774" or not all(v in abstract for v in
                ("rs35599367", "CYP3A4*22", "185 renal transplant", "33% lower", "Tacrolimus")):
                raise ValueError("Check tacrolimus study")
            rows.append(dict(node="CYP3A4*22 (rs35599367)",relation="tacrolimus pharmacokinetics",
                         result="185 renal transplant recipients; T carriers vs CC: 33% lower mean daily dose for same predose level",
                         scope="drug study only; no pesticide genotype comparison",source=file.name))
        elif key == "rs35599367":
            variant, = body["data"]
            if variant["symbol"] != key or variant["obsolete"]:
                raise ValueError(key)
            rows.append(dict(node=key,relation="ClinPGx intronic SNP",result=variant["id"],
                             scope="variant identity only",source=file.name))
        else:
            if source["http"]=="404" and "No results matching criteria" in file.read_text(encoding="utf8"):
                result = "no match"
            else:
                item, = body["data"]
                if item["name"].casefold() != key or source["http"]!="200":
                    raise ValueError(key)
                result = item["id"]
            lookup[key].append(dict(status=source["http"],result=result))
            rows.append(dict(node=key,relation="chemical name lookup",result=result,
                             scope="ClinPGx chemical ID only",source=file.name))
    if set(lookup) != {"warfarin","permethrin","prallethrin","pyrethrins","piperonyl butoxide"}:
        raise ValueError("Incomplete ClinPGx search")
    write_csv(TABLES/"priority_pgx.csv",rows)
    return lookup


def pgx_network_rows() -> list[dict[str, str]]:
    """Build the traceable observed/inferred edges used in panel D."""
    activities = read_csv(DATA / "chembl_human_target_activities.csv")
    activity = [row for row in activities if row["activity_id"] == "17706609"]
    pgx = read_csv(TABLES / "priority_pgx.csv")
    tacrolimus = [row for row in pgx if row["node"] == "CYP3A4*22 (rs35599367)"]
    lookups = {row["node"]: row for row in pgx if row["relation"] == "chemical name lookup"}
    if (
        len(activity) != 1
        or activity[0]["chemical_name"] != "Piperonyl butoxide"
        or activity[0]["gene_symbol"] != "CYP3A4"
        or activity[0]["target_organism"] != "Homo sapiens"
        or activity[0]["standard_type"] != "IC50"
        or activity[0]["standard_value"] != "3000.0"
        or activity[0]["standard_units"] != "nM"
        or len(tacrolimus) != 1
        or not any(r["node"] == "rs35599367" and r["result"] == "PA166157487" for r in pgx)
        or "185 renal transplant recipients" not in tacrolimus[0]["result"]
        or "33% lower mean daily dose" not in tacrolimus[0]["result"]
        or {name: lookups[name]["result"] for name in ("piperonyl butoxide", "prallethrin")}
        != {"piperonyl butoxide": "no match", "prallethrin": "no match"}
    ):
        raise ValueError("Recheck fixed CYP3A4 and ClinPGx evidence for the variability network")
    rows = [
        {
            "edge_id": "PGX01", "source": "PBO (CID 5794)", "target": "CYP3A4 (P08684)",
            "line_style": "solid", "evidence_class": "database-recorded human target",
            "species": "Homo sapiens", "condition": "ChEMBL activity 17706609; inhibition IC50 3,000 nM",
            "relation": "inhibits in a single-protein assay", "source_file": "data/chembl_human_target_activities.csv",
        },
        {
            "edge_id": "PGX02", "source": "CYP3A4*22 (rs35599367)", "target": "Tacrolimus dose requirement",
            "line_style": "solid", "evidence_class": "observed human drug pharmacogenetics",
            "species": "Homo sapiens", "condition": "185 renal transplant recipients; T carriers vs CC",
            "relation": "33% lower mean daily dose for the same predose level",
            "source_file": "data/priority_pgx/pmid21903774.json",
        },
        {
            "edge_id": "PGX03", "source": "CYP3A4 (P08684)", "target": "Parent prallethrin exposure (CID 9839306)",
            "line_style": "dashed", "evidence_class": "conditional analyst hypothesis",
            "species": "human hypothesis", "condition": "requires material CYP3A4 clearance and incomplete compensation",
            "relation": "could change internal exposure", "source_file": "experiment/tables/priority_network_edges.csv",
        },
        {
            "edge_id": "PGX04", "source": "CYP3A4*22 (rs35599367)", "target": "CYP3A4 (P08684)",
            "line_style": "solid", "evidence_class": "gene identity only",
            "species": "Homo sapiens", "condition": "ClinPGx PA166157487; gene assignment in PMID 21903774",
            "relation": "intronic variant in the gene encoding CYP3A4; no pesticide effect estimate",
            "source_file": "data/priority_pgx/rs35599367.json|data/priority_pgx/pmid21903774.json",
        },
    ]
    write_csv(TABLES / "priority_pgx_edges.csv", rows)
    return rows


def draw_pgx_network(fig, rows: list[dict[str, str]], navy: str, teal: str, blue: str) -> None:
    """Candidate-specific ClinPGx records plus a conditional bridge between the two ingredients."""
    ochre, muted = "#A54B23", "#425F74"
    by_id = {row["edge_id"]: row for row in rows}
    ax = fig.add_axes([.035, .015, .93, .175])
    ax.set(xlim=(0, 10), ylim=(0, 3.2))
    ax.axis("off")

    def node(x, y, w, h, text, face, edge=navy, size=9.5):
        patch = FancyBboxPatch(
            (x - w / 2, y - h / 2), w, h,
            boxstyle="round,pad=0.025,rounding_size=0.07",
            facecolor=face, edgecolor=edge, linewidth=1.1,
        )
        ax.add_patch(patch)
        ax.text(x, y, text, ha="center", va="center", fontsize=size,
                color=navy, weight="bold", linespacing=1.12)

    def arrow(start, end, style, colour, label_text, y_offset=0.0):
        arrow_patch = FancyArrowPatch(
            start, end, arrowstyle="-|>", mutation_scale=11,
            linewidth=1.55, color=colour,
            linestyle="--" if style == "dashed" else "-",
            connectionstyle="arc3,rad=0",
        )
        ax.add_patch(arrow_patch)
        if not label_text:
            return
        mid_x = (start[0] + end[0]) / 2
        mid_y = (start[1] + end[1]) / 2 + y_offset
        ax.text(mid_x, mid_y, label_text, ha="center", va="center", fontsize=9.0,
                color=colour, bbox=dict(fc="white", ec="none", pad=.8), linespacing=1.12)

    node(.78, 2.16, 1.42, .78, "PBO\nCID 5794", "#FBEBDC", ochre)
    node(3.49, 2.16, 1.72, .78, "CYP3A4\nP08684", "#D9EEE9", teal)
    node(6.58, 2.16, 2.22, .78, "Prallethrin exposure\nCID 9839306", "#FBEBDC", ochre)
    node(3.49, .72, 1.96, .78, "CYP3A4*22\nrs35599367", "#E8EFF5", blue)
    node(6.46, .72, 2.66, .78, "Tacrolimus dose requirement\n33% lower in T carriers", "#E8EFF5", blue, 9.0)
    arrow((1.51, 2.16), (2.61, 2.16), by_id["PGX01"]["line_style"], teal,
          "Inhibition in vitro · IC50 3,000 nM", .70)
    arrow((4.36, 2.16), (5.45, 2.16), by_id["PGX03"]["line_style"], ochre,
          "Conditional human hypothesis", .70)
    arrow((4.49, .72), (5.11, .72), by_id["PGX02"]["line_style"], blue, "")
    # An undirected, solid membership link is not a measured effect on enzyme activity.
    ax.plot([3.49,3.49], [1.14,1.75], color=blue, lw=1.45,
            ls="-" if by_id["PGX04"]["line_style"]=="solid" else "--")
    ax.text(3.36,1.44,"Variant of the gene",ha="right",va="center",fontsize=9.3,color=blue)
    ax.text(6.1,1.44,"185 renal recipients · T vs CC",ha="center",va="center",fontsize=9.3,color=blue)
    ax.text(.05,.76,"ChEMBL 17706609\nElens 2011 · PMID 21903774",va="center",fontsize=8.8,color=muted)
    ax.text(7.96,2.82,"ClinPGx name search",ha="left",va="center",fontsize=9.5,weight="bold",color=navy)
    ax.text(7.96,2.13,"PBO  no match\nPrallethrin  no match",ha="left",va="center",fontsize=9.2,color=muted,linespacing=1.28)
    ax.text(7.96,.86,"Pesticide genotype\neffects remain\nunmeasured.",ha="left",va="center",fontsize=9.5,color=muted,linespacing=1.18)
    ax.plot([.05,.50], [.05,.05], color=navy, lw=1.5)
    ax.text(.60,.05,"recorded evidence",va="center",fontsize=9.0,color=muted)
    ax.plot([2.32,2.77], [.05,.05], color=ochre,lw=1.5,ls="--")
    ax.text(2.87,.05,"conditional inference",va="center",fontsize=9.0,color=muted)


def main() -> None:
    nodes = {
        pair_key(row["a"], row["b"]): row
        for row in read_csv(TABLES / "week14_nodes.csv")
        if row["scenario"] == "all" and row["evaluable"] == "1"
    }
    diseases = {
        pair_key(row["chemical_a"], row["chemical_b"]): row
        for row in read_csv(TABLES / "audit_pair_diseases.csv")
    }
    clinical = defaultdict(list)
    for row in read_csv(DATA / "pair_human_review.csv"):
        clinical[pair_key(row["chemical_a"], row["chemical_b"])].append(row)
    papers = {
        pair_key(row["chemical_a"], row["chemical_b"]): row
        for row in read_csv(DATA / "papers48_review.csv")
    }
    trials = {
        pair_key(row["chemical_a"], row["chemical_b"]): row
        for row in read_csv(DATA / "trials48_pair_screen.csv")
    }
    rid_label = next(
        row for row in read_csv(TABLES / "audit5_labels.csv") if row["nct"] == "NCT03617926"
    )
    rid_visits = [
        row
        for row in read_csv(TABLES / "audit5_visits.csv")
        if row["nct"] == "NCT03617926" and row["arm"] == "RID Shampoo"
    ]

    clinpgx = pgx_lookup()
    pgx_edges = pgx_network_rows()

    # Build an Entrez-to-symbol map from the fixed human CTD extract.
    entrez_to_symbol: dict[str, str] = {}
    for row in read_csv(DATA / "ctd_human_chemical_gene_interactions.csv"):
        if row["entrez_gene_id"] and row["gene_symbol"]:
            entrez_to_symbol[row["entrez_gene_id"]] = row["gene_symbol"]
    for row in read_csv(DATA / "human_neurotox_gene_priority.csv"):
        if row["entrez_gene_id"] and row["gene_symbol"]:
            entrez_to_symbol[row["entrez_gene_id"]] = row["gene_symbol"]
    for row in read_csv(DATA / "pubextra_edges.csv"):
        if row["gene_id"] and row["gene_symbol"]:
            entrez_to_symbol[row["gene_id"]] = row["gene_symbol"]

    pair_gene_rows: list[dict[str, str]] = []
    set_names: dict[frozenset[str], str] = {}
    for index, (a, b, _) in enumerate(PAIRS, 1):
        key = pair_key(a, b)
        set_name = f"priority_pair_{index}"
        set_names[key] = set_name
        for entrez in nodes[key]["gene_ids"].split("|"):
            symbol = entrez_to_symbol.get(entrez)
            if symbol:
                pair_gene_rows.append(
                    {"gene_set": set_name, "gene_symbol": symbol, "definition": f"shared gene for {a} + {b}"}
                )
    pair_gene_sets = pd.DataFrame(pair_gene_rows).drop_duplicates()
    # Reuse the complete local GEO analysis functions. Redirect their one audit
    # side effect to a temporary directory so the established h5 outputs remain
    # unchanged by this focused experiment.
    original_tables = h5_analyze.TABLES
    with tempfile.TemporaryDirectory(prefix="priority-human-") as temporary:
        h5_analyze.TABLES = Path(temporary)
        try:
            brain_summary, brain_targets = h5_analyze.analyze_gse53987(pair_gene_sets)
            blood_summary, blood_targets = h5_analyze.analyze_gse251778(pair_gene_sets)
        finally:
            h5_analyze.TABLES = original_tables
    geo = pd.concat([brain_targets, blood_targets], ignore_index=True, sort=False)

    summary: list[dict[str, object]] = []
    geo_detail: list[dict[str, object]] = []
    for a, b, role in PAIRS:
        key = pair_key(a, b)
        node = nodes[key]
        shared_ids = [item for item in node["gene_ids"].split("|") if item]
        shared_symbols = sorted(
            {entrez_to_symbol[item] for item in shared_ids if item in entrez_to_symbol}
        )
        if len(shared_symbols) != len(shared_ids):
            missing = sorted(set(shared_ids) - set(entrez_to_symbol))
            raise ValueError(f"Unmapped shared Entrez IDs for {a} + {b}: {missing}")
        set_name = set_names[key]
        selected_geo = geo[
            geo["gene_sets"].fillna("").str.split("|").map(lambda values: set_name in values)
        ].copy()
        tested = set(selected_geo["gene_symbol"])
        fdr_hits = set(selected_geo.loc[selected_geo["fdr_bh"] < 0.05, "gene_symbol"])
        for record in selected_geo.sort_values(["study_id", "contrast", "gene_symbol"]).to_dict("records"):
            geo_detail.append(
                {
                    "chemical_a": a,
                    "chemical_b": b,
                    "gene_symbol": record["gene_symbol"],
                    "study_id": record["study_id"],
                    "contrast": record["contrast"],
                    "n_case": record["n_case"],
                    "n_control": record["n_control"],
                    "log2fc": record["log2fc"],
                    "p_value": record["p_value"],
                    "contrast_wide_fdr_bh": record["fdr_bh"],
                    "analysis": record["analysis"],
                    "interpretation": (
                        "contrast-wide FDR < 0.05"
                        if float(record["fdr_bh"]) < 0.05
                        else "tested; contrast-wide FDR >= 0.05"
                    ),
                }
            )

        exact_clinpgx = 0
        lookup_statuses = []
        for chemical in (a, b):
            records = clinpgx.get(chemical.casefold(), [])
            if records:
                exact = any(row["status"] == "200" for row in records)
                exact_clinpgx += int(exact)
                result = next((row["result"] for row in records if row["status"] == "200"), records[0]["result"])
                lookup_statuses.append(f"{chemical}: {'exact ID ' + result if exact else 'no match'}")
            else:
                lookup_statuses.append(f"{chemical}: not queried in fixed extract")

        disease = diseases.get(key, {})
        if not disease:
            raise ValueError(f"Missing strict disease-comparison row for {a} + {b}")
        records = clinical.get(key, [])
        paper = papers[key]
        trial = trials[key]
        summary.append(
            {
                "chemical_a": a,
                "chemical_b": b,
                "candidate_role": role,
                "shared_genes": integer(node["genes"]),
                "gene_mediated_mental_ids": integer(node["mental_ids"]),
                "strict_pair_row_present": bool(disease),
                "strict_pair_both_ctd": disease.get("both_ctd", ""),
                "broad_shared_disorders": integer(disease.get("broad_shared_count")),
                "strict_shared_disorders": integer(disease.get("strict_shared_count")),
                "strict_shared_disorder_ids": disease.get("strict_shared_ids", ""),
                "geo_shared_genes_mapped": len(shared_symbols),
                "geo_shared_genes_tested_any": len(tested),
                "geo_shared_genes_with_any_fdr_lt_0_05": len(fdr_hits),
                "geo_contrast_gene_tests": len(selected_geo),
                "geo_contrast_fdr_lt_0_05": int((selected_geo["fdr_bh"] < 0.05).sum()),
                "curated_pair_context_records": len(records),
                "curated_pair_context_record_ids": "|".join(row["record"] for row in records),
                "literature_query_total_hits": integer(paper["total_hits"]),
                "literature_returned_records": integer(paper["returned_records"]),
                "literature_keyword_human_neuro_candidates": integer(paper["keyword_human_neuro_candidates"]),
                "literature_direct_human_pair_exposure": paper["direct_human_pair_exposure"],
                "literature_direct_human_neuro_or_mental_outcome": paper["direct_human_neuro_or_mental_outcome"],
                "literature_manual_evidence_class": paper["manual_evidence_class"],
                "literature_manual_note": paper["manual_note"],
                "trial_product_label_followups": integer(trial["product_follow_up_trials"]),
                "trial_direct_pair_neuro_or_psychiatric": trial["direct_pair_neuro_or_psychiatric_trial"],
                "trial_interpretation": trial["interpretation"],
                "rid_trial_start": rid_label["start"] if key == pair_key("Piperonyl butoxide", "Pyrethrins") else "",
                "rid_first_available_label": rid_label["first_available_label"] if key == pair_key("Piperonyl butoxide", "Pyrethrins") else "",
                "rid_label_after_trial_start": rid_label["label_after_start"] if key == pair_key("Piperonyl butoxide", "Pyrethrins") else "",
                "rid_paraesthesia_assessments": len(rid_visits) if key == pair_key("Piperonyl butoxide", "Pyrethrins") else 0,
                "rid_unique_participants": integer(rid_visits[0]["n"]) if key == pair_key("Piperonyl butoxide", "Pyrethrins") else 0,
                "rid_paraesthesia_events_across_assessments": sum(integer(row["events"]) for row in rid_visits) if key == pair_key("Piperonyl butoxide", "Pyrethrins") else 0,
                "clinpgx_exact_chemical_ids": exact_clinpgx,
                "clinpgx_lookup_status": "; ".join(lookup_statuses),
                "selection_interpretation": (
                    "Highest molecular shared-node count; no direct pair human record in the fixed review."
                    if role == "Molecular leader"
                    else "Human surveillance evidence exists, but it lacks a single-agent comparator and exposed-population denominator."
                    if role == "Surveillance priority"
                    else "Leads the reduced-source sensitivity scenario; no direct pair human record in the fixed review."
                ),
            }
        )

    write_csv(TABLES / "priority_human.csv", summary)
    write_csv(TABLES / "priority_human_geo.csv", geo_detail)

    modifiers = read_csv(TABLES / "h5_nhanes_modifiers.csv")
    product = read_csv(TABLES / "nhanes_product_modifiers.csv")
    navy,teal,blue = "#15334E","#147871","#37578A"
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11,"text.color":navy})
    fig=plt.figure(figsize=(10,9.6))
    fig.suptitle("Human evidence and potential sources of individual variation",
                 fontsize=16,weight="bold",y=.982)
    fig.text(.04,.925,"A    Human disease datasets by candidate pair",weight="bold",fontsize=13)
    fig.text(.96,.925,"Diagnosis datasets; no pesticide exposure measurement",
             ha="right",fontsize=10.5,color="#425F74")
    ax=fig.add_axes([.035,.752,.93,.151])
    ax.axis("off")
    cells=[["Ingredients","CTD terms\nbroad → strict","GEO genes\ntested / shared",
            "Genes with\nBH q < 0.05","Named-pair\ncontext records"]]
    for r in (summary[0],summary[2],summary[1]):
        cells.append([r["chemical_a"].replace("Piperonyl butoxide","PBO")+" + "+r["chemical_b"].lower(),
                      f"{r['broad_shared_disorders']} → {r['strict_shared_disorders']}",
                      f"{r['geo_shared_genes_tested_any']} / {r['shared_genes']}",
                      str(r["geo_shared_genes_with_any_fdr_lt_0_05"]),str(r["curated_pair_context_records"])])
    table=ax.table(cellText=cells,colWidths=[.29,.18,.19,.17,.17],cellLoc='center',bbox=[0,0,1,1])
    table.auto_set_font_size(False)
    for (i,j),c in table.get_celld().items():
        c.set_facecolor(navy if i==0 else ("#E7EFF4" if i%2 else "#F3F7FA"))
        c.set_edgecolor("white")
        c.set_text_props(color="white" if i==0 else navy,weight="bold" if i==0 else "normal",fontsize=10.5 if i==0 else 11)
        if not j:
            c.get_text().set_ha("left")
            c.PAD=.04
        if not i:
            c.set_height(.25)
    fig.text(.04,.716,
             "CD69 and NR4A2 pass BH in depression blood for permethrin + prallethrin; "
             "GEO contrasts measure diagnosis, not exposure.",
             fontsize=10.0,color="#425F74")

    def plot_differences(rows, y, title, show_x=True):
        fig.text(.04,y+.17,title,weight="bold",fontsize=12.5)
        ax=fig.add_axes([.28,y,.52,.135])
        ax.axvline(0,ls="--",color="#7A8C9C",zorder=0)
        for i,r in enumerate(rows):
            beta=float(r["beta"])
            for method,dy,col in [("taylor",-.125,teal),("brr",.125,blue)]:
                lo,hi=[float(r[method+"_ci_"+k+"_t15"]) for k in ("low","high")]
                ax.errorbar(beta,i+dy,xerr=[[beta-lo],[hi-beta]],fmt="o" if method=="taylor" else "s",
                            color=col,capsize=3,ms=5,lw=1.7)
            ax.text(.765,i,f"q = {float(r['taylor_fdr_bh_3_tests']):.3f}",va="center")
        ax.set(ylim=(2.55,-.55),xlim=(-.45,.74),yticks=[0,1,2],
               yticklabels=["Female vs male","Age per 10 years","High school or less"])
        ax.spines[["left","top","right"]].set_visible(False)
        ax.tick_params(axis="y",length=0)
        if not show_x:
            ax.tick_params(axis="x",labelbottom=False)
    plot_differences(modifiers,.490,"B    PHQ-9 slope difference per doubling of urinary 3-PBA",False)
    plot_differences(product,.290,"C    Difference in the PHQ-9 coefficient for the 3-PBA × TCPy product")
    fig.text(.96,.638,"NHANES adults (n = 1,640)   •   95% intervals   •   BH across three Taylor tests per panel   •   ● Taylor   ■ BRR",
             ha="right",fontsize=9.2,color="#425F74")
    fig.text(.04,.202,"D    CYP3A4 variability around PBO + prallethrin",weight="bold",fontsize=12.5)
    draw_pgx_network(fig, pgx_edges, navy, teal, blue)
    fig.savefig(FIGURES/"priority_human.png",dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    main()
