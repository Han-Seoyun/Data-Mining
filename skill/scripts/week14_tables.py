"""Compact Week-14 evidence tables calculated from saved project records."""
from __future__ import annotations

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def trace_map() -> dict[str, str]:
    """Resolve compact table codes to repository-relative evidence paths."""
    return {
        "D1": "data/chemical_inventory.csv",
        "D2": "data/database_collection_summary.csv",
        "D3": "data/aop442_key_event_chain.csv",
        "E1": "experiment/tables/audit5_assays.csv; experiment/tables/audit5_stable.csv",
        "E2": "experiment/tables/net5_string_sensitivity.csv",
        "E3": "experiment/tables/net5_pathway_source_summary.csv",
        "E4": "experiment/tables/h5_geo_contrasts.csv",
        "E5": "experiment/tables/h5_nhanes_validation.csv; experiment/tables/h5_nhanes_modifiers.csv",
        "E6": "experiment/tables/audit5_literature_unique.csv; experiment/tables/audit5_pgx.csv",
        "E7": "experiment/tables/audit_mental_unique_links.csv; experiment/tables/audit5_influence.csv",
        "E8": "experiment/tables/h5_geo_set_summary.csv; experiment/tables/h5_geo_set_results.csv",
        "E10": "experiment/tables/recheck_node_sensitivity.csv; experiment/tables/recheck_coverage.csv; experiment/tables/recheck_source_support.csv; experiment/tables/recheck_decision.csv",
        "E11": "experiment/tables/priority_assay_sensitivity.csv; experiment/tables/priority_matched_assays.csv; data/pubextra_active_targets.csv",
        "E12": "experiment/tables/priority_pathways.csv; experiment/tables/priority_pathway_summary.csv",
        "E14": "experiment/tables/priority_string.csv; experiment/tables/priority_string_mapping.csv; data/priority_string/sources.csv; data/priority_string/resolved/sources.csv",
        "E13": "experiment/tables/priority_pgx.csv; data/priority_pgx/sources.csv",
        "E9": "experiment/tables/audit5_visits.csv",
    }


def _rows(relative: str):
    path = ROOT / relative
    return list(csv.DictReader(path.read_text(encoding="utf-8-sig").splitlines()))


def _one(rows, **wanted):
    found = [row for row in rows if all(row.get(key) == value for key, value in wanted.items())]
    if len(found) != 1:
        raise ValueError(f"Expected one row for {wanted}, found {len(found)}")
    return found[0]


