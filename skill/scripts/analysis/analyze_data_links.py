"""Build traceable cross-database analyses from the frozen 기말고사/data extracts.

Only existing database extracts are analyzed. A co-occurring product pair is not
treated as a tested mixture, and shared annotations are not treated as synergy.
Run from any working directory with: python skill/scripts/analysis/analyze_data_links.py
"""

from __future__ import annotations

import csv
import hashlib
import textwrap
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


HERE = Path(__file__).resolve()
PROJECT = HERE.parents[3]
DATA = PROJECT / "data"
OUT = PROJECT / "experiment"
TABLES = OUT / "tables"
FIGURES = OUT / "figures"


def load(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / name, dtype=str, keep_default_na=False)


def save(frame: pd.DataFrame, name: str) -> None:
    frame.to_csv(TABLES / name, index=False, encoding="utf-8-sig")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def bool_true(series: pd.Series) -> pd.Series:
    return series.str.lower().eq("true")


def make_pair_sets(inventory: pd.DataFrame) -> tuple[dict[str, list[str]], dict[tuple[str, str], list[str]]]:
    case_chemicals: dict[str, list[str]] = defaultdict(list)
    for row in inventory.to_dict("records"):
        for case_id in row["source_case_ids"].split(","):
            case_id = case_id.strip()
            if case_id:
                case_chemicals[case_id].append(row["chemical_name"])
    pair_cases: dict[tuple[str, str], list[str]] = defaultdict(list)
    for case_id, names in case_chemicals.items():
        for a, b in combinations(sorted(set(names)), 2):
            pair_cases[(a, b)].append(case_id)
    return case_chemicals, pair_cases


