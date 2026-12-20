"""Build a compact, fail-closed fact sheet from the frozen project tables."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def _rows(root: Path, relative: str):
    path = root / relative
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _one(rows, **wanted):
    matches = [row for row in rows if all(row.get(key) == value for key, value in wanted.items())]
    if len(matches) != 1:
        raise ValueError(f"Expected one row for {wanted}, found {len(matches)}")
    return matches[0]


def _close(actual, expected, label, tolerance=5e-7):
    if not math.isclose(float(actual), expected, rel_tol=0, abs_tol=tolerance):
        raise ValueError(f"Changed {label}: {actual!r}")


def _require(condition, label):
    if not condition:
        raise ValueError(f"Changed {label}")


def unit_checks(root: Path = ROOT):
    """Resolve trial arms, database units and BH multiplicity from the actual rows."""
    from collections import Counter
    root = Path(root)
    def exp(name):
        return _rows(root, f"experiment/tables/{name}.csv")

    left = Counter(r["entrez_gene_id"] for r in _rows(root, "data/ctd_human_chemical_gene_interactions.csv")
                   if r["entrez_gene_id"])
    right = Counter(r["gene_id"] for r in _rows(root, "data/ctd_neuro_mental_gene_disease.csv") if r["gene_id"])
    shared = left.keys() & right.keys()
    joined = sum(left[g] * right[g] for g in shared)
    j04 = _one(exp("join_audit"), join_id="J04")
    actual = len(left), len(shared), joined
    _require(actual == (1313, 400, 7880) == tuple(int(j04[k]) for k in
             ("left_unique_ids", "matched_left_ids", "joined_rows")), "J04 gene ID vs row count")

    pairs = exp("expanded_pairs")
    absent = Counter(sum(int(r[col]) == 0 for col in ("genes_a", "genes_b")) for r in pairs)
    measured_zero = sum(int(r["genes_a"]) > 0 and int(r["genes_b"]) > 0 and
                        int(r["shared_genes"]) == 0 for r in pairs)
    _require(len(right)==3510 and absent=={0:20, 1:26, 2:2} and measured_zero==2,
             "CTD disease-side unique IDs and pair-level missingness")
    lead_scores = {}
    fixed = [r for r in exp("recheck_node_sensitivity") if r["fixed12"] == "1"]
    ties = []
    for cond in ("all", "without_PubChem", "without_EPA", "without_EPA_PubChem"):
        cohort = [r for r in fixed if r["scenario"] == cond]
        lead = _one(cohort, a="Piperonyl butoxide", b="Prallethrin")
        score = int(lead["combined_nodes"])
        scores = [int(r["combined_nodes"]) for r in cohort]
        rank = 1 + sum(x > score for x in scores)
        _require(len(cohort) == 12 and lead["combined_rank_fixed12"] == f"{rank}/12", "fixed ranks")
        lead_scores[cond] = {"nodes":score,"rank":rank}
        ties.append(scores.count(score))
    _require(ties == [1, 1, 1, 8], "number of pairs at the lead pair's rank")

    contrasts = exp("h5_geo_contrasts")
    families = {"GSE53987": 20848, "GSE251778": 16333}
    _require(Counter(r["study_id"] for r in contrasts) == {"GSE53987": 9, "GSE251778": 1}
             and all(int(r["tested_genes"]) == families[r["study_id"]] and
                     r["fdr_family"].startswith("all ") and "contrast" in r["fdr_family"]
                     for r in contrasts), "BH families by GEO contrast")
    hit = _one(exp("priority_human"), chemical_a="Piperonyl butoxide", chemical_b="Prallethrin")
    _require((hit["geo_shared_genes_tested_any"], hit["shared_genes"],
              hit["geo_shared_genes_with_any_fdr_lt_0_05"]) == ("45", "46", "0"), "lead GEO coverage")
    assay = _one(_rows(root, "data/chembl_human_target_activities.csv"), activity_id="17706609")
    direct = {k:assay[k] for k in ("activity_id", "chemical_name", "assay_chembl_id", "gene_symbol",
              "target_organism", "standard_type", "standard_relation", "standard_value", "standard_units", "bao_label")}
    _require(tuple(direct.values()) == ("17706609", "Piperonyl butoxide", "CHEMBL3887280",
             "CYP3A4", "Homo sapiens", "IC50", "=", "3000.0", "nM", "single protein format")
             and "inhibition" in assay["assay_description"].lower(), "direct CYP3A4 assay")
    paths = [r for r in exp("expanded_paths") if r["chemical_a"] == "Piperonyl butoxide" and
             r["chemical_b"] == "Pyrethrins" and r["common_gene"] == "True"]
    expanded = {"Autism Spectrum Disorder":"CYP2B6", "Schizophrenia":"NR3C1"}
    for name, gene in expanded.items():
        _require({r["chemical"] for r in paths if r["disease"] == name and r["symbol"] == gene}
                 == {"Piperonyl butoxide", "Pyrethrins"}, "shared gene in expanded set")
    return {"J04 [24]":dict(input_unique_entrez=len(left), disease_unique_entrez=len(right),
                              matched_unique_entrez=len(shared), joined_rows=joined),
            "PBO + prallethrin, fixed 12 pairs [26]":lead_scores,
            "mapping [26]":dict(observed=len(pairs), evaluable=absent[0], one_side_missing=absent[1],
                               both_sides_missing=absent[2], evaluable_zero_overlap=measured_zero),
            "ties [26]":ties, "BH families [32]":families, "direct assay [28]":direct,
            "expanded PBO + pyrethrins [27]":expanded}


def build_facts(root: Path = ROOT) -> dict[str, str]:
    """Calculate critical claims and reject changed inputs before Solar sees them."""
    root = Path(root)

    ranking = _one(
        _rows(root, "experiment/tables/audit5_ranking.csv"),
        a="Piperonyl butoxide", b="Pyrethrins",
    )
    expected = {
        "cases": 8, "lift": 3.4823529411764707, "p": 0.0001984105600479478,
        "q": 0.12499865283020711, "ctd": 0, "shared_genes": 7,
        "jaccard": 0.056910569105691054,
    }
    for key, value in expected.items():
        _close(ranking[key], value, f"focal ranking {key}")
    _require(ranking["shared_genes_rank"] == "12/20" and ranking["jaccard_rank"] == "13/20",
             "focal rank denominators")

    influence = _rows(root, "experiment/tables/audit5_influence.csv")
    baseline = _one(influence, omit_gene="", omit_pmid="")
    nr3c1 = _one(influence, omit_gene="NR3C1", omit_pmid="")
    _require((baseline["n_remaining"], nr3c1["n_remaining"]) == ("9", "3"),
             "NR3C1 common-gene mental-term sensitivity")

    links = _rows(root, "experiment/tables/audit_mental_unique_links.csv")
    sides = {}
    for chemical in ("Piperonyl butoxide", "Pyrethrins"):
        for disease in ("Autism Spectrum Disorder", "Schizophrenia"):
            sides[(chemical, disease)] = sorted({r["gene_symbol"] for r in links
                if r["chemical"] == chemical and r["disease_name"] == disease and r["standalone"] == "True"})
    expected_sides = {
        ("Piperonyl butoxide", "Autism Spectrum Disorder"): ["CYP1A1", "CYP1A2"],
        ("Pyrethrins", "Autism Spectrum Disorder"): ["CYP2B6"],
        ("Piperonyl butoxide", "Schizophrenia"): ["IL1B"],
        ("Pyrethrins", "Schizophrenia"): ["AKT1", "CASP4"],
    }
    _require(sides == expected_sides, "CTD chemical-gene-disease sides")

    summary = _one(_rows(root, "experiment/tables/h5_geo_set_summary.csv"),
                   study_id="GSE53987", contrast="hippocampus: schizophrenia vs control",
                   gene_set="expanded_shared_7")
    _require((summary["set_total"], summary["tested"], summary["missing"],
              summary["nominal_p_lt_0_05"], summary["contrast_wide_fdr_lt_0_05"]) ==
             ("7", "7", "0", "2", "0"), "GEO shared-seven denominator and hits")
    geo = _rows(root, "experiment/tables/h5_geo_set_results.csv")
    shared = [r for r in geo if r["study_id"] == "GSE53987"
              and r["contrast"] == "hippocampus: schizophrenia vs control"
              and r["gene_set"] == "expanded_shared_7"]
    nominal = sorted({r["gene_symbol"] for r in shared if float(r["p_value"]) < 0.05})
    _require(nominal == ["CD40", "REV3L"], "GEO nominal shared-seven genes")
    rev_shared = _one(shared, gene_symbol="REV3L")
    rev_original = _one([r for r in geo if r["study_id"] == "GSE53987"
                         and r["contrast"] == "hippocampus: schizophrenia vs control"
                         and r["gene_set"] == "original_12"], gene_symbol="REV3L")
    _close(rev_shared["fdr_bh"], 0.34114166116550726, "REV3L contrast-wide q")
    _close(rev_original["set_fdr_bh"], 0.003666129640818962, "REV3L original-12 q")

    survey = _rows(root, "experiment/tables/h5_nhanes_validation.csv")
    for method,low,high in [("Taylor linearization",-0.077,0.132), ("16-replicate BRR",-0.079,0.134)]:
        row = _one(survey, method=method, term="3-PBA x TCPy")
        _require((row["n"],row["strata"],row["psu"]) == ("1640","15","30"), "NHANES primary design")
        _close(row["beta"], 0.027268269802881773, "NHANES interaction beta")
        for key, bound in (("ci_low_t15",low),("ci_high_t15",high)):
            _close(row[key], bound, method+" "+key, tolerance=0.0005)
    modifiers = _rows(root,"experiment/tables/h5_nhanes_modifiers.csv")
    _require(len(modifiers)==3 and {r["modifier"] for r in modifiers}=={"sex","age","education"},
             "NHANES modifier family")
    for row in modifiers:
        _require(row["n"]=="1640" and all(float(row[m+"_ci_low_t15"]) < 0 < float(row[m+"_ci_high_t15"])
                 for m in ("taylor","brr")), "NHANES modifier intervals")
    _close(min(float(r["taylor_fdr_bh_3_tests"]) for r in modifiers),0.2859122804938321,
           "NHANES minimum modifier q")
    product_modifiers = _rows(root, "experiment/tables/nhanes_product_modifiers.csv")
    _require(len(product_modifiers)==3 and {r["modifier"] for r in product_modifiers}=={"sex","age","education"},
             "NHANES exploratory product modifier family")
    for row in product_modifiers:
        _require(row["n"]=="1640" and row["design_df"]=="15" and
                 row["term"] == "3-PBA x TCPy x " + row["modifier"] and
                 all(float(row[m+"_ci_low_t15"]) < 0 < float(row[m+"_ci_high_t15"]) for m in ("taylor","brr")),
                 "NHANES exploratory product modifier intervals")
    _close(min(float(r["taylor_fdr_bh_3_tests"]) for r in product_modifiers),0.3784239702,
           "NHANES exploratory product modifier minimum q")
    detected = _one(_rows(root, "experiment/tables/joint_markers.csv"),
                    model="Detected", term="3-PBA x TCPy")
    _require((detected["n"], detected["below_pba"], detected["below_tcpy"]) == ("1448", "0", "0"),
             "NHANES both-detected continuous model")

    human = _one(_rows(root, "data/pair_human_review.csv"),
                 chemical_a="Deltamethrin", chemical_b="Piperonyl butoxide")
    _require("dual product" in human["observation"] and "no PBO-only arm" in human["limit"],
             "bed-net arms")
    hospital = _one(_rows(root, "experiment/tables/audit5_clinical.csv"), study_id="Iyadurai2024_type")
    _require(hospital["n_total"] == "379" and hospital["estimate"] == "Adjusted OR 2.55"
             and "PMC11670549" in hospital["source_url"], "South India hospital source")

    sensitivity = _rows(root, "experiment/tables/recheck_node_sensitivity.csv")
    lead_scenarios = {name: _one(sensitivity, a="Piperonyl butoxide", b="Prallethrin", scenario=name)
                      for name in ("all", "without_PubChem", "without_EPA", "without_EPA_PubChem")}
    _require(tuple(lead_scenarios[name]["combined_nodes"] for name in lead_scenarios) ==
             ("65", "50", "65", "0"), "lead source-removal node counts")
    _require(tuple(lead_scenarios[name]["combined_rank_fixed12"] for name in lead_scenarios) ==
             ("1/12", "1/12", "1/12", "5/12"), "lead source-removal fixed ranks")

    # A repeated AID can have several target annotations. Count distinct IDs.
    matched = [r for r in _rows(root,"experiment/tables/priority_matched_assays.csv")
               if (r["a"],r["b"])==("Piperonyl butoxide","Prallethrin")]
    kept = [r for r in matched if not r["exclude"]]
    _require((len({r["aid"] for r in matched}),len({r["aid"] for r in kept}),
              len({r["gene_id"] for r in kept}))==(57,48,31),"lead assay denominators")
    example = _one(kept,aid="2283374")
    _require(tuple(example[k] for k in ("cid_a","cid_b","gene_id","symbol","organism"))==
             ("5794","9839306","6531","SLC6A3","Homo sapiens"),"AID 2283374 human target")
    edge = _one(_rows(root,"experiment/tables/priority_network_edges.csv"),
                source_database="CTD",record_id="PMID 16762269")
    _require((edge["source_identifier"],edge["target_identifier"])==("Entrez 6531","MESH:D012559"),
             "SLC6A3 disease annotation")
    tissue = _rows(root,"experiment/tables/priority_human_geo.csv")
    hits = [r for r in tissue if float(r["contrast_wide_fdr_bh"]) < .05]
    _require(len(hits)==2 and {r["gene_symbol"] for r in hits}=={"CD69","NR4A2"}
             and all((r["chemical_a"],r["chemical_b"],r["study_id"])==
                     ("Permethrin","Prallethrin","GSE251778") for r in hits),
             "GEO alternative-pair blood discoveries")
    lead_rows = [r for r in tissue if (r["chemical_a"],r["chemical_b"])==("Piperonyl butoxide","Prallethrin")]
    _require(len({r["gene_symbol"] for r in lead_rows})==45 and
             len({(r["study_id"],r["contrast"]) for r in lead_rows})==10, "lead GEO coverage")

    string = _rows(root, "experiment/tables/priority_string.csv")
    full_string = {row["channel_filter"]: row for row in string
                   if row["screen"] == "full" and row["network"] == "functional"}
    _require((full_string["combined_700"]["mapped"], full_string["combined_700"]["edges"],
              full_string["nontext_support"]["edges"], full_string["experimental_support"]["edges"],
              full_string["experimental_700"]["edges"]) == ("44", "120", "115", "68", "18"),
             "STRING channel counts")
    physical = _one(string, screen="full", network="physical", channel_filter="combined_700")
    _require(physical["edges"] == "26", "STRING physical edges")

    pathways = _rows(root, "experiment/tables/priority_pathway_summary.csv")
    kegg = _one(pathways, library="KEGG_2021_Human", background="pair", screen="full")
    reactome = _one(pathways, library="Reactome_2022", background="pair", screen="full")
    _require((kegg["n"], kegg["selected"], kegg["pathway_size"], kegg["hits"], kegg["tests"]) ==
             ("133", "46", "9", "8", "218"), "KEGG denominators")
    _close(kegg["q"], 0.06356286144223937, "KEGG pair/full q")
    _require((reactome["n"], reactome["selected"], reactome["pathway_size"], reactome["hits"], reactome["tests"]) ==
             ("133", "46", "11", "10", "612"), "Reactome denominators")
    _close(reactome["q"], 0.05968761676890856, "Reactome pair/full q")

    strict = _one(pathways,library="KEGG_2021_Human",background="pair",screen="strict")
    project = _one(pathways,library="KEGG_2021_Human",background="project",screen="full")
    _require((strict["n"],strict["selected"],project["n"],project["selected"])==
             ("133","31","1321","46"),"KEGG sensitivity backgrounds")
    _close(strict["q"],0.003303842096462422,"KEGG strict q")
    _close(project["q"],3.31900413474195e-06,"KEGG project q",tolerance=1e-10)

    chembl = _one(_rows(root, "data/chembl_human_target_activities.csv"), activity_id="5066653")
    _require(chembl["standard_type"] == "Potency" and chembl["standard_value"] == "501.2"
             and "Inhibitors and Substrates" in chembl["assay_description"], "ChEMBL 5066653 direction boundary")

    facts = {
        "selection_[23]": "PBO+pyrethrins: 8/111 products; lift 3.482; p=0.0001984; BH q=0.125 across 630 pairs, so q>0.05.",
        "surveillance_[25] [26]": "PBO+pyrethrins only. Standalone CTD shared genes=0; expanded=7, rank 12/20; Jaccard=7/123, rank 13/20.",
        "mental_sensitivity_[27]": "PBO+pyrethrins common-gene mental terms are 9 at baseline and 3 after omitting NR3C1. Do not write 12 to 9.",
        "CTD_sides_[27]": "Standalone CTD only. Autism: PBO-CYP1A1/CYP1A2, pyrethrins-CYP2B6. Schizophrenia: PBO-IL1B, pyrethrins-AKT1/CASP4.",
        "GEO_[32]": "PBO+pyrethrins schizophrenia hippocampus shared set: 7/7 tested; nominal p<0.05 for CD40 and REV3L; contrast-wide discoveries=0.",
        "REV3L_[32]": "REV3L original-12 exploratory q=0.00367; primary 20,848-gene contrast-wide q=0.341. Keep the families separate.",
        "NHANES_[33]": "N=1,640; 3-PBAxTCPy beta=0.0273, Taylor CI crosses 0. Both-detected N=1,448 keeps continuous log2 concentrations, not binary detection.",
        "bed_net_[16]": "Arms are deltamethrin alone and deltamethrin+PBO; pyrethrins and a PBO-only arm are absent; 3/503 vs 0/140 are event counts.",
        "hospital_[20]": "South India deliberate single-pyrethroid ingestion cohort N=379; type-II admission OR=2.55. Cite PMC11670549 as [20], not bed-net [16].",
        "lead_sensitivity_[26]": "PBO+prallethrin full/PubChem-removed/EPA-removed/both-removed nodes=65/50/65/0; fixed ranks=sole first, sole first, sole first, tied 5/12.",
        "STRING_[30]": "Lead 46 genes, 44 mapped; functional edges=120, non-text=115, experimental>0=68, experimental>=0.700=18; physical edges=26.",
        "pathways_[31]": "Pair background n=133, selected=46. KEGG pathway size=9, hits=8, tests=218, q=0.0636. Reactome size=11, hits=10, tests=612, q=0.0597.",
        "ChEMBL_[28]": "Activity 5066653: CYP3A4 active Potency=501.2 nM in an inhibitors-and-substrates assay; the saved row does not establish direction.",
        "decision": "Select PBO+prallethrin for common-node follow-up [26]. Permethrin+prallethrin leads after removing EPA and PubChem. Keep PBO+pyrethrins for symptom surveillance. Human synergy and psychiatric causation remain unresolved.",
    }
    encoded = json.dumps(facts, ensure_ascii=False, separators=(",", ":"))
    _require(len(encoded) <= 3000, "fact-sheet size")
    return facts


if __name__ == "__main__":
    print(json.dumps(build_facts(), ensure_ascii=False, indent=2))