def tables() -> dict[str, list[list[str]]]:
    """Return report-ready facts. Every numeric cell is checked against a saved file."""
    inventory = _rows("data/chemical_inventory.csv")
    summary = _rows("data/database_collection_summary.csv")
    assays = _rows("experiment/tables/audit5_assays.csv")
    stable = _rows("experiment/tables/audit5_stable.csv")
    string = _one(_rows("experiment/tables/net5_string_sensitivity.csv"),
                  query_set="focal_shared", filter="full_functional")
    pathways = {row["library"]: row for row in
                _rows("experiment/tables/net5_pathway_source_summary.csv")}
    geo = _rows("experiment/tables/h5_geo_contrasts.csv")
    nhanes = _one(_rows("experiment/tables/h5_nhanes_validation.csv"),
                  method="Taylor linearization", term="3-PBA x TCPy")
    modifiers = _rows("experiment/tables/h5_nhanes_modifiers.csv")
    literature = _rows("experiment/tables/audit5_literature_unique.csv")
    pgx = _rows("experiment/tables/audit5_pgx.csv")

    by_db_file = {(row["database"], row["file"]): row for row in summary}
    products = len({case.strip() for row in inventory
                    for case in row["source_case_ids"].split(",") if case.strip()})
    chemicals = len(inventory)
    assay_keys = len({(r["chemical"], r["entrez"], r["origin"]) for r in assays})
    excluded_assays = sum(r["retained"] == "False" for r in assays)
    strict_pgx_misses = sum(r["result"] == "no matching chemical" for r in pgx[:4])

    lead=dict(a="Piperonyl butoxide",b="Prallethrin")
    assays_new=_one(_rows("experiment/tables/priority_assay_sensitivity.csv"),**lead)
    coverage=_rows("experiment/tables/recheck_coverage.csv")
    full=_one(coverage,scenario="all")
    common=full["fixed_cohort_pairs"]
    pgx_new=_rows("experiment/tables/priority_pgx.csv")
    no_match=sum(r["result"]=="no match" for r in pgx_new)
    pathway=_one(_rows("experiment/tables/priority_pathway_summary.csv"),background="pair",screen="full",pathway_id="hsa00980")
    mapped = _one(_rows("experiment/tables/priority_string.csv"), screen="full", network="functional",
                  channel_filter="combined_700")
    db_questions = [
        ["Database / source", "Question answered", "Saved extract", "Trace"],
        ["Product inventory", "Which ingredients co-occur?",
         f"{products} products; {chemicals} ingredients", "D1"],
        ["PubChem", "Same assay for PBO and prallethrin?",
         f"{assays_new['matched_aids']} matching AIDs; {assays_new['retained_aids']} after filters", "E11"],
        ["KEGG", "PBO + prallethrin, hsa00980?",
         f"{pathway['hits']} hits; {pathway['tests']} tests, pair background", "E12"],
        ["ClinPGx", "Exact chemical names and variant ID?",
         f"{no_match}/5 names unmatched; rs35599367 found", "E13"],
        ["CTD", "Which human genes and mental diseases connect?",
         (f"{int(by_db_file[('CTD', 'ctd_human_chemical_gene_interactions.csv')]['rows']):,} "
          f"chemical-gene; {int(by_db_file[('CTD', 'ctd_neuro_mental_gene_disease.csv')]['rows']):,} disease-gene rows"),
         "D2"],
        ["EPA, PubChem, ChEMBL", "PBO + pyrethrins assay mappings?",
         f"{len(assays)} mappings; {assay_keys} source keys",
         "E1"],
        ["AOP-Wiki", "Which events link channel binding to cognition?",
         f"{by_db_file[('AOP-Wiki', 'aop442_key_event_chain.csv')]['rows']} events in AOP 442",
         "D3"],
        ["STRING 12.5", "PBO + prallethrin, human network?",
         f"{mapped['mapped']}/{mapped['query_genes']} exact matches, {mapped['edges']} functional edges", "E14"],
        ["STRING 12.5", "PBO + pyrethrins, seven-gene network?",
         f"{string['edge_count']} functional edges; species 9606",
         "E2"],
        ["KEGG 2021 / Reactome 2022", "Which pathways link PBO and pyrethrins?",
         (f"{pathways['KEGG_2021_Human']['pathways_with_both_ingredients']}/"
          f"{pathways['KEGG_2021_Human']['tested_pathways']}; "
          f"{pathways['Reactome_2022']['pathways_with_both_ingredients']}/"
          f"{pathways['Reactome_2022']['tested_pathways']}"),
         "E3"],
        ["GEO", "Do shared genes differ in human disease tissue?",
         f"{len(geo)} contrasts; brain and blood",
         "E4"],
        ["NHANES 2013-2014", "Do biomarkers and modifiers track PHQ-9?",
         f"N={nhanes['n']}; {len(modifiers)} modifier tests",
         "E5"],
        ["Europe PMC / ClinPGx", "What human literature and PGx records exist?",
         f"{len(literature)} unique IDs; {strict_pgx_misses}/4 focal-name PGx misses",
         "E6"],
    ]

    influence = _rows("experiment/tables/audit5_influence.csv")
    baseline = _one(influence, omit_gene="", omit_pmid="")
    omit_nr3c1 = _one(influence, omit_gene="NR3C1", omit_pmid="")
    geo_set = _one(_rows("experiment/tables/h5_geo_set_summary.csv"),
                   study_id="GSE53987", contrast="hippocampus: schizophrenia vs control",
                   gene_set="expanded_shared_7")
    visits = [r for r in _rows("experiment/tables/audit5_visits.csv")
              if r["arm"] == "RID Shampoo"]

    analysis_corrections = [
        ["Attempt and problem", "Lesson and correction", "Verified result", "Trace"],
        ["Source removal changed the eligible pairs",
         f"Fix the same {common} pairs across all four screens",
         f"{full['evaluable_pairs']} of 48 eligible in full screen; {common} in all four", "E10"],
        ["STRING returned CYP27B1 for VDR",
         "Exclude the alias and unmapped XRCC6P1, query exact IDs",
         f"{mapped['mapped']} human proteins, {mapped['edges']} functional edges", "E14"],
        ["Shared hits included ambiguous targets",
         "Match human AIDs and remove ambiguous or DT40 records",
         f"{assays_new['matched_aids']} to {assays_new['retained_aids']} AIDs; PBO + prallethrin ranks {assays_new['nodes_rank']}", "E11"],
        [f"PBO + pyrethrins: {len(assays)} rows with mirrors or title conflicts",
         "Deduplicate by chemical-gene-origin; exclude title conflicts",
         f"{assay_keys} keys; {excluded_assays} rows excluded; {len(stable)} genes remain",
         "E1"],
        ["Mental terms: shared labels could imply shared genes",
         "Keep chemical-gene sides; omit one gene at a time",
         f"Common-gene terms {baseline['n_remaining']} to {omit_nr3c1['n_remaining']} without NR3C1",
         "E7"],
        ["GEO: different BH families for the surveillance pair",
         "Apply BH across every gene in each contrast",
         (f"{geo_set['tested']}/{geo_set['set_total']} tested; "
          f"{geo_set['contrast_wide_fdr_lt_0_05']} contrast-wide hits"),
         "E8"],
        ["NHANES: simple regression can miss survey design",
         "Use weights, 15 strata, 30 PSUs; check BRR",
         f"N={nhanes['n']}; interaction beta={float(nhanes['beta']):.4f}",
         "E5"],
        ["Trial visits: six 0/35 rows could be summed as 0/210",
         "Treat visits as repeated assessments of one arm",
         f"{len(visits)} visits; N={visits[0]['n']} at each visit",
         "E9"],
    ]
    return {"db_questions": db_questions, "analysis_corrections": analysis_corrections}


