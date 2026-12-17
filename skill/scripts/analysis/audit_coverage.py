"""Audit chemical evidence coverage and bounded psychiatric/variability context.

This audit uses only the fixed extracts already present in ``data`` and the
identifier-based bridge table created by ``analyze_data_links.py``.  It does
not infer absence of effect from a missing record and does not estimate a
mixture effect or individual susceptibility.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
TABLES = ROOT / "experiment" / "tables"


def text_list(values: pd.Series) -> str:
    items = sorted({str(value).strip() for value in values.dropna() if str(value).strip()})
    return "|".join(items)


def coverage_class(row: pd.Series) -> str:
    sources = int(row["database_count_with_records"])
    standalone = int(row["ctd_standalone_rows"]) > 0
    human_assay = int(row["chembl_unique_human_genes"]) > 0 or int(row["pubchem_human_target_and_system"]) > 0
    if sources == 3 and standalone and human_assay:
        return "broad_with_human_assay_context"
    if sources >= 2 and (standalone or human_assay):
        return "multi_database_but_incomplete"
    if sources >= 1:
        return "sparse_or_context_limited"
    return "no_matching_record_in_fixed_extracts"


def handling_rule(row: pd.Series) -> str:
    cls = row["coverage_class"]
    if cls == "broad_with_human_assay_context":
        return "retain; review identity, assay direction, species, dose and directness before interpretation"
    if cls == "multi_database_but_incomplete":
        return "retain with missing-source flag; do not compare raw record counts across databases"
    if cls == "sparse_or_context_limited":
        return "exploratory only; require targeted identity/source retrieval before candidate-level conclusion"
    return "coverage gap; exclude from comparative ranking, but do not treat as evidence of no biological effect"


def build_coverage() -> pd.DataFrame:
    frame = pd.read_csv(TABLES / "chemical_database_coverage.csv", keep_default_na=False)
    count_fields = [
        "pubchem_rows", "pubchem_unique_aids", "pubchem_active",
        "pubchem_human_target_and_system", "pubchem_ke_supportive",
        "chembl_activity_rows", "chembl_unique_assays", "chembl_exact_structure_rows",
        "chembl_active_rows", "chembl_unique_human_genes",
        "ctd_human_chemical_gene_rows", "ctd_unique_genes", "ctd_standalone_rows",
        "ctd_cotreatment_rows", "ctd_nested_modifier_rows",
    ]
    for field in count_fields:
        frame[field] = pd.to_numeric(frame[field], errors="coerce").fillna(0).astype(int)
    frame["pubchem_has_records"] = frame["pubchem_rows"] > 0
    frame["chembl_has_records"] = frame["chembl_activity_rows"] > 0
    frame["ctd_has_records"] = frame["ctd_human_chemical_gene_rows"] > 0
    frame["database_count_with_records"] = frame[
        ["pubchem_has_records", "chembl_has_records", "ctd_has_records"]
    ].sum(axis=1)
    frame["has_direct_human_context"] = (
        (frame["pubchem_human_target_and_system"] > 0) | (frame["chembl_unique_human_genes"] > 0)
    )
    frame["has_ctd_standalone_evidence"] = frame["ctd_standalone_rows"] > 0
    frame["coverage_class"] = frame.apply(coverage_class, axis=1)
    frame["missing_sources"] = frame.apply(
        lambda row: "|".join(
            source
            for source, present in [
                ("PubChem", row["pubchem_has_records"]),
                ("ChEMBL", row["chembl_has_records"]),
                ("CTD", row["ctd_has_records"]),
            ]
            if not present
        ),
        axis=1,
    )
    frame["handling_rule"] = frame.apply(handling_rule, axis=1)
    frame["absence_interpretation"] = "zero means no matching record in the fixed extract, not no effect"
    return frame


def build_mental_disorder_audit(coverage: pd.DataFrame) -> pd.DataFrame:
    bridges = pd.read_csv(TABLES / "chemical_gene_disease_bridges.csv", dtype=str).fillna("")
    mental = bridges[bridges["disease_scope"].str.contains("Mental disorder", case=False, na=False)].copy()
    mental["standalone"] = mental["chemical_gene_directness"].eq("standalone")
    mental["chemical"] = mental["chemical_cas"].map(coverage.set_index("cas")["chemical_name"])
    assert mental["chemical"].notna().all()
    mental["mental_only_scope"] = ~mental["disease_scope"].str.contains("Nervous system disease", case=False)
    keys = ["chemical", "chemical_cas", "disease_id", "disease_name", "gene_symbol", "entrez_gene_id", "mental_only_scope"]
    detail = mental.groupby(keys).agg(standalone=("standalone","any"), pmids=("gene_disease_pmids",text_list)).reset_index()
    detail.to_csv(TABLES / "audit_mental_unique_links.csv", index=False)
    pairs = pd.read_csv(TABLES / "case_pair_shared_evidence.csv")
    covered = set(coverage.loc[coverage["has_ctd_standalone_evidence"], "chemical_name"])
    records = []
    for pair in pairs.itertuples():
        a, b = pair.chemical_a, pair.chemical_b
        row = dict(chemical_a=a, chemical_b=b, both_ctd=a in covered and b in covered)
        for label, subset in [("broad", detail), ("strict", detail[detail.standalone & detail.mental_only_scope])]:
            def diseases(name):
                return set(subset.loc[subset.chemical == name, "disease_id"])
            shared = diseases(a) & diseases(b)
            row[label + "_shared_count"] = len(shared) if row["both_ctd"] else None
            row[label + "_shared_ids"] = "|".join(sorted(shared))
        records.append(row)
    pd.DataFrame(records).to_csv(TABLES / "audit_pair_diseases.csv", index=False)
    mental["strict_id"] = mental["disease_id"].where(mental["standalone"] & mental["mental_only_scope"])
    grouped = mental.groupby(["chemical", "chemical_cas"], dropna=False).agg(
        strict_disorders=("strict_id","nunique"),
        mental_bridge_rows=("disease_id", "size"),
        standalone_mental_bridge_rows=("standalone", "sum"),
        mental_disorder_count=("disease_id", "nunique"),
        mental_context_gene_count=("entrez_gene_id", "nunique"),
        mental_disorders=("disease_name", text_list),
        mental_context_genes=("gene_symbol", text_list),
        gene_disease_pmids=("gene_disease_pmids", text_list),
    ).reset_index()
    base = coverage[["chemical_name", "cas", "coverage_class"]].rename(
        columns={"chemical_name": "chemical", "cas": "chemical_cas"}
    )
    result = base.merge(grouped, on=["chemical", "chemical_cas"], how="left")
    numeric = ["strict_disorders", "mental_bridge_rows", "standalone_mental_bridge_rows", "mental_disorder_count", "mental_context_gene_count"]
    result[numeric] = result[numeric].fillna(0).astype(int)
    result[["mental_disorders", "mental_context_genes", "gene_disease_pmids"]] = result[
        ["mental_disorders", "mental_context_genes", "gene_disease_pmids"]
    ].fillna("")
    result["interpretation"] = (
        "chemical-gene and gene-disease records joined by Entrez ID; this is a hypothesis bridge, "
        "not evidence that the chemical causes or modifies the mental disorder"
    )
    return result


def build_variability_context(coverage: pd.DataFrame) -> pd.DataFrame:
    interactions = pd.read_csv(DATA / "ctd_human_chemical_gene_interactions.csv", dtype=str).fillna("")
    # A deliberately bounded screening panel. Membership flags possible ADME or
    # receptor-regulation follow-up; it is not variant or susceptibility evidence.
    prefixes = ("CYP", "UGT", "SULT", "GST", "NAT", "ABCB", "ABCC", "ABCG", "SLCO")
    exact_regulators = {"NR1I2", "PPARA", "PPARD", "PPARG"}
    interactions["variability_context_gene"] = interactions["gene_symbol"].map(
        lambda value: value.startswith(prefixes) or value in exact_regulators
    )
    context = interactions[interactions["variability_context_gene"]].copy()
    context["standalone"] = context["interaction_directness"].eq("standalone")
    context["input_chemical"] = context["input_cas"].map(coverage.set_index("cas")["chemical_name"])
    assert context["input_chemical"].notna().all()
    grouped = context.groupby(["input_chemical", "input_cas"], dropna=False).agg(
        adme_regulation_rows=("gene_symbol", "size"),
        standalone_adme_regulation_rows=("standalone", "sum"),
        adme_regulation_gene_count=("gene_symbol", "nunique"),
        adme_regulation_genes=("gene_symbol", text_list),
        supporting_pmids=("pmid", text_list),
    ).reset_index()
    base = coverage[["chemical_name", "cas", "coverage_class"]].rename(
        columns={"chemical_name": "input_chemical", "cas": "input_cas"}
    )
    result = base.merge(grouped, on=["input_chemical", "input_cas"], how="left")
    numeric = ["adme_regulation_rows", "standalone_adme_regulation_rows", "adme_regulation_gene_count"]
    result[numeric] = result[numeric].fillna(0).astype(int)
    result[["adme_regulation_genes", "supporting_pmids"]] = result[
        ["adme_regulation_genes", "supporting_pmids"]
    ].fillna("")
    result["individual_level_data_present"] = False
    result["missing_individual_dimensions"] = "genotype|age|sex|pregnancy|comorbidity|co-medication|exposure history"
    result["interpretation"] = (
        "ADME/regulation annotation is a follow-up lead only; the fixed extracts contain no genotype-stratified "
        "or person-level response data and cannot estimate individual susceptibility"
    )
    return result


def main() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    coverage = build_coverage()
    mental = build_mental_disorder_audit(coverage)
    variability = build_variability_context(coverage)
    coverage.to_csv(TABLES / "audit_chemical_coverage.csv", index=False)
    mental.to_csv(TABLES / "audit_mental_disorder_bridges.csv", index=False)
    variability.to_csv(TABLES / "audit_variability_context.csv", index=False)
    candidates = pd.read_csv(TABLES / "candidate_assessment.csv")
    pairs = pd.read_csv(TABLES / "case_pair_shared_evidence.csv")
    keys = ["chemical_a","chemical_b"]
    joined = candidates.merge(pairs, on=keys, validate="one_to_one")
    if len(joined) != len(candidates) or not (joined.decision == "selected_case").sum() == 1:
        raise ValueError("Review candidate selection")
    for left, right in zip(candidates.columns[2:6], ["cooccurrence_case_count", "ctd_shared_entrez_genes_standalone_only", "chembl_shared_gene_symbols_exact_identity", "pubchem_shared_active_ke_annotations"]):
        if not joined[left].equals(joined[right]):
            raise ValueError("Review stale evidence: " + left)
    print(
        f"chemicals={len(coverage)}; no_record={sum(coverage['database_count_with_records'].eq(0))}; "
        f"mental_context={sum(mental['mental_bridge_rows'].gt(0))}; "
        f"variability_context={sum(variability['adme_regulation_rows'].gt(0))}"
    )


if __name__ == "__main__":
    main()
