"""Cross selected PBO-pyrethrins CTD genes with verified human GEO results."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
TABLES = ROOT / "experiment" / "tables"
PAIR = {"Piperonyl butoxide": "51-03-6", "Pyrethrins": "8003-34-7"}
STUDIES = {
    ("GSE53987", "Schizophrenia", "Hippocampus"): {
        "model": "brain_tissue", "n_case": 15, "n_control": 18,
        "assay": "GPL570 Affymetrix U133 Plus 2.0 microarray; RMA series matrix",
        "contrast": "postmortem hippocampus: schizophrenia versus unaffected control",
        "source": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE53987",
        "verification": "saved NCBI ESummary + 205-sample metadata; tissue-stratified Welch test and BH",
    },
    ("GSE53987", "Bipolar disorder", "Prefrontal cortex BA46"): {
        "model": "brain_tissue", "n_case": 17, "n_control": 19,
        "assay": "GPL570 Affymetrix U133 Plus 2.0 microarray; RMA series matrix",
        "contrast": "postmortem BA46: bipolar disorder versus unaffected control",
        "source": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE53987",
        "verification": "saved NCBI ESummary + 205-sample metadata; tissue-stratified Welch test and BH",
    },
    ("GSE251778", "MDD", "Peripheral whole blood"): {
        "model": "peripheral", "n_case": 80, "n_control": 89,
        "assay": "GPL20301/GPL24676 bulk RNA-seq raw counts",
        "contrast": "whole blood: major depressive disorder versus control; design ~ sex + diagnosis",
        "source": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE251778",
        "verification": "saved NCBI ESummary + 169-sample metadata; sex is fully confounded with platform",
    },
}


def joined_membership(ctd: pd.DataFrame) -> pd.DataFrame:
    selected = ctd[
        ctd["input_cas"].isin(PAIR.values())
        & ctd["interaction_directness"].eq("standalone")
    ].copy()
    selected["chemical"] = selected["input_cas"].map({v: k for k, v in PAIR.items()})
    grouped = selected.groupby("gene_symbol", as_index=False).agg(
        selected_chemicals=("chemical", lambda x: "|".join(sorted(set(x)))),
        ctd_standalone_rows=("gene_symbol", "size"),
        ctd_actions=("interaction_action", lambda x: "|".join(sorted(set(v for v in x if v)))),
    )
    grouped["pair_membership"] = grouped["selected_chemicals"].map(
        lambda x: "both" if "|" in x else "single_ingredient"
    )
    return grouped


def validate_studies(expression: pd.DataFrame) -> pd.DataFrame:
    rows = []
    relevant = expression[expression["study_id"].isin({"GSE53987", "GSE251778"})]
    observed = set(zip(relevant["study_id"], relevant["condition"], relevant["tissue_system"]))
    if observed != set(STUDIES):
        raise ValueError(f"Unexpected GEO contrast set: {observed ^ set(STUDIES)}")
    for key, spec in STUDIES.items():
        subset = relevant[
            relevant["study_id"].eq(key[0])
            & relevant["condition"].eq(key[1])
            & relevant["tissue_system"].eq(key[2])
        ]
        if subset.empty or set(subset["human_model_class"]) != {spec["model"]}:
            raise ValueError(f"Study annotation mismatch: {key}")
        rows.append({
            "study_id": key[0], "condition": key[1], "tissue_system": key[2],
            "human_model_class": spec["model"], "n_case": spec["n_case"],
            "n_control": spec["n_control"], "assay": spec["assay"],
            "verified_contrast": spec["contrast"], "source_url": spec["source"],
            "verification_basis": spec["verification"],
            "saved_significant_gene_rows": len(subset),
            "scope_note": (
                "disease-versus-control expression context; subjects were not selected "
                "by PBO or pyrethrins exposure"
            ),
        })
    return pd.DataFrame(rows)


def main() -> None:
    ctd = pd.read_csv(DATA / "ctd_human_chemical_gene_interactions.csv", dtype=str).fillna("")
    expression = pd.read_csv(DATA / "human_neuro_expression_evidence.csv", dtype=str).fillna("")
    mental = pd.read_csv(TABLES / "audit_mental_unique_links.csv", dtype=str).fillna("")
    for col in ("log2fc", "adjusted_p_value"):
        expression[col] = pd.to_numeric(expression[col], errors="raise")

    membership = joined_membership(ctd)
    validation = validate_studies(expression)
    relevant = expression[expression["study_id"].isin({"GSE53987", "GSE251778"})]
    overlap = relevant.merge(membership, on="gene_symbol", how="inner", validate="many_to_one")
    overlap = overlap[[
        "study_id", "condition", "tissue_system", "human_model_class", "gene_symbol",
        "gene_id", "log2fc", "adjusted_p_value", "selected_chemicals",
        "pair_membership", "ctd_standalone_rows", "ctd_actions", "source_url",
    ]].sort_values(
        ["human_model_class", "condition", "adjusted_p_value", "gene_symbol"],
        kind="stable",
    )
    overlap["interpretation"] = (
        "CTD standalone gene also significant in a human disease-control expression "
        "contrast; this is not chemical-exposure or mixture-effect evidence"
    )

    mental_pair = mental[mental["chemical"].isin(PAIR)].copy()
    mental_expression = relevant.merge(
        mental_pair, on="gene_symbol", how="inner",
        suffixes=("_expression", "_ctd_disease"),
    )
    mental_expression = mental_expression[[
        "study_id", "condition", "tissue_system", "gene_symbol", "log2fc",
        "adjusted_p_value", "chemical", "disease_id", "disease_name",
        "mental_only_scope", "standalone", "pmids", "source_url",
    ]].drop_duplicates().sort_values(
        ["study_id", "condition", "chemical", "disease_id", "gene_symbol"],
        kind="stable",
    )
    mental_expression["bridge_quality"] = mental_expression.apply(
        lambda r: (
            "restricted_chemical_gene_record"
            if str(r["mental_only_scope"]).lower() == "true"
            and str(r["standalone"]).lower() == "true"
            else "broad_context_only"
        ), axis=1,
    )
    mental_expression["interpretation"] = (
        "gene-level context from two source chains; does not show that either "
        "ingredient caused the psychiatric expression change"
    )

    summary = overlap.groupby(
        ["study_id", "condition", "tissue_system", "human_model_class"],
        as_index=False,
    ).agg(
        selected_pair_ctd_gene_hits=("gene_symbol", "nunique"),
        genes=("gene_symbol", lambda x: "|".join(sorted(set(x)))),
        min_adjusted_p_value=("adjusted_p_value", "min"),
        max_absolute_log2fc=("log2fc", lambda x: float(x.abs().max())),
    )
    summary = validation.merge(
        summary,
        on=["study_id", "condition", "tissue_system", "human_model_class"],
        how="left", validate="one_to_one",
    )
    summary["selected_pair_ctd_gene_hits"] = summary["selected_pair_ctd_gene_hits"].fillna(0).astype(int)
    summary["genes"] = summary["genes"].fillna("")
    summary["analysis_boundary"] = (
        "human disease context only; no participant-level insecticide exposure and "
        "no PBO-pyrethrins interaction estimate"
    )

    TABLES.mkdir(parents=True, exist_ok=True)
    validation.to_csv(TABLES / "brain_study_validation.csv", index=False)
    overlap.to_csv(TABLES / "brain_selected_pair_expression.csv", index=False)
    mental_expression.to_csv(TABLES / "brain_mental_bridge_expression.csv", index=False)
    summary.to_csv(TABLES / "brain_context_summary.csv", index=False)
    print(
        f"validated_contrasts={len(validation)}; pair_expression_rows={len(overlap)}; "
        f"mental_bridge_rows={len(mental_expression)}"
    )


if __name__ == "__main__":
    main()