# These tables are data displays. The writing model supplies all captions and prose.
SUPPORT_FILES = {
    "candidate_decisions": ["experiment/tables/priority_interactions.csv",
                            "experiment/tables/recheck_node_sensitivity.csv",
                            "data/neuro_comparison/archive_review.csv", "data/pair_human_review.csv",
                            "data/neuro_comparison/study_extract.csv", "experiment/tables/priority_bliss_screen.csv"],
    "assay_comparison": ["experiment/tables/priority_assay_sensitivity.csv",
                         "experiment/tables/priority_matched_assays.csv"],
    "clinical_context": ["data/pair_human_review.csv", "data/human/psych_studies.csv",
                         "experiment/tables/audit5_visits.csv", "experiment/tables/audit5_clinical.csv",
                         "experiment/tables/priority_pgx.csv"],
}


def candidate_decisions():
    """Five purposively selected contrasts in full-screen rank order, never a top-five list."""
    crosswalk, ranks, archive, people, studies, eligibility = map(_rows, SUPPORT_FILES["candidate_decisions"])
    pbo = "Piperonyl butoxide"
    alt = _one(ranks, a="Permethrin", b="Prallethrin", scenario="without_EPA_PubChem")
    fish = _one(archive, pmid="23460558")
    review = _one(archive, pmid="35296421")
    cdc = _one(people, record="CDC MMWR 49(22) 2000")
    nets = _one(people, record="PMC9893672 Table 4")
    if (len({r["pmid"] for r in studies}) != 7 or
        fish["evidence_role"] != "animal pair observation" or
        review["evidence_role"] != "secondary evidence" or
        "no pbo-only arm" not in nets["limit"].lower() or "94" not in cdc["observation"]):
        raise ValueError("Check literature scope and study comparators")
    evidence = {
        (pbo, "Prallethrin"): "Molecular lead. Review [55]",
        ("Permethrin", "Prallethrin"): f"{alt['combined_rank_fixed12']} without EPA and PubChem [26]",
        ("Deltamethrin", pbo): "Bed nets. No PBO-only arm [16]",
        ("Lambda-cyhalothrin", pbo): "Joint exposure in fish [53]",
        (pbo, "Pyrethrins"): "Symptom surveillance [2]",
    }
    table = [["Pair", "Nodes", "Rank", "Seven-study match", "Decision evidence"]]
    for (a,b),note in evidence.items():
        row = _one(crosswalk, a=a, b=b)
        full = _one(ranks, a=a, b=b, scenario="all")
        if (row["nodes"] != full["combined_nodes"] or row["rank"] != full["combined_rank_available"]
                or row["same_contrast_pmids"] or _one(eligibility, a=a, b=b)["eligible_triplets"] != "0"):
            raise ValueError(f"Recheck evidence for {a} + {b}")
        if (a,b) == (pbo,"Prallethrin") and row["pair_index"] not in review["source_pair_indices"].split("|"):
            raise ValueError("Review identity")
        if (a,b) == ("Lambda-cyhalothrin",pbo) and row["pair_index"] != fish["source_pair_indices"]:
            raise ValueError("Fish comparison identity")
        match = {"one ingredient":row["shared_names"].replace(pbo, "PBO")+" only",
                 "split across studies":"Separate studies"}[row["overlap"]]
        table.append([f"{a} + {b}".replace(pbo,"PBO"),row["nodes"],row["rank"],match,note])
    table[1:] = sorted(table[1:], key=lambda row: int(row[2].split("/")[0]))
    return table


