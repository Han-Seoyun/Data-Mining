"""Rebuild the week-14 focal-pair evidence map from fixed project extracts."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


ROOT = Path(__file__).resolve().parents[3]


def rows(relative: str):
    with (ROOT / relative).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def one(records, **wanted):
    result = [r for r in records if all(r.get(k) == v for k, v in wanted.items())]
    if len(result) != 1:
        raise ValueError(f"Expected one row for {wanted}, found {len(result)}")
    return result[0]


def evidence_edges():
    assays = rows("experiment/tables/audit5_assays.csv")
    ctd = rows("data/ctd_human_chemical_gene_interactions.csv")
    pathways = rows("experiment/tables/joint_pathways.csv")
    mental = rows("experiment/tables/audit_mental_unique_links.csv")

    pbo = one(assays, chemical="Piperonyl butoxide", gene="CYP3A4", db="ChEMBL")
    pyr_cyp3a4 = one(ctd, input_chemical="Pyrethrins", gene_symbol="CYP3A4")
    pathway = one(pathways, gene="CYP3A4", reactome_id="R-HSA-211945")
    disease_rows = [r for r in mental if r["chemical"] in {"Piperonyl butoxide", "Pyrethrins"}
                    and r["disease_id"] == "MESH:D000067877" and r["standalone"] == "True"]
    expected = {
        ("Piperonyl butoxide", "CYP1A1", "1543"),
        ("Piperonyl butoxide", "CYP1A2", "1544"),
        ("Pyrethrins", "CYP2B6", "1555"),
    }
    actual = {(r["chemical"], r["gene_symbol"], r["entrez_gene_id"]) for r in disease_rows}
    if actual != expected or {r["pmids"] for r in disease_rows} != {"35663546"}:
        raise ValueError("Changed focal CTD autism paths")
    if not (pbo["origin"] == "ChEMBL:5066653" and pbo["target_species"] == "Homo sapiens"
            and pbo["value"] == "501.2" and pbo["unit"] == "nM"):
        raise ValueError("Changed human CYP3A4 activity record")
    if not (pyr_cyp3a4["organism"] == "Homo sapiens" and
            pyr_cyp3a4["interaction_action"] == "increases^expression"):
        raise ValueError("Changed pyrethrins CYP3A4 expression record")
    if pathway["accession"] != "P08684":
        raise ValueError("Changed Reactome identifier trail")

    observed = [
        dict(source="Piperonyl butoxide", target="CYP3A4", evidence_class="database-recorded",
             direction="directed", line_style="solid", relation="measured activity (= 501.2 nM)",
             source_database="ChEMBL", record_id="activity 5066653; assay CHEMBL1613886",
             source_identifier="CAS 51-03-6", target_identifier="Entrez 1576; UniProt P08684",
             species="Homo sapiens", condition="confirmatory CYP3A4 qHTS",
             source_file="experiment/tables/audit5_assays.csv", source_url=pbo["url"],
             interpretation="Observed single-chemical target record; activity type is not a mixture effect."),
        dict(source="Pyrethrins", target="CYP3A4", evidence_class="database-recorded",
             direction="directed", line_style="solid", relation="increases mRNA expression",
             source_database="CTD", record_id="chemical D011722",
             source_identifier="CAS 8003-34-7", target_identifier="Entrez 1576; UniProt P08684",
             species="Homo sapiens", condition="curated standalone expression interaction",
             source_file="data/ctd_human_chemical_gene_interactions.csv",
             source_url=pyr_cyp3a4["source_url"],
             interpretation="Observed single-chemical annotation; no matched dose or mixture endpoint."),
        dict(source="CYP3A4", target="Phase I metabolism", evidence_class="database-recorded",
             direction="directed", line_style="solid", relation="pathway membership",
             source_database="Reactome", record_id="R-HSA-211945",
             source_identifier="Entrez 1576; UniProt P08684", target_identifier="R-HSA-211945",
             species="Homo sapiens", condition="curated pathway annotation",
             source_file="experiment/tables/joint_pathways.csv",
             source_url="https://reactome.org/content/detail/R-HSA-211945",
             interpretation="Membership supplies metabolic context, not altered clearance in people."),
    ]
    for r in sorted(disease_rows, key=lambda x: (x["chemical"], x["gene_symbol"])):
        observed.extend([
            dict(source=r["chemical"], target=r["gene_symbol"], evidence_class="database-recorded",
                 direction="directed", line_style="solid", relation="human chemical-gene component of CTD disease path",
                 source_database="CTD", record_id=f"PMID {r['pmids']}",
                 source_identifier=f"CAS {r['chemical_cas']}",
                 target_identifier=f"Entrez {r['entrez_gene_id']}", species="Homo sapiens (chemical-gene source extract)",
                 condition="human chemical-gene input; standalone=True; mental_only_scope=True",
                 source_file="experiment/tables/audit_mental_unique_links.csv",
                 source_url=f"https://pubmed.ncbi.nlm.nih.gov/{r['pmids']}/",
                 interpretation="Recorded CTD path membership; not a causal gene effect."),
            dict(source=r["gene_symbol"], target="Autism spectrum disorder",
                 evidence_class="database-recorded", direction="directed", line_style="solid",
                 relation="gene-disease component of CTD disease path", source_database="CTD",
                 record_id=f"MESH:D000067877; PMID {r['pmids']}",
                 source_identifier=f"Entrez {r['entrez_gene_id']}", target_identifier="MESH:D000067877",
                 species="not separated in fixed gene-disease bridge", condition="standalone=True; mental_only_scope=True",
                 source_file="experiment/tables/audit_mental_unique_links.csv",
                 source_url=f"https://pubmed.ncbi.nlm.nih.gov/{r['pmids']}/",
                 interpretation="Association path is recorded; the shared PMID is one literature anchor, not three independent studies."),
        ])
    inferred = dict(source="Piperonyl butoxide", target="Pyrethrins", evidence_class="analyst-inferred",
                    direction="undirected", line_style="dashed",
                    relation="interaction candidate through common CYP3A4/pathway context",
                    source_database="integrated analysis", record_id="shared node CYP3A4; R-HSA-211945",
                    source_identifier="CAS 51-03-6", target_identifier="CAS 8003-34-7", species="Homo sapiens context",
                    condition="different assays and conditions; no matched human mixture endpoint",
                    source_file="experiment/tables/audit5_stable.csv|experiment/tables/joint_pathways.csv",
                    source_url="", interpretation="Hypothesis edge only; it cannot classify synergy, additivity or antagonism.")
    return observed + [inferred]


def write_table(edges, destination: Path):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(edges[0]))
        writer.writeheader()
        writer.writerows(edges)


def plot(edges, destination: Path):
    destination.parent.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    fig, ax = plt.subplots(figsize=(12.0, 7.2), dpi=200)
    fig.subplots_adjust(left=.035, right=.99, top=.90, bottom=.10)
    ax.set_xlim(-0.55, 10.3)
    ax.set_ylim(-0.4, 7.5)
    ax.axis("off")
    ax.set_title("Database-recorded paths and the analyst-inferred mixture link",
                 fontsize=16, fontweight="bold", color="#142E46", pad=14)
    ax.text(5, 7.08, "PBO + pyrethrins | identifiers, species, conditions and evidence direction",
            ha="center", fontsize=10.5, color="#415264")

    ax.text(-.15, 6.65, "A  Common metabolic node", fontsize=11, fontweight="bold", color="#142E46")
    ax.text(-.15, 2.65, "B  CTD psychiatric paths: human chemical-gene joins; gene-disease species not separated",
            fontsize=10.2, fontweight="bold", color="#142E46")
    pos = {
        "PBO_M": (0.9, 5.7), "Pyrethrins_M": (0.9, 3.8),
        "CYP3A4": (4.6, 4.75), "Phase I metabolism": (8.4, 4.75),
        "PBO_D": (0.9, 2.0), "Pyrethrins_D": (0.9, .55),
        "CYP1A1": (4.0, 2.30), "CYP1A2": (4.0, 1.60), "CYP2B6": (4.0, .65),
        "Autism spectrum disorder": (8.4, 1.47),
    }
    labels = {
        "PBO_M": "PBO\nCAS 51-03-6", "Pyrethrins_M": "Pyrethrins\nCAS 8003-34-7",
        "PBO_D": "PBO", "Pyrethrins_D": "Pyrethrins",
        "CYP3A4": "CYP3A4\nEntrez 1576 | P08684", "Phase I metabolism": "Phase I metabolism\nR-HSA-211945",
        "CYP1A1": "CYP1A1\nEntrez 1543", "CYP1A2": "CYP1A2\nEntrez 1544",
        "CYP2B6": "CYP2B6\nEntrez 1555", "Autism spectrum disorder": "Autism spectrum disorder\nMESH:D000067877",
    }
    colors = {"PBO_M": "#006CA7", "Pyrethrins_M": "#B74B00",
              "PBO_D": "#006CA7", "Pyrethrins_D": "#B74B00",
              "Autism spectrum disorder": "#106E63", "Phase I metabolism": "#106E63"}
    widths = {"PBO_M": 1.85, "Pyrethrins_M": 1.85, "PBO_D": 1.35, "Pyrethrins_D": 1.35,
              "CYP3A4": 2.05,
              "Phase I metabolism": 2.35, "CYP1A1": 1.55, "CYP1A2": 1.55,
              "CYP2B6": 1.55, "Autism spectrum disorder": 2.55}
    for node, (x, y) in pos.items():
        fill = colors.get(node, "#EAF0F4")
        text = "white" if node in colors else "#142E46"
        box = FancyBboxPatch((x-widths[node]/2, y-.34), widths[node], .68,
                             boxstyle="round,pad=0.04,rounding_size=0.09",
                             linewidth=1.4, edgecolor="#142E46", facecolor=fill, zorder=3)
        ax.add_patch(box)
        ax.text(x, y, labels[node], ha="center", va="center", color=text,
                fontsize=8.5, fontweight="bold", zorder=4)

    def arrow(a, b, color="#536A7F", rad=0, label=None, offset=(0, 0)):
        patch = FancyArrowPatch(pos[a], pos[b], arrowstyle="-|>", mutation_scale=12,
                                linewidth=1.8, color=color, connectionstyle=f"arc3,rad={rad}",
                                shrinkA=40, shrinkB=42, zorder=2)
        ax.add_patch(patch)
        if label:
            mx=(pos[a][0]+pos[b][0])/2+offset[0]; my=(pos[a][1]+pos[b][1])/2+offset[1]
            ax.text(mx,my,label,ha="center",va="center",fontsize=7.4,color=color,
                    bbox=dict(fc="white",ec="none",pad=.8),zorder=5)

    arrow("PBO_M", "CYP3A4", "#006CA7", -.08, "ChEMBL activity 5066653\n501.2 nM | human", (0,.22))
    arrow("Pyrethrins_M", "CYP3A4", "#B74B00", .08, "CTD: CYP3A4 mRNA ↑\nhuman", (0,-.20))
    arrow("CYP3A4", "Phase I metabolism", "#106E63", 0, "Reactome membership")
    arrow("PBO_D", "CYP1A1", "#006CA7", -.04)
    arrow("PBO_D", "CYP1A2", "#006CA7", .10)
    arrow("Pyrethrins_D", "CYP2B6", "#B74B00", 0)
    for gene, rad in [("CYP1A1",-.15),("CYP1A2",-.03),("CYP2B6",.14)]:
        arrow(gene, "Autism spectrum disorder", "#687B8D", rad)
    # A no-arrow bracket is deliberately used so the analyst inference cannot
    # be mistaken for another directional database relation.
    ax.plot([-.03, -.34, -.34, -.03], [5.70, 5.70, 3.80, 3.80],
            linestyle=(0, (4, 3)), linewidth=2.0, color="#B42318", zorder=1)
    ax.text(.02, 4.75, "Analyst-inferred pair edge\ncommon CYP3A4 / pathway context\nno matched human mixture endpoint",
            ha="left", va="center", fontsize=7.6, color="#B42318",
            bbox=dict(boxstyle="round,pad=.25",fc="white",ec="#B42318",lw=.8))

    handles = [
        Line2D([0],[0],color="#536A7F",lw=1.8,marker=">",markevery=[1],
               label="Solid arrow: database-recorded relation (not necessarily causal)"),
        Line2D([0],[0],color="#B42318",lw=2,ls=(0,(4,3)),
               label="Dashed, no arrow: analyst-inferred connection"),
    ]
    fig.text(.5, .078, "CTD paths share PMID 35663546; this is one literature anchor",
             ha="center", fontsize=7.8, color="#536A7F")
    fig.text(.5, .052, "The inferred edge ranks interaction potential only; it does not distinguish synergy, additivity or antagonism.",
             ha="center", fontsize=8.2, fontweight="bold", color="#142E46")
    fig.legend(handles=handles, loc="lower center", ncol=2, frameon=False,
               bbox_to_anchor=(.5, .014), fontsize=8.2)
    fig.savefig(destination, dpi=300, facecolor="white")
    plt.close(fig)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "experiment",
                        help="Output root containing tables/ and figures/.")
    args = parser.parse_args(argv)
    edges = evidence_edges()
    write_table(edges, args.out / "tables" / "week14_edges.csv")
    plot(edges, args.out / "figures" / "week14_network.png")
    print(f"edges={len(edges)} observed={sum(e['evidence_class']=='database-recorded' for e in edges)} inferred=1")


if __name__ == "__main__":
    main()