def main() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    inventory = load("chemical_inventory.csv")
    aop = load("aop442_key_event_chain.csv")
    aop_genes = load("aop442_human_vgsc_targets.csv")
    pubchem = load("pubchem_aop442_neuro_assays.csv")
    chembl = load("chembl_human_target_activities.csv")
    chembl_scn = load("chembl_aop442_scn_activity_check.csv")
    ctd_chem_gene = load("ctd_human_chemical_gene_interactions.csv")
    ctd_disease = load("ctd_neuro_mental_gene_disease.csv")
    expression = load("human_neuro_expression_evidence.csv")
    gene_priority = load("human_neurotox_gene_priority.csv")
    pathway_priority = load("human_neurotox_pathway_priority.csv")
    pathway_axis = load("human_neurotox_pathway_axis_summary.csv")
    db_summary = load("database_collection_summary.csv")

    # 1) Data provenance and identifiers: preserve source IDs; CAS is the main CTD bridge.
    manifest = load("evidence_manifest.csv")
    manifest_map = {r["file"]: r for r in manifest.to_dict("records")}
    crosswalk = inventory.copy()
    crosswalk["ctd_exact_cas_records"] = crosswalk["cas"].map(ctd_chem_gene["input_cas"].value_counts()).fillna(0).astype(int)
    crosswalk["pubchem_cid_status"] = crosswalk["pubchem_identity_status"]
    crosswalk["chembl_identity_status_retained"] = crosswalk["chembl_identity_status"]
    save(crosswalk, "chemical_identifier_crosswalk.csv")

    # 2) Summarize coverage by chemical without equating records with independent experiments.
    pc_summary = pubchem.groupby("chemical_name", dropna=False).agg(
        pubchem_rows=("aid", "size"), pubchem_unique_aids=("aid", "nunique"),
        pubchem_active=("activity_outcome", lambda x: int(x.eq("Active").sum())),
        pubchem_human_target_and_system=("human_relevance_class", lambda x: int(x.eq("HUMAN_TARGET_AND_SYSTEM").sum())),
        pubchem_ke_supportive=("evidence_tier", lambda x: int(x.eq("KE_SUPPORTIVE").sum())),
    ).reset_index()
    chembl_summary = chembl.groupby("chemical_name", dropna=False).agg(
        chembl_activity_rows=("activity_id", "size"), chembl_unique_assays=("assay_chembl_id", "nunique"),
        chembl_exact_structure_rows=("identity_match_level", lambda x: int(x.isin(["exact_structure", "exact_stored_structure"]).sum())),
        chembl_active_rows=("activity_evidence_class", lambda x: int(x.isin(["active", "active_by_pchembl>=5"]).sum())),
        chembl_unique_human_genes=("gene_symbol", "nunique"),
    ).reset_index()
    ctd_by_cas = ctd_chem_gene.groupby("input_cas", dropna=False).agg(
        ctd_human_chemical_gene_rows=("entrez_gene_id", "size"), ctd_unique_genes=("entrez_gene_id", "nunique"),
        ctd_standalone_rows=("interaction_directness", lambda x: int(x.eq("standalone").sum())),
        ctd_cotreatment_rows=("interaction_directness", lambda x: int(x.eq("cotreatment").sum())),
        ctd_nested_modifier_rows=("interaction_directness", lambda x: int(x.eq("nested_modifier").sum())),
    ).reset_index().rename(columns={"input_cas": "cas"})
    summary = inventory[["chemical_name", "cas", "roles", "source_case_ids", "pubchem_identity_status", "chembl_identity_status"]].copy()
    summary = summary.merge(pc_summary, how="left", on="chemical_name", validate="one_to_one")
    summary = summary.merge(chembl_summary, how="left", on="chemical_name", validate="one_to_one")
    summary = summary.merge(ctd_by_cas, how="left", on="cas", validate="one_to_one")
    summary = summary.fillna(0)
    save(summary, "chemical_database_coverage.csv")

    # 3) Record-level evidence edges, retaining the originating database and its key.
    edges: list[dict[str, str]] = []
    for r in chembl.to_dict("records"):
        if not r["gene_symbol"]:
            continue
        edges.append({
            "chemical": r["chemical_name"], "chemical_id": r["molecule_chembl_id"],
            "chemical_id_namespace": "ChEMBL", "edge_type": "measured_activity_to_target",
            "target": r["gene_symbol"], "target_id": r["target_chembl_id"],
            "target_id_namespace": "ChEMBL", "record_id": r["activity_id"],
            "assay_id": r["assay_chembl_id"], "organism": r["target_organism"],
            "value": r["standard_value"], "unit": r["standard_units"],
            "activity_class": r["activity_evidence_class"], "identity_match": r["identity_match_level"],
            "source_url": r["source_url"],
            "interpretation": "ChEMBL assay record; activity class and identity certainty remain explicit.",
        })
    for r in pubchem.to_dict("records"):
        if not (r["human_gene_symbol"] or r["target_gene_id"]):
            continue
        edges.append({
            "chemical": r["chemical_name"], "chemical_id": r["cid"], "chemical_id_namespace": "PubChem CID",
            "edge_type": "assay_to_target_or_gene", "target": r["human_gene_symbol"],
            "target_id": r["target_gene_id"], "target_id_namespace": "Entrez Gene",
            "record_id": r["sid"], "assay_id": r["aid"], "organism": r["system_organism"],
            "value": r["activity_value_uM"], "unit": "uM", "activity_class": r["activity_outcome"],
            "identity_match": "CID recorded in source extract", "source_url": r["source_url"],
            "interpretation": f"{r['human_relevance_class']}; {r['evidence_tier']}; AOP event {r['aop442_event_id']} is a mapped assay annotation, not necessarily a direct AOP observation.",
        })
    for r in ctd_chem_gene.to_dict("records"):
        edges.append({
            "chemical": r["input_chemical"], "chemical_id": r["input_cas"],
            "chemical_id_namespace": "CAS RN", "edge_type": "curated_chemical_gene_interaction",
            "target": r["gene_symbol"], "target_id": r["entrez_gene_id"],
            "target_id_namespace": "Entrez Gene", "record_id": r["pmid"], "assay_id": "",
            "organism": r["organism"], "value": r["interaction_statement"], "unit": "",
            "activity_class": r["interaction_action"], "identity_match": "CAS RN",
            "source_url": r["source_url"],
            "interpretation": f"CTD curated; directness={r['interaction_directness']}; evidence_type={r['evidence_type']}; scope={r['evidence_scope']}.",
        })
    evidence_edges = pd.DataFrame(edges)
    save(evidence_edges, "chemical_target_evidence_edges.csv")

    # 4) Chemical -> gene -> disease is an explicit inferred bridge, not a direct chemical-disease claim.
    disease_rows = []
    ctd_disease_by_gene = {k: g for k, g in ctd_disease.groupby("gene_id", sort=False)}
    for chem_row in ctd_chem_gene.to_dict("records"):
        gid = chem_row["entrez_gene_id"]
        for disease_row in ctd_disease_by_gene.get(gid, pd.DataFrame()).to_dict("records"):
            disease_rows.append({
                "chemical": chem_row["input_chemical"], "chemical_cas": chem_row["input_cas"],
                "chemical_gene_record_pmid": chem_row["pmid"], "chemical_gene_directness": chem_row["interaction_directness"],
                "gene_symbol": chem_row["gene_symbol"], "entrez_gene_id": gid,
                "disease_name": disease_row["disease_name"], "disease_id": disease_row["disease_id"],
                "gene_disease_direct_evidence": disease_row["direct_evidence"],
                "gene_disease_pmids": disease_row["pubmed_ids"], "disease_scope": disease_row["slim_mappings"],
                "link_type": "inferred chemical -> gene -> disease evidence chain",
                "interpretation": "Two curated links; does not establish chemical-caused disease.",
            })
    disease_bridge = pd.DataFrame(disease_rows, columns=[
        "chemical", "chemical_cas", "chemical_gene_record_pmid", "chemical_gene_directness", "gene_symbol", "entrez_gene_id",
        "disease_name", "disease_id", "gene_disease_direct_evidence", "gene_disease_pmids", "disease_scope", "link_type", "interpretation",
    ])
    save(disease_bridge, "chemical_gene_disease_bridges.csv")

    # 5) Product co-occurrence candidates and overlaps. Only case IDs create the pair list.
    case_chemicals, pair_cases = make_pair_sets(inventory)
    cas_by_chemical = dict(zip(inventory["chemical_name"], inventory["cas"]))
    genes_by_cas = {cas: set(g["entrez_gene_id"]) for cas, g in ctd_chem_gene.groupby("input_cas", sort=False)}
    standalone_by_cas = {
        cas: set(g.loc[g["interaction_directness"].eq("standalone"), "entrez_gene_id"])
        for cas, g in ctd_chem_gene.groupby("input_cas", sort=False)
    }
    chembl_gene_sets = {}
    for chemical, g in chembl.groupby("chemical_name", sort=False):
        valid = g[g["identity_match_level"].isin(["exact_structure", "exact_stored_structure"])]
        chembl_gene_sets[chemical] = set(valid["gene_symbol"]) - {""}
    pubchem_event_sets = {}
    for chemical, g in pubchem.groupby("chemical_name", sort=False):
        valid = g[(g["evidence_tier"] == "KE_SUPPORTIVE") & (g["activity_outcome"] == "Active")]
        pubchem_event_sets[chemical] = set(valid["aop442_event_id"]) - {""}
    pair_rows = []
    overlap_rows = []
    for (a, b), cases in sorted(pair_cases.items()):
        cas_a, cas_b = cas_by_chemical.get(a, ""), cas_by_chemical.get(b, "")
        shared_all = genes_by_cas.get(cas_a, set()) & genes_by_cas.get(cas_b, set())
        shared_standalone = standalone_by_cas.get(cas_a, set()) & standalone_by_cas.get(cas_b, set())
        shared_chembl = chembl_gene_sets.get(a, set()) & chembl_gene_sets.get(b, set())
        shared_events = pubchem_event_sets.get(a, set()) & pubchem_event_sets.get(b, set())
        pair_rows.append({
            "chemical_a": a, "chemical_b": b, "cooccurring_case_ids": "|".join(sorted(cases),),
            "cooccurrence_case_count": len(cases), "cas_a": cas_a, "cas_b": cas_b,
            "ctd_shared_entrez_genes_all_evidence": len(shared_all),
            "ctd_shared_entrez_genes_standalone_only": len(shared_standalone),
            "chembl_shared_gene_symbols_exact_identity": len(shared_chembl),
            "pubchem_shared_active_ke_annotations": len(shared_events),
            "ctd_shared_gene_ids": "|".join(sorted(shared_all)),
            "ctd_standalone_shared_gene_ids": "|".join(sorted(shared_standalone)),
            "chembl_shared_gene_symbols": "|".join(sorted(shared_chembl)),
            "pubchem_shared_aop_event_ids": "|".join(sorted(shared_events)),
            "direct_mixture_test": "not assessed by co-occurrence or shared annotations",
            "interpretation": "Candidate-level overlap only; not evidence of a tested mixture or synergy.",
        })
        for gid in sorted(shared_all):
            gene_rows = ctd_chem_gene[ctd_chem_gene["entrez_gene_id"] == gid]
            symbols = sorted(set(gene_rows["gene_symbol"]) - {""})
            disease = ctd_disease[ctd_disease["gene_id"] == gid]
            expr = expression[expression["gene_symbol"].isin(symbols)]
            overlap_rows.append({
                "chemical_a": a, "chemical_b": b, "case_ids": "|".join(sorted(cases)),
                "entrez_gene_id": gid, "gene_symbol": "|".join(symbols),
                "standalone_evidence_in_both": str(gid in shared_standalone).lower(),
                "ctd_disease_gene_record_count": len(disease),
                "ctd_neuro_or_mental_disease_count": disease["disease_id"].nunique(),
                "human_expression_record_count": len(expr),
                "human_expression_model_classes": "|".join(sorted(set(expr["human_model_class"]) - {""})),
                "human_expression_conditions": "|".join(sorted(set(expr["condition"]) - {""})[:8]),
                "aop442_neuronal_vgsc_family_mapping": str(symbols[0] in set(aop_genes.loc[aop_genes["neuronal_relevance"].str.lower() == "true", "gene_symbol"])).lower() if symbols else "false",
                "source_note": "CTD chemical-gene overlap joined by Entrez; disease and expression rows are contextual gene evidence, not chemical-specific outcomes.",
            })
    pair_frame = pd.DataFrame(pair_rows)
    pair_frame = pair_frame.sort_values(
        ["ctd_shared_entrez_genes_standalone_only", "cooccurrence_case_count", "ctd_shared_entrez_genes_all_evidence"],
        ascending=[False, False, False], kind="stable",
    )
    save(pair_frame, "case_pair_shared_evidence.csv")
    overlap_frame = pd.DataFrame(overlap_rows)
    save(overlap_frame, "case_pair_shared_gene_details.csv")

    # 6) Link prioritized genes to pathway membership and AOP 442 family mapping.
    gene_map = gene_priority.drop_duplicates("gene_symbol").set_index("gene_symbol").to_dict("index")
    axis_rows = []
    for r in pathway_axis.to_dict("records"):
        members = [x for x in r["intersection_genes"].split("|") if x]
        for symbol in members:
            p = gene_map.get(symbol, {})
            axis_rows.append({
                "pathway_axis": r["pathway_axis"], "aop442_relation": r["aop442_relation"],
                "source": r["source"], "pathway_id": r["native"], "pathway_name": r["name"],
                "pathway_p_value": r["p_value"], "gene_symbol": symbol,
                "gene_entrez_id": p.get("entrez_gene_id", ""),
                "gene_priority_tier": p.get("priority_tier", ""), "gene_evidence_score": p.get("evidence_score", ""),
                "aop442_neuronal_vgsc_mapping": p.get("aop442_neuronal_vgsc_mapping", ""),
                "input_gene_rule": r["input_gene_rule"], "source_url": r["source_url"],
                "interpretation": "Gene is in the global pathway-enrichment intersection; p-value is not pair-specific.",
            })
    pathway_gene_links = pd.DataFrame(axis_rows)
    save(pathway_gene_links, "aop_gene_pathway_links.csv")

    # 7) Assay context matrix and exact AOP 442 chemicals/genes bridge inventory.
    assay_context = pubchem.groupby(["human_relevance_class", "activity_outcome"], dropna=False).size().rename("record_count").reset_index()
    save(assay_context, "pubchem_assay_context_counts.csv")
    aop_bridge = pubchem[[
        "chemical_name", "cid", "sid", "aid", "activity_outcome", "activity_value_uM", "activity_name",
        "target_gene_id", "human_gene_symbol", "target_is_human", "system_organism", "system_type", "system_is_human",
        "human_relevance_class", "aop442_event_id", "aop442_event_title", "evidence_tier", "ke_match_basis", "source_url",
    ]].copy()
    aop_bridge["edge_interpretation"] = "Assay row mapped to an AOP event; a keyword/phenotype mapping is not a direct chemical-to-AOP causal edge."
    save(aop_bridge, "pubchem_aop442_assay_bridge.csv")

    # 8) Record the actual join contract and row-level coverage separately.
    join_audit = pd.DataFrame([
        {"join_id": "J01", "from": "chemical_inventory", "to": "CTD chemical-gene", "key": "CAS RN", "cardinality": "one chemical to many records", "left_unique_ids": inventory["cas"].nunique(), "matched_left_ids": sum(cas in set(ctd_chem_gene["input_cas"]) for cas in inventory["cas"] if cas), "joined_rows": len(ctd_chem_gene), "caveat": "A missing CAS match is no record in this extract, not evidence of no effect."},
        {"join_id": "J02", "from": "chemical_inventory", "to": "ChEMBL activities", "key": "chemical_name and molecule_chembl_id; identity status retained", "cardinality": "one chemical to many assay records", "left_unique_ids": inventory["chemical_name"].nunique(), "matched_left_ids": chembl["chemical_name"].nunique(), "joined_rows": len(chembl), "caveat": "Candidate/stereoisomer/fragment identities are not equivalent to exact structures."},
        {"join_id": "J03", "from": "chemical_inventory", "to": "PubChem assay", "key": "CID / chemical name", "cardinality": "one chemical to many SID-AID rows", "left_unique_ids": inventory["chemical_name"].nunique(), "matched_left_ids": pubchem["chemical_name"].nunique(), "joined_rows": len(pubchem), "caveat": "Separate single-chemical assays; most target/system contexts are nonhuman."},
        {"join_id": "J04", "from": "CTD chemical-gene", "to": "CTD disease-gene", "key": "Entrez Gene ID", "cardinality": "many-to-many evidence bridge", "left_unique_ids": ctd_chem_gene["entrez_gene_id"].nunique(), "matched_left_ids": len(set(ctd_chem_gene["entrez_gene_id"]) & set(ctd_disease["gene_id"])), "joined_rows": len(disease_bridge), "caveat": "Two curated associations do not prove chemical-induced disease."},
        {"join_id": "J05", "from": "gene priority", "to": "GEO/Expression Atlas", "key": "HGNC gene symbol; Entrez retained where available", "cardinality": "gene to many study-contrast rows", "left_unique_ids": gene_priority["gene_symbol"].nunique(), "matched_left_ids": gene_priority["gene_symbol"].isin(set(expression["gene_symbol"])).sum(), "joined_rows": len(expression), "caveat": "Studies/models/contrasts are heterogeneous; DEG rows are contextual."},
        {"join_id": "J06", "from": "gene symbols", "to": "g:Profiler pathway intersections", "key": "gene symbol; pathway native ID", "cardinality": "many genes per pathway", "left_unique_ids": gene_priority["gene_symbol"].nunique(), "matched_left_ids": len(set(gene_priority["gene_symbol"]) & set(pathway_gene_links["gene_symbol"])), "joined_rows": len(pathway_gene_links), "caveat": "Enrichment used the globally selected input list and is not pair-specific."},
    ])
    save(join_audit, "join_audit.csv")

    phase_status = pd.DataFrame([
        {"objective": "1. Chemical-list database collection", "status": "exploratory_complete", "evidence": "36-chemical crosswalk; ChEMBL, PubChem, CTD, AOP extracts and per-chemical coverage", "boundary": "Coverage is bounded by frozen extracts and identity-match certainty."},
        {"objective": "2. Neurotoxicity/neuro-disease/mental-disease evidence", "status": "exploratory_complete", "evidence": "CTD chemical-gene-disease bridge; human neurotoxicity gene, expression, pathway, and AOP context", "boundary": "Indirect curated links and heterogeneous expression studies do not establish chemical-caused disease."},
        {"objective": "3. Mixture toxicity and interaction", "status": "case_selected", "evidence": "PBO and pyrethrins selected for review. No comparable mixture-versus-single-agent response matrix in current inputs", "boundary": "No synergy, additivity, antagonism, or mixture effect is estimated."},
        {"objective": "4. Cross-database association analysis and visualization", "status": "focus_figures_prepared", "evidence": "Preliminary join audit, pair-level annotation comparisons, and six exploratory figures plus three focus figures are available", "boundary": "These exploratory artifacts prepare later course work; they do not complete the full project objective or support causal/mix-effect claims."},
        {"objective": "5. Additional literature evidence", "status": "targeted_review", "evidence": "See literature_evidence.csv and candidate_review.md", "boundary": "Database-derived statements remain bounded by extracted sources."},
        {"objective": "6. Mental-disease and individual-difference bonus analyses", "status": "sensitivity_review", "evidence": "See coverage_review.md and audit_pair_diseases.csv; no person-level cohort", "boundary": "No person-level or genotype-specific effects are inferred."},
    ])
    save(phase_status, "phase_status.csv")

    # 9) Figures
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 12, "axes.labelsize": 9})
    fig, ax = plt.subplots(figsize=(9, 5.4), constrained_layout=True)
    dbp = db_summary.copy()
    dbp["rows_n"] = pd.to_numeric(dbp["rows"], errors="coerce").fillna(0)
    dbp = dbp.sort_values("rows_n").reset_index(drop=True)
    y_file = np.arange(len(dbp))
    labels = [Path(x).name.replace(".csv", "").replace("_", " ") for x in dbp["file"]]
    colors = ["#999999" if x in ("Integrated", "g:Profiler") else "#0072B2" for x in dbp["database"]]
    ax.barh(y_file, dbp["rows_n"], color=colors)
    ax.set_yticks(y_file, labels)
    ax.set_xscale("log")
    ax.set_xlabel("Extracted rows (log scale)")
    ax.set_title("Database extracts cover distinct evidence questions")
    ax.grid(axis="x", alpha=.2)
    for y, value in enumerate(dbp["rows_n"].to_numpy()):
        ax.text(max(value, 1) * 1.04, y, f"{int(value):,}", va="center", fontsize=8)
    ax.text(.99, .01, "Gray = derived/integrated output", transform=ax.transAxes, ha="right", va="bottom", fontsize=8, color="#555555")
    fig.savefig(FIGURES / "database_extract_coverage.png", dpi=300, facecolor="white")
    plt.close(fig)

    # Integration map uses only join paths actually represented by the saved extracts.
    fig, ax = plt.subplots(figsize=(14, 7.5), constrained_layout=True)
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8)
    ax.axis("off")

    def box(x: float, y: float, w: float, h: float, title: str, detail: str, fill: str = "#F1F4F7") -> None:
        rect = plt.Rectangle((x, y), w, h, facecolor=fill, edgecolor="#405060", linewidth=1.0)
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h * .66, title, ha="center", va="center", fontsize=8.7, weight="bold")
        ax.text(x + w / 2, y + h * .30, textwrap.fill(detail, width=max(18, int(w * 13))), ha="center", va="center", fontsize=7.2, color="#333333")

    def arrow(x1: float, y1: float, x2: float, y2: float, label: str, style: str = "-") -> None:
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops={"arrowstyle": "->", "lw": 1.1, "color": "#405060", "linestyle": style, "connectionstyle": "arc3,rad=0"})
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + .12, label, ha="center", va="bottom", fontsize=6.8, color="#384858", bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})

    box(.25, 6.45, 2.1, 1.0, "Chemical inventory", "36 chemicals; CAS, CID, ChEMBL ID; 111 product cases", "#E6F0FA")
    box(3.25, 6.55, 2.35, .88, "CTD chemical–gene", "CAS RN → Entrez Gene; directness retained")
    box(3.25, 5.25, 2.35, .88, "ChEMBL activity", "ChEMBL molecule ID → target ID, gene, UniProt")
    box(3.25, 3.95, 2.35, .88, "PubChem assays", "CID → SID/AID; target GeneID, organism, AOP event")
    box(6.65, 5.25, 2.3, 1.15, "Gene / target bridge", "Entrez ID + gene symbol; retain source namespace", "#E6F0FA")
    arrow(2.35, 6.95, 3.25, 6.95, "CAS RN")
    arrow(2.35, 6.85, 3.25, 5.70, "ChEMBL ID", "--")
    arrow(2.35, 6.70, 3.25, 4.40, "PubChem CID", "--")
    arrow(5.60, 6.95, 6.65, 6.10, "Entrez Gene")
    arrow(5.60, 5.70, 6.65, 5.85, "Target / UniProt")
    arrow(5.60, 4.40, 6.65, 5.55, "GeneID / event")

    box(10.05, 6.50, 3.25, .92, "CTD neuro / mental disease", "Entrez ID → disease ID; curated gene–disease evidence")
    box(10.05, 5.15, 3.25, .92, "GEO + Expression Atlas", "Gene symbol → study / contrast / human model")
    box(10.05, 3.80, 3.25, .92, "g:Profiler pathways", "Gene symbols → pathway native ID / intersection")
    arrow(8.95, 6.05, 10.05, 6.95, "Entrez ID")
    arrow(8.95, 5.82, 10.05, 5.60, "Gene symbol")
    arrow(8.95, 5.58, 10.05, 4.25, "Gene symbol")

    box(.60, 1.65, 3.2, 1.0, "AOP-Wiki AOP 442", "Event IDs: MIE 1353 → KE chain → AO 402", "#FFF4D6")
    box(5.05, 1.65, 3.35, 1.0, "VGSC family crosswalk", "SCN family mapping; gene-family interpretation, not an asserted chemical target", "#FFF4D6")
    box(10.05, 1.65, 3.25, 1.0, "Interpretive boundary", "AOP / disease / expression context supports prioritization, not mixture causality", "#F4ECEC")
    arrow(3.80, 2.15, 5.05, 2.15, "event 1353 / gene family", "--")
    arrow(8.40, 2.15, 10.05, 2.15, "context only", "--")
    ax.text(7, .78, "Solid links = extracted identifier joins   |   Dashed links = analyst crosswalk / interpretive context", ha="center", fontsize=8, color="#444444")
    ax.set_title("Database integration map and identifier joins", pad=12)
    fig.savefig(FIGURES / "database_connection_map.png", dpi=300, facecolor="white")
    plt.close(fig)

    # AOP pathway diagram follows sequence/event IDs from the AOP-Wiki extract.
    ordered = aop.sort_values("sequence", key=lambda s: pd.to_numeric(s, errors="coerce"))
    fig, ax = plt.subplots(figsize=(15, 4.5), constrained_layout=True)
    node_w, node_gap = 1.78, .26
    ax.set_xlim(0, len(ordered) * (node_w + node_gap) + .15)
    ax.set_ylim(0, 1)
    ax.axis("off")
    for idx, r in enumerate(ordered.to_dict("records")):
        x = idx * (node_w + node_gap)
        fill = "#D55E00" if r["event_type"] == "AO" else ("#E6F0FA" if r["event_type"] == "MIE" else "#F0F0F0")
        color = "white" if r["event_type"] == "AO" else "#222222"
        rect = plt.Rectangle((x, .34), node_w, .42, facecolor=fill, edgecolor="#405060", linewidth=1.1, joinstyle="round")
        ax.add_patch(rect)
        title = textwrap.fill(r["event_title"], width=22)
        ax.text(x + node_w / 2, .55, f"{r['event_type']} {r['event_id']}\n{title}", ha="center", va="center", color=color, fontsize=7.4)
        if idx < len(ordered) - 1:
            ax.annotate("", xy=(x + node_w + node_gap, .55), xytext=(x + node_w + .025, .55), arrowprops={"arrowstyle": "->", "color": "#405060", "lw": 1.1})
        # AOP-Wiki page identifiers differ from internal relationship record IDs.
        if r["ker_page_id"]:
            ax.text(x + node_w + node_gap / 2, .20, f"KER {r['ker_page_id']}", ha="center", va="center", fontsize=9, color="#405060")
    ax.set_title("AOP 442: developmental VGSC perturbation to cognitive impairment", pad=14)
    fig.savefig(FIGURES / "aop442_key_event_chain.png", dpi=300, facecolor="white")
    plt.close(fig)

    # Priority plot: score is a project triage score, not causal probability.
    gp = gene_priority.copy()
    gp["score_n"] = pd.to_numeric(gp["evidence_score"], errors="coerce").fillna(0)
    gp = gp.sort_values(["score_n", "gene_symbol"], ascending=[False, True]).head(18).sort_values("score_n")
    mapped = bool_true(gp["aop442_neuronal_vgsc_mapping"])
    fig, ax = plt.subplots(figsize=(8.2, 6.0), constrained_layout=True)
    ax.barh(gp["gene_symbol"], gp["score_n"], color=np.where(mapped, "#0072B2", "#B9C2CC"))
    ax.set_xlabel("Integrated evidence score (triage only)")
    ax.set_title("Highest-priority human neurotoxicity genes")
    ax.grid(axis="x", alpha=.2)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color="#0072B2", label="AOP 442 neuronal VGSC family mapping"),
                       plt.Rectangle((0, 0), 1, 1, color="#B9C2CC", label="Other priority genes")], frameon=False, loc="lower right", fontsize=8)
    fig.savefig(FIGURES / "human_neurotox_gene_priority.png", dpi=300, facecolor="white")
    plt.close(fig)

    # PubChem assay contexts: shows why an Active call is not automatically human target evidence.
    order = ["HUMAN_TARGET_AND_SYSTEM", "HUMAN_SYSTEM_ONLY", "NONHUMAN", "UNKNOWN"]
    outcome_order = ["Active", "Inactive", "Inconclusive", "Unspecified"]
    pivot = assay_context.pivot(index="human_relevance_class", columns="activity_outcome", values="record_count").fillna(0)
    pivot = pivot.reindex(index=order, columns=outcome_order, fill_value=0)
    fig, ax = plt.subplots(figsize=(8.5, 4.7), constrained_layout=True)
    y = np.arange(len(pivot))
    left = np.zeros(len(pivot))
    colors = {"Active": "#0072B2", "Inactive": "#B9C2CC", "Inconclusive": "#E69F00", "Unspecified": "#777777"}
    for outcome in outcome_order:
        values = pivot[outcome].to_numpy()
        ax.barh(y, values, left=left, label=outcome, color=colors[outcome])
        left += values
    ax.set_yticks(y, [x.replace("_", " ").title() for x in pivot.index])
    ax.set_xlabel("PubChem SID × AID records")
    ax.set_title("PubChem activity records by human relevance and outcome")
    ax.legend(frameon=False, ncols=4, loc="lower right")
    ax.grid(axis="x", alpha=.2)
    for yi, total in zip(y, left):
        ax.text(total + 3, yi, f"n={int(total)}", va="center", fontsize=8)
    fig.savefig(FIGURES / "pubchem_assay_human_context.png", dpi=300, facecolor="white")
    plt.close(fig)

    # Pair overlap plot retains zeros and makes the evidence-based screening set visible.
    positive_pairs = pair_frame[pd.to_numeric(pair_frame["ctd_shared_entrez_genes_standalone_only"]) > 0]
    frequent_pairs = pair_frame.sort_values(["cooccurrence_case_count", "chemical_a"], ascending=[False, True], kind="stable").head(7)
    top_pairs = pd.concat([positive_pairs, frequent_pairs]).drop_duplicates(["chemical_a", "chemical_b"]).copy()
    top_pairs["label"] = top_pairs["chemical_a"] + " + " + top_pairs["chemical_b"]
    top_pairs["label"] = top_pairs["label"].str.replace("페퍼민트오일", "Peppermint oil", regex=False)
    top_pairs = top_pairs.sort_values(["ctd_shared_entrez_genes_standalone_only", "cooccurrence_case_count", "label"], ascending=[True, True, True], kind="stable")
    top_pairs = top_pairs.iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 6.5))
    yy = np.arange(len(top_pairs))
    ax.barh(yy, pd.to_numeric(top_pairs["ctd_shared_entrez_genes_standalone_only"]), color="#0072B2", label="Shared standalone CTD genes")
    ax.set_yticks(yy, [textwrap.fill(label, width=30) for label in top_pairs["label"]])
    ax.set_xlabel("Shared Entrez Gene IDs (standalone CTD records)")
    fig.suptitle("Co-occurring product pairs with the largest shared gene annotations", y=.99)
    ax.grid(axis="x", alpha=.2)
    ax2 = ax.twiny()
    ax2.plot(pd.to_numeric(top_pairs["cooccurrence_case_count"]), yy, "o", color="#D55E00", label="Co-occurring product cases")
    ax2.set_xlabel("Co-occurring product cases")
    bar_handle = ax.containers[0]
    case_handle = ax2.lines[0]
    fig.legend([bar_handle, case_handle], ["Shared standalone CTD genes", "Co-occurring product cases"],
               frameon=False, loc="upper center", ncols=2, bbox_to_anchor=(.61, .94))
    fig.subplots_adjust(left=.30, bottom=.13, top=.82)
    fig.savefig(FIGURES / "pair_shared_gene_annotations.png", dpi=300, facecolor="white")
    plt.close(fig)

    # Figure selection and input/output hashes for auditability.
    figure_selection = pd.DataFrame([
        {"figure": "database_extract_coverage.png", "question": "Which databases contribute how many extracted records?", "input": "database_collection_summary.csv", "unit": "rows as reported by extraction summary", "selection_reason": "Communicates DB diversity and scale; log axis prevents largest exports from hiding small sources.", "caveat": "Rows are not comparable biological observations or independent experiments."},
        {"figure": "database_connection_map.png", "question": "Which identifiers connect the data sources?", "input": "chemical_inventory.csv + cross-database extracts", "unit": "chemical / assay / gene / disease / pathway IDs", "selection_reason": "Shows each actual join key and marks family-level or interpretive links as dashed.", "caveat": "A connected evidence chain is not a causal chain."},
        {"figure": "aop442_key_event_chain.png", "question": "What adverse outcome pathway defines the molecular-to-outcome hypothesis?", "input": "aop442_key_event_chain.csv", "unit": "AOP event record", "selection_reason": "Shows the ordered MIE/KE/AO chain using official event IDs.", "caveat": "AOP relationships are mechanistic framework, not chemical-specific evidence."},
        {"figure": "human_neurotox_gene_priority.png", "question": "Which human genes have the strongest integrated evidence scores?", "input": "human_neurotox_gene_priority.csv", "unit": "gene", "selection_reason": "Highlights AOP442 VGSC family mappings within the gene prioritization.", "caveat": "Score is a triage score, not causal probability."},
        {"figure": "pubchem_assay_human_context.png", "question": "How much of the assay evidence directly uses human targets/systems?", "input": "pubchem_aop442_neuro_assays.csv", "unit": "SID × AID record", "selection_reason": "Separates outcome calls from assay organism/target context.", "caveat": "Active records are heterogeneous screens and not mixture tests."},
        {"figure": "pair_shared_gene_annotations.png", "question": "Which co-occurring product pairs share curated chemical-gene annotations?", "input": "chemical_inventory.csv + CTD chemical-gene export", "unit": "co-occurring pair; shared Entrez IDs", "selection_reason": "Shows direct annotation overlap and co-occurrence without labeling it synergy.", "caveat": "CTD overlap is not a measured joint exposure; zero means no overlap in this extract."},
    ])
    from focus_figures import draw
    focus = [
        ("candidate_comparison", "How do recorded cases and CTD overlaps differ?", "candidate_assessment.csv", "cases and genes in separate panels", "Four shortlisted pairs; highlight selected case", "No mixture response"),
        ("mental_sensitivity", "Which disease IDs survive restriction?", "audit_pair_diseases.csv + audit_mental_unique_links.csv", "unique disease IDs", "Compare inclusion rules and identify genes", "Indirect links; shared publications"),
        ("human_variability", "What human variation was observed?", "human_observations.csv + literature_evidence.csv", "percent applied dose and percent of reports", "Separate dispersion and health histories", "Different cohorts; no individual risk"),
    ]
    figure_selection["role"] = "exploratory"
    for key, *fields in focus:
        figure_selection.loc[len(figure_selection)] = [key + ".png", *fields, "primary"]
    figure_selection.loc[len(figure_selection)] = ["human_survey.png","Are symptoms and cognitive scores associated with urinary 3-PBA?", "survey_estimates.csv", "score points per doubling", "Compare adjusted estimates and sensitivity", "Synthetic pyrethroid context only; no PBO attribution", "human_context"]
    figure_selection.loc[len(figure_selection)] = ["network48.png","Which overlaps survive evidence filters?", "network48.csv","gene and disease IDs","Sensitivity across all CTD-covered pairs","Missing coverage is not zero; no human effect estimate","network_review"]
    for figure,question in [('mental_network','Which paths connect the original and comparator pairs?'),('mental_overview','Which shared genes link newly covered pairs to four mental disorder terms?')]:
        figure_selection.loc[len(figure_selection)] = [figure+'.png',question,'network48_diseases.csv + expanded_paths.csv','chemical, gene, disorder nodes','Compare restricted and expanded evidence','Separate assays and disease associations, no clinical inference','network_review']
    figure_selection.loc[len(figure_selection)] = ["joint_markers.png","Do two urinary markers interact on the PHQ-9 scale?","joint_markers.csv","PHQ-9 points","Complete records and detected subset","No selected-pair attribution","human_context"]
    save(figure_selection, "figure_selection.csv")

    from audit_coverage import main as run_audit
    run_audit()
    draw(FIGURES)
    from brain_context import main as run_brain
    from human_survey import main as run_survey
    run_brain()
    run_survey()
    from network48 import main as run_network
    run_network()
    from expanded import main as run_expanded
    run_expanded()
    from human_joint import main as run_joint
    run_joint()
    file_rows = []
    for p in sorted(list(DATA.rglob("*")) + list(TABLES.glob("*.csv")) + list(FIGURES.glob("*.png")) + list(HERE.parent.glob("*.py")) + list(OUT.glob("*.md")) + list((PROJECT/"skill/scripts/collection").glob("*.py"))):
        if p.is_file() and p.name != "analysis_manifest.csv":
            file_rows.append({"relative_path": p.relative_to(PROJECT).as_posix(), "bytes": p.stat().st_size, "sha256": sha256(p)})
    pd.DataFrame(file_rows).to_csv(TABLES / "analysis_manifest.csv", index=False, encoding="utf-8-sig")

    print(f"chemicals={len(inventory)} cases={len(case_chemicals)} co-occurring_pairs={len(pair_frame)}")
    print(f"chemical-target edges={len(evidence_edges)} chemical-gene-disease bridges={len(disease_bridge)} shared-gene rows={len(overlap_frame)}")
    print(f"tables={len(list(TABLES.glob('*.csv')))} figures={len(list(FIGURES.glob('*.png')))}")


if __name__ == "__main__":
    main()