def comparison_tables():
    assay = _rows(SUPPORT_FILES["assay_comparison"][0])
    header = ["Pair", "Matched AIDs", "Retained AIDs", "Genes", "Terms", "Nodes", "Rank"]
    comparison = [header]
    ranked = sorted((r for r in assay if r["nodes_rank"]),
                    key=lambda r: (-int(r["nodes"]), r["a"], r["b"]))
    for row in ranked:
        rank = 1 + sum(int(other["nodes"]) > int(row["nodes"]) for other in ranked)
        if row["nodes_rank"] != f"{rank}/{len(ranked)}":
            raise ValueError("Assay-restricted rank or denominator")
        label = " + ".join(row[k].replace("Piperonyl butoxide", "PBO") for k in ("a", "b"))
        if int(row["genes"]) + int(row["mental"]) != int(row["nodes"]):
            raise ValueError("Assay-restricted node total")
        comparison.append([label, *(row[k] for k in
                           ("matched_aids", "retained_aids", "genes", "mental", "nodes", "nodes_rank"))])

    pairs, studies, visits, hospital, pgx = map(_rows, SUPPORT_FILES["clinical_context"])
    cdc = _one(pairs, record="CDC MMWR 49(22) 2000")
    net = _one(pairs, record="PMC9893672 Table 4")
    rid = [r for r in visits if r["arm"] == "RID Shampoo"]
    child = _one(studies, study_id="WagnerSchuman2015")
    injury = _one(hospital, study_id="Iyadurai2024_type")
    if (cdc["observation"] != "34 of 94 reported illness cases" or
        net["observation"] != "3 of 503 events for deltamethrin and 0 of 140 events for dual product" or
        len({r["visit"] for r in rid}) != 6 or len(rid) != 6 or
        any((r["events"], r["n"]) != ("0", "35") for r in rid) or
        not all(k in child["effect_estimate"] for k in ("aOR 2.42", "10배당", "count ratio 1.50")) or
        child["population"] != "미국 8-15세" or child["cohort_dataset"] != "NHANES 2001-2002" or
        child["contrast"] != "검출 이상 대 LOD 미만" or child["ci_p"] != "95% CI 1.06-5.57; 1.03-2.19" or
        injury["estimate"] != "Adjusted OR 2.55" or "1.31-4.97" not in injury["uncertainty"]):
        raise ValueError("Clinical comparison, denominator or CI has changed")
    searches = {r["node"]: r["result"] for r in pgx if r["relation"] == "chemical name lookup"}
    if any(searches[k] != "no match" for k in ("piperonyl butoxide", "prallethrin", "pyrethrins")):
        raise ValueError("Check candidate chemical identifiers before reporting ClinPGx coverage")
    controls = ("permethrin", "warfarin")
    if not all(searches[k].startswith("PA") for k in controls):
        raise ValueError("Recheck the ClinPGx lookup controls")
    clinical = [
        ["Source", "Comparison", "Outcome", "Result"],
        ["CDC [2]", "PBO + pyrethrins", "Neurologic signs or symptoms", "34/94 illness reports"],
        ["NHANES [11] ages 8–15", "Urinary 3-PBA, tenfold rise", "Hyperactivity / impulsivity", "Count ratio 1.50 (1.03–2.19)"],
        ["NHANES [11] ages 8–15", "3-PBA detected vs undetected", "ADHD diagnosis", "Adjusted OR 2.42 (1.06–5.57)"],
        ["Bed nets [16]", "Deltamethrin −/+ PBO", "Headache entries", "3/503 vs 0/140"],
        ["RID [17]", "Formula unverified", "Local paraesthesia", "0/35 at each of 6 visits"],
        ["Hospital [20]", "Ingestion for self-harm, type II vs I", "Admission, N=" + injury["n_total"],
         "Adjusted OR 2.55 (1.31–4.97)"],
        ["ClinPGx [34]", "PBO, prallethrin, pyrethrins", "Chemical ID", "No exact match"],
        ["Controls [34]", "Permethrin, warfarin", "Chemical ID", ", ".join(searches[k] for k in controls)],
    ]
    return {"candidate_decisions": candidate_decisions(), "assay_comparison": comparison, "clinical_context": clinical}


def report_tables():
    # Preserve all historical queries in the archive. Only current questions
    # belong in the opening table. The trial and assay panels retain their own units.
    out = tables()
    header, *rows = out["db_questions"]
    by_code = {row[-1]: row for row in rows}
    out["db_questions"] = [header] + [by_code[code] for code in
                                     ("D1", "D2", "E11", "D3", "E14", "E12", "E4", "E5")]
    # Short, evidence-linked rendering of the four checks used in the decision.
    # Preserve the eight full descriptions in experiment/tables/analysis_corrections.csv.
    primary = _one(_rows("experiment/tables/priority_assay_sensitivity.csv"),
                   a="Piperonyl butoxide", b="Prallethrin")
    coverage = _one(_rows("experiment/tables/recheck_coverage.csv"), scenario="all")
    control = _rows("experiment/tables/audit5_influence.csv")
    baseline = _one(control, omit_gene="", omit_pmid="")["n_remaining"]
    reduced = _one(control, omit_gene="NR3C1", omit_pmid="")["n_remaining"]
    string_map = _one(_rows("experiment/tables/priority_string.csv"), screen="full",
                      network="functional",channel_filter="combined_700")
    out["analysis_corrections"] = [
        ["Pitfall", "Correction", "Result", "Trace"],
        ["Changing cohort", "Fix eligible pairs", coverage["fixed_cohort_pairs"] + " across all screens", "E10"],
        ["Target ambiguity", "Restrict human AIDs", primary["matched_aids"] + " → " + primary["retained_aids"] + " AIDs", "E11"],
        ["VDR alias", "Exact STRING IDs", string_map["mapped"] + " human proteins", "E14"],
        ["Shared labels", "Omit NR3C1", f"Common-gene terms {baseline} to {reduced}", "E7"],
    ]
    return {**out, **comparison_tables()}


if __name__ == "__main__":
    import json
    print(json.dumps(tables(), ensure_ascii=False, indent=2))
