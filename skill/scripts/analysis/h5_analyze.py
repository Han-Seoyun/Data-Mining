"""H5: full GEO reanalysis and independent NHANES complex-survey checks.

All inputs are local. Run ``h5_collect.py`` once to download fixed GEO/HGNC
snapshots; this script then reruns without network access.
"""
from __future__ import annotations

import csv
import gzip
import math
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import linalg, stats


ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
H5 = DATA / "h5"
TABLES = ROOT / "experiment" / "tables"
FIGURES = ROOT / "experiment" / "figures"
PAIR_CAS = {"Piperonyl butoxide": "51-03-6", "Pyrethrins": "8003-34-7"}
COLORS = {"all": "#5B6770", "target": "#D55E00", "taylor": "#0072B2", "brr": "#009E73"}


def bh_fdr(p: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg adjusted p-values, preserving missing values."""
    values = np.asarray(p, dtype=float)
    out = np.full(values.shape, np.nan)
    ok = np.isfinite(values)
    valid = values[ok]
    if not len(valid):
        return out
    order = np.argsort(valid, kind="stable")
    ranked = valid[order]
    adjusted = np.minimum.accumulate((ranked * len(ranked) / np.arange(1, len(ranked) + 1))[::-1])[::-1]
    restored = np.empty_like(adjusted)
    restored[order] = np.minimum(adjusted, 1.0)
    out[ok] = restored
    return out


def geo_metadata(path: Path) -> pd.DataFrame:
    """Read sample metadata from a GEO series-matrix gzip."""
    fields: dict[str, list[list[str]]] = {}
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if line.startswith("!series_matrix_table_begin"):
                break
            if not line.startswith("!Sample_"):
                continue
            row = next(csv.reader([line], delimiter="\t"))
            fields.setdefault(row[0], []).append(row[1:])
    accessions = fields["!Sample_geo_accession"][0]
    result = pd.DataFrame({
        "sample": accessions,
        "title": fields["!Sample_title"][0],
        "source": fields["!Sample_source_name_ch1"][0],
    })
    for values in fields.get("!Sample_characteristics_ch1", []):
        key = values[0].split(":", 1)[0].strip().lower()
        result[key] = [v.split(":", 1)[1].strip() if ":" in v else v for v in values]
    return result


def geo_expression(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, sep="\t", comment="!", index_col=0, compression="gzip")
    frame.index = frame.index.astype(str)
    return frame.apply(pd.to_numeric, errors="raise")


def gpl570_annotation() -> pd.DataFrame:
    with gzip.open(H5 / "GPL570.annot.gz", "rt", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if line.startswith("!platform_table_begin"):
                break
        annot = pd.read_csv(handle, sep="\t", low_memory=False)
    annot = annot[~annot["ID"].astype(str).str.startswith("!")][["ID", "Gene symbol"]].dropna()
    # Exclude probes mapped to multiple genes; one probe must represent one gene.
    annot = annot[~annot["Gene symbol"].str.contains("///", regex=False)]
    annot["ID"] = annot["ID"].astype(str)
    return annot.drop_duplicates("ID")


def target_gene_sets() -> pd.DataFrame:
    rows: list[dict[str, str]] = []
    joint = pd.read_csv(TABLES / "joint_links.csv")
    for gene in joint["gene"]:
        rows.append({"gene_set": "original_12", "gene_symbol": gene,
                     "definition": "the 12-gene union used in the earlier focal-pair expression lookup"})
    for gene in joint.loc[joint["shared"].astype(str).str.lower().eq("true"), "gene"]:
        rows.append({"gene_set": "expanded_shared_7", "gene_symbol": gene,
                     "definition": "shared by PBO and pyrethrins after CTD/EPA/PubChem/ChEMBL expansion"})
    ctd = pd.read_csv(DATA / "ctd_human_chemical_gene_interactions.csv", dtype=str).fillna("")
    ctd = ctd[ctd["input_cas"].isin(PAIR_CAS.values()) & ctd["interaction_directness"].eq("standalone")]
    for gene in sorted(set(ctd["gene_symbol"]) - {""}):
        rows.append({"gene_set": "ctd_standalone_66", "gene_symbol": gene,
                     "definition": "66 standalone human CTD genes for either focal ingredient"})
    mental = pd.read_csv(TABLES / "audit_mental_unique_links.csv", dtype=str).fillna("")
    mental = mental[
        mental["chemical"].isin(PAIR_CAS)
        & mental["mental_only_scope"].str.lower().eq("true")
        & mental["standalone"].str.lower().eq("true")
    ]
    for gene in sorted(set(mental["gene_symbol"]) - {""}):
        rows.append({"gene_set": "restricted_mental_bridge", "gene_symbol": gene,
                     "definition": "standalone CTD chemical-gene record linked to mental-only disease term"})
    out = pd.DataFrame(rows).drop_duplicates().sort_values(["gene_set", "gene_symbol"])
    out.to_csv(TABLES / "h5_gene_sets.csv", index=False)
    return out


def fit_matrix(y: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    """Vectorized OLS for columns of y; returns effect, SE, p and residual df."""
    inv = np.linalg.inv(x.T @ x)
    beta = inv @ x.T @ y
    residual = y - x @ beta
    df = x.shape[0] - x.shape[1]
    sigma2 = np.sum(residual * residual, axis=0) / df
    se = np.sqrt(np.maximum(sigma2 * inv[1, 1], 0))
    effect = beta[1]
    t_value = np.divide(effect, se, out=np.zeros_like(effect), where=se > 0)
    p = 2 * stats.t.sf(np.abs(t_value), df)
    return effect, se, p, df


def analyze_gse53987(gene_sets: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    path = H5 / "GSE53987_series_matrix.txt.gz"
    meta = geo_metadata(path)
    expression = geo_expression(path)
    if set(expression.columns) != set(meta["sample"]):
        raise ValueError("GSE53987 sample metadata/expression mismatch")
    # GEO describes RMA processing, but the submitted matrix is on a positive
    # linear scale (median ~59; maximum >30,000). Convert to log2 before OLS.
    raw_values = expression.to_numpy()
    scale_audit = {
        "study_id": "GSE53987", "submitted_min": float(np.min(raw_values)),
        "submitted_median": float(np.median(raw_values)),
        "submitted_p99": float(np.quantile(raw_values, .99)),
        "submitted_max": float(np.max(raw_values)),
        "geo_processing_note": "RMA; brain regions normalized separately",
        "decision_rule": "log2 once only when submitted maximum exceeds 100",
        "transformation": "none",
    }
    if raw_values.max() > 100:
        if expression.to_numpy().min() <= 0:
            raise ValueError("Cannot log2-transform non-positive GSE53987 values")
        expression = np.log2(expression)
        scale_audit["transformation"] = "log2 submitted positive values once"
    if expression.to_numpy().max() > 20:
        raise ValueError("GSE53987 scale remains inconsistent after scale decision")
    pd.DataFrame([scale_audit]).to_csv(TABLES / "h5_geo_scale_audit.csv", index=False)
    annot = gpl570_annotation()
    common = expression.index.intersection(annot["ID"])
    long = expression.loc[common].join(annot.set_index("ID"), how="inner")
    genes = long.groupby("Gene symbol", sort=True)[expression.columns].mean()
    target_map = gene_sets.groupby("gene_symbol")["gene_set"].agg(lambda x: "|".join(sorted(set(x)))).to_dict()

    for col in ["age", "pmi", "ph", "rin"]:
        meta[col] = pd.to_numeric(meta[col], errors="raise")
    meta["sex_female"] = meta["gender"].str.upper().eq("F").astype(float)
    meta["condition"] = meta["disease state"].str.lower()
    meta["tissue_label"] = meta["tissue"]

    summaries, targets = [], []
    for tissue in sorted(meta["tissue_label"].unique()):
        tissue_meta = meta[meta["tissue_label"].eq(tissue)]
        controls = tissue_meta[tissue_meta["condition"].eq("control")]
        for condition in ["bipolar disorder", "major depressive disorder", "schizophrenia"]:
            cases = tissue_meta[tissue_meta["condition"].eq(condition)]
            selected = pd.concat([controls, cases], ignore_index=True)
            selected["case"] = selected["condition"].eq(condition).astype(float)
            covariates = selected[["age", "sex_female", "pmi", "ph", "rin"]].astype(float)
            covariates = (covariates - covariates.mean()) / covariates.std(ddof=0)
            x = np.column_stack([np.ones(len(selected)), selected["case"], covariates])
            if np.linalg.matrix_rank(x) != x.shape[1]:
                raise ValueError(f"Rank-deficient GSE53987 design: {tissue} / {condition}")
            y = genes[selected["sample"]].T.to_numpy()
            effect, se, p, df = fit_matrix(y, x)
            fdr = bh_fdr(p)
            result = pd.DataFrame({
                "gene_symbol": genes.index, "log2fc": effect, "standard_error": se,
                "p_value": p, "fdr_bh": fdr,
            })
            result["gene_sets"] = result["gene_symbol"].map(target_map).fillna("")
            target = result[result["gene_sets"].ne("")].copy()
            contrast = f"{tissue}: {condition} vs control"
            target.insert(0, "contrast", contrast)
            target.insert(0, "study_id", "GSE53987")
            target["n_case"] = len(cases)
            target["n_control"] = len(controls)
            target["residual_df"] = df
            target["analysis"] = "gene-mean RMA expression; OLS adjusted age, sex, PMI, pH, RIN; BH within contrast"
            targets.append(target)
            summaries.append({
                "study_id": "GSE53987", "contrast": contrast, "tissue": tissue,
                "condition": condition, "n_case": len(cases), "n_control": len(controls),
                "tested_genes": len(result), "fdr_lt_0_05": int((fdr < .05).sum()),
                "target_genes_tested": len(target), "target_fdr_lt_0_05": int((target["fdr_bh"] < .05).sum()),
                "normalization": "GEO submitted RMA series matrix; log2 transformed; unique-gene probes averaged",
                "model": "OLS: case + age + sex + PMI + pH + RIN",
                "fdr_family": "all tested genes within this tissue-condition contrast",
            })
    return pd.DataFrame(summaries), pd.concat(targets, ignore_index=True)


def hgnc_mapping() -> pd.DataFrame:
    hgnc = pd.read_csv(H5 / "hgnc_complete_set.txt", sep="\t", dtype=str, low_memory=False)
    out = hgnc[["symbol", "ensembl_gene_id"]].dropna().copy()
    out["ensembl_gene_id"] = out["ensembl_gene_id"].str.split(".").str[0]
    return out.drop_duplicates("ensembl_gene_id")


def analyze_gse251778(gene_sets: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    meta_parts = []
    for platform in ["GPL20301", "GPL24676"]:
        part = geo_metadata(H5 / f"GSE251778-{platform}_series_matrix.txt.gz")
        part["platform"] = platform
        part["count_column"] = part["title"].str.extract(r"-(\d+)$", expand=False) + "_rna"
        meta_parts.append(part)
    meta = pd.concat(meta_parts, ignore_index=True)
    counts = pd.read_csv(H5 / "GSE251778_Mokhtari_rna_counts.csv.gz", compression="gzip", index_col=0)
    gene_id = counts.pop("gene_ID").astype(str).str.split(".").str[0]
    counts.index = gene_id
    if set(meta["count_column"]) != set(counts.columns):
        raise ValueError("GSE251778 metadata/count columns do not match")
    counts = counts[meta["count_column"]]
    libraries = counts.sum(axis=0)
    cpm = counts.divide(libraries, axis=1) * 1_000_000
    keep = cpm.ge(1).sum(axis=1).ge(10)
    # Median-ratio normalization, calculated across retained genes.
    retained = counts.loc[keep].astype(float)
    positive = retained.replace(0, np.nan)
    geom = np.exp(np.log(positive).mean(axis=1, skipna=True))
    ratios = retained.divide(geom.replace(0, np.nan), axis=0)
    size_factor = ratios.replace([np.inf, -np.inf], np.nan).median(axis=0)
    normalized = retained.divide(size_factor, axis=1)
    y = np.log2(normalized + 0.5).T.to_numpy()
    meta["case"] = meta["group"].str.upper().eq("MDD").astype(float)
    meta["female_platform"] = meta["sex"].str.upper().eq("FEMALE").astype(float)
    x = np.column_stack([np.ones(len(meta)), meta["case"], meta["female_platform"]])
    effect, se, p, df = fit_matrix(y, x)
    fdr = bh_fdr(p)
    result = pd.DataFrame({
        "ensembl_gene_id": retained.index, "log2fc": effect,
        "standard_error": se, "p_value": p, "fdr_bh": fdr,
    }).merge(hgnc_mapping(), on="ensembl_gene_id", how="left", validate="one_to_one")
    target_map = gene_sets.groupby("gene_symbol")["gene_set"].agg(lambda x: "|".join(sorted(set(x)))).to_dict()
    result["gene_sets"] = result["symbol"].map(target_map).fillna("")
    target = result[result["gene_sets"].ne("")].copy()
    target.insert(0, "contrast", "Peripheral whole blood: MDD vs control")
    target.insert(0, "study_id", "GSE251778")
    target["n_case"] = int(meta["case"].sum())
    target["n_control"] = int((1 - meta["case"]).sum())
    target["residual_df"] = df
    target["analysis"] = "raw counts; CPM filter; median-ratio normalization; log2 count OLS adjusted sex/platform; BH within contrast"
    summary = pd.DataFrame([{
        "study_id": "GSE251778", "contrast": "Peripheral whole blood: MDD vs control",
        "tissue": "Peripheral whole blood", "condition": "major depressive disorder",
        "n_case": int(meta["case"].sum()), "n_control": int((1 - meta["case"]).sum()),
        "tested_genes": len(result), "fdr_lt_0_05": int((fdr < .05).sum()),
        "target_genes_tested": len(target), "target_fdr_lt_0_05": int((target["fdr_bh"] < .05).sum()),
        "normalization": "raw counts; CPM>=1 in >=10 samples; median-ratio size factors; log2(count+0.5)",
        "model": "OLS: MDD + sex/platform (perfectly confounded)",
        "fdr_family": "all retained Ensembl genes in the MDD-control contrast",
    }])
    return summary, target.rename(columns={"symbol": "gene_symbol"})


def survey_frame() -> pd.DataFrame:
    adults = pd.read_csv(DATA / "human" / "nhanes_2013_adults.csv")
    tcpyr = pd.read_csv(DATA / "human" / "joint" / "tcpyr.csv")
    frame = adults.merge(tcpyr, on="SEQN", how="left", validate="one_to_one", indicator=True)
    if not frame["_merge"].eq("both").all():
        raise ValueError("NHANES extracts do not join one-to-one")
    frame["URDCPMLC"] = frame["URDCPMLC"].mask(frame["URDCPMLC"].abs() < 1e-60, 0)
    items = frame[[f"DPQ0{i}0" for i in range(1, 10)]]
    frame["phq9"] = items.where(items.isin(range(4))).sum(axis=1, min_count=9)
    valid = (
        frame["RIDAGEYR"].ge(20) & frame["phq9"].notna()
        & frame["DMDEDUC2"].isin(range(1, 6)) & frame["RIAGENDR"].isin([1, 2])
        & frame[["WTSC2YR", "URXOPM", "URXCPM", "URXUCR"]].gt(0).all(axis=1)
        & frame[["URDOPMLC", "URDCPMLC", "SDMVSTRA", "SDMVPSU"]].notna().all(axis=1)
    )
    return frame.loc[valid].copy()


def survey_design(frame: pd.DataFrame, modifier: str | None = None) -> tuple[np.ndarray, list[str]]:
    w = frame["WTSC2YR"].to_numpy()
    z = np.log2(frame[["URXOPM", "URXCPM"]].to_numpy())
    pba, tcpy = (z - np.average(z, axis=0, weights=w)).T
    age = (frame["RIDAGEYR"].to_numpy() - 50) / 10
    female = frame["RIAGENDR"].eq(2).to_numpy(float)
    education = np.column_stack([frame["DMDEDUC2"].eq(j).to_numpy(float) for j in range(2, 6)])
    columns = [np.ones(len(frame)), pba, tcpy, pba * tcpy, age, female,
               np.log2(frame["URXUCR"].to_numpy()), *education.T]
    names = ["Intercept", "3-PBA", "TCPy", "3-PBA x TCPy", "Age (10 years)", "Female",
             "log2 urinary creatinine", "Education 2", "Education 3", "Education 4", "Education 5"]
    if modifier == "sex":
        columns.append(pba * female); names.append("3-PBA x female")
    elif modifier == "age":
        columns.append(pba * age); names.append("3-PBA x age (10 years)")
    elif modifier == "education":
        lower = frame["DMDEDUC2"].isin([1, 2, 3]).to_numpy(float)
        columns.append(pba * lower); names.append("3-PBA x high-school-or-less")
    return np.column_stack(columns), names


def weighted_fit(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> np.ndarray:
    return np.linalg.solve(x.T @ (w[:, None] * x), x.T @ (w * y))


def survey_covariances(frame: pd.DataFrame, x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    y = frame["phq9"].to_numpy()
    w = frame["WTSC2YR"].to_numpy()
    beta = weighted_fit(x, y, w)
    bread = np.linalg.inv(x.T @ (w[:, None] * x))
    influence = (w * (y - x @ beta))[:, None] * (x @ bread)
    inf = pd.DataFrame(influence)
    inf["stratum"] = frame["SDMVSTRA"].to_numpy()
    inf["psu"] = frame["SDMVPSU"].to_numpy()
    psu = inf.groupby(["stratum", "psu"], sort=True).sum(numeric_only=True)
    taylor = np.zeros((x.shape[1], x.shape[1]))
    for _, block in psu.groupby(level=0):
        values = block.to_numpy()
        centered = values - values.mean(axis=0)
        taylor += len(values) / (len(values) - 1) * centered.T @ centered

    strata = sorted(frame["SDMVSTRA"].unique())
    hadamard = linalg.hadamard(16)[:, 1:16]
    replicates = []
    for row in hadamard:
        replicate_w = np.zeros(len(frame))
        for j, stratum in enumerate(strata):
            mask = frame["SDMVSTRA"].eq(stratum)
            psus = sorted(frame.loc[mask, "SDMVPSU"].unique())
            if len(psus) != 2:
                raise ValueError("BRR requires two PSUs per stratum")
            chosen = psus[0] if row[j] > 0 else psus[1]
            selected = mask & frame["SDMVPSU"].eq(chosen)
            replicate_w[selected] = 2 * frame.loc[selected, "WTSC2YR"]
        replicates.append(weighted_fit(x, y, replicate_w))
    replicated = np.asarray(replicates)
    centered = replicated - beta
    brr = centered.T @ centered / len(replicated)
    return beta, taylor, brr


def analyze_nhanes() -> tuple[pd.DataFrame, pd.DataFrame]:
    frame = survey_frame()
    x, names = survey_design(frame)
    beta, taylor, brr = survey_covariances(frame, x)
    previous = pd.read_csv(TABLES / "joint_markers.csv")
    previous = previous[previous["model"].eq("Product")].set_index("term")
    tcrit = stats.t.ppf(.975, 15)
    rows = []
    for method, covariance in [("Taylor linearization", taylor), ("16-replicate BRR", brr)]:
        for term in ["3-PBA", "TCPy", "3-PBA x TCPy"]:
            i = names.index(term)
            se = math.sqrt(covariance[i, i])
            ref = float(previous.loc[term, "beta"])
            rows.append({
                "method": method, "term": term, "n": len(frame), "strata": 15, "psu": 30,
                "beta": beta[i], "standard_error": se,
                "ci_low_t15": beta[i] - tcrit * se, "ci_high_t15": beta[i] + tcrit * se,
                "reference_beta_joint_markers": ref, "absolute_beta_difference": abs(beta[i] - ref),
                "weight": "WTSC2YR", "design": "SDMVSTRA strata; SDMVPSU clusters",
            })
    validation = pd.DataFrame(rows)

    modifiers = []
    for modifier in ["sex", "age", "education"]:
        mx, mnames = survey_design(frame, modifier)
        mbeta, mtaylor, mbrr = survey_covariances(frame, mx)
        term = mnames[-1]
        i = len(mnames) - 1
        se_t = math.sqrt(mtaylor[i, i]); se_b = math.sqrt(mbrr[i, i])
        p = 2 * stats.t.sf(abs(mbeta[i] / se_t), 15)
        modifiers.append({
            "modifier": modifier, "term": term, "n": len(frame), "beta": mbeta[i],
            "taylor_se": se_t, "taylor_ci_low_t15": mbeta[i] - tcrit * se_t,
            "taylor_ci_high_t15": mbeta[i] + tcrit * se_t, "taylor_p": p,
            "brr_se": se_b, "brr_ci_low_t15": mbeta[i] - tcrit * se_b,
            "brr_ci_high_t15": mbeta[i] + tcrit * se_b,
            "interpretation": "difference in the PHQ-9 slope per doubling of 3-PBA; exploratory effect modification",
        })
    modifiers = pd.DataFrame(modifiers)
    modifiers["taylor_fdr_bh_3_tests"] = bh_fdr(modifiers["taylor_p"].to_numpy())
    return validation, modifiers


def geo_set_tables(gene_sets: pd.DataFrame, targets: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Expand overlapping gene sets and summarize tested, missing and hits."""
    required = ["ctd_standalone_66", "original_12", "expanded_shared_7"]
    rows, summaries = [], []
    for (study, contrast), block in targets.groupby(["study_id", "contrast"], sort=False):
        for gene_set in required:
            members = set(gene_sets.loc[gene_sets["gene_set"].eq(gene_set), "gene_symbol"])
            tested = block[block["gene_symbol"].isin(members)].copy()
            tested["gene_set"] = gene_set
            tested["set_fdr_bh"] = bh_fdr(tested["p_value"].to_numpy())
            rows.append(tested)
            summaries.append({
                "study_id": study, "contrast": contrast, "gene_set": gene_set,
                "set_total": len(members), "tested": tested["gene_symbol"].nunique(),
                "missing": len(members - set(tested["gene_symbol"])),
                "nominal_p_lt_0_05": int((tested["p_value"] < .05).sum()),
                "contrast_wide_fdr_lt_0_05": int((tested["fdr_bh"] < .05).sum()),
                "within_set_fdr_lt_0_05": int((tested["set_fdr_bh"] < .05).sum()),
                "fdr_note": "contrast-wide BH is primary; within-set BH is a labeled exploratory sensitivity result",
            })
    return pd.concat(rows, ignore_index=True), pd.DataFrame(summaries)


def plot_geo(summary: pd.DataFrame, set_summary: pd.DataFrame) -> None:
    plot = summary.copy().sort_values(["study_id", "tissue", "condition"])
    labels = [f"{r.tissue.replace('Pre-frontal cortex (BA46)', 'Prefrontal cortex BA46')} — "
              f"{r.condition.replace('major depressive disorder', 'major depressive disorder')}"
              for r in plot.itertuples()]
    required = ["ctd_standalone_66", "original_12", "expanded_shared_7"]
    matrix = [plot["fdr_lt_0_05"].to_numpy()]
    lookup = set_summary.set_index(["study_id", "contrast", "gene_set"])
    for gene_set in required:
        matrix.append(np.array([
            lookup.loc[(row.study_id, row.contrast, gene_set), "contrast_wide_fdr_lt_0_05"]
            for row in plot.itertuples()
        ]))
    matrix = np.column_stack(matrix)
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10}):
        fig, ax = plt.subplots(figsize=(11.5, 7.5), constrained_layout=True)
        fig.suptitle("Human tissue transcriptomes: nine brain contrasts and one blood contrast",
                     fontsize=17, fontweight="bold")
        scaled = np.log1p(matrix)
        image = ax.imshow(scaled, cmap="Blues", aspect="auto")
        for row in range(matrix.shape[0]):
            for col in range(matrix.shape[1]):
                value = int(matrix[row, col])
                color = "white" if scaled[row, col] > np.log1p(matrix.max()) * .55 else "black"
                ax.text(col, row, f"{value:,}", ha="center", va="center", color=color, fontweight="bold")
        ax.set_yticks(range(len(labels)), labels)
        ax.set_xticks(range(4), ["All tested genes", "CTD standalone 66", "Original 12", "Expanded shared 7"])
        ax.set_xlabel("Count passing the primary contrast-wide Benjamini–Hochberg FDR threshold of 0.05")
        ax.tick_params(axis="x", rotation=15)
        cbar = fig.colorbar(image, ax=ax, shrink=.72, pad=.02)
        count_ticks = np.array([0, 1, 2, 10, 100, 664])
        cbar.set_ticks(np.log1p(count_ticks), labels=[f"{value:,}" for value in count_ticks])
        cbar.set_label("Actual count (log-scaled color only)")
        fig.savefig(FIGURES / "h5_geo_contrasts.png", dpi=300, facecolor="white")
        plt.close(fig)


def plot_nhanes(validation: pd.DataFrame, modifiers: pd.DataFrame) -> None:
    tcrit = stats.t.ppf(.975, 15)
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10}):
        fig, axes = plt.subplots(1, 2, figsize=(12, 6.4))
        fig.subplots_adjust(left=.10, right=.98, bottom=.18, top=.72, wspace=.48)
        fig.suptitle("NHANES: individual differences and survey variance estimates",
                     fontsize=17, fontweight="bold", y=.98)
        ax = axes[0]
        terms = ["3-PBA", "TCPy", "3-PBA x TCPy"]
        handles = []
        legend_labels = []
        for offset, (method, color) in zip([-.12, .12], [("Taylor linearization", COLORS["taylor"]), ("16-replicate BRR", COLORS["brr"]) ]):
            block = validation[validation["method"].eq(method)].set_index("term").loc[terms]
            y = np.arange(3) + offset
            handle = ax.errorbar(block["beta"], y, xerr=tcrit * block["standard_error"], fmt="o", capsize=3,
                                 color=color, label=method)
            handles.append(handle)
            legend_labels.append(method)
        ax.axvline(0, color="#444444", lw=1)
        ax.set_yticks(range(3), ["3-PBA", "TCPy", "3-PBA × TCPy"])
        ax.set_title("Joint-marker model", loc="left", fontweight="bold")
        ax.set_xlabel("PHQ-9 coefficient (95% CI, t df=15)")
        fig.legend(handles, legend_labels, frameon=False, fontsize=9, loc="upper center",
                   bbox_to_anchor=(.31, .88), ncol=2)
        ax.grid(axis="x", alpha=.2)
        ax.spines[["top", "right", "left"]].set_visible(False)

        ax = axes[1]
        block = modifiers.set_index("modifier").loc[["sex", "age", "education"]]
        y = np.arange(3)
        ax.errorbar(block["beta"], y, xerr=tcrit * block["taylor_se"], fmt="o", capsize=4,
                    color=COLORS["target"])
        ax.axvline(0, color="#444444", lw=1)
        ax.set_yticks(y, [
            f"Sex (q={block.iloc[0]['taylor_fdr_bh_3_tests']:.3f})",
            f"Age, per decade (q={block.iloc[1]['taylor_fdr_bh_3_tests']:.3f})",
            f"Education (q={block.iloc[2]['taylor_fdr_bh_3_tests']:.3f})",
        ])
        ax.set_title("3-PBA slope modification", loc="left", fontweight="bold")
        ax.set_xlabel("Difference in PHQ-9 slope per 3-PBA doubling\n(Taylor 95% CI; three-test BH FDR)")
        ax.grid(axis="x", alpha=.2)
        ax.spines[["top", "right", "left"]].set_visible(False)
        fig.text(.10, .035,
                 "3-PBA: 3-phenoxybenzoic acid; TCPy: 3,5,6-trichloro-2-pyridinol; "
                 "PHQ-9: Patient Health Questionnaire-9; BRR: balanced repeated replication.",
                 ha="left", va="bottom", fontsize=8.5)
        fig.savefig(FIGURES / "h5_nhanes_validation.png", dpi=300, facecolor="white")
        plt.close(fig)


def main() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    gene_sets = target_gene_sets()
    brain_summary, brain_targets = analyze_gse53987(gene_sets)
    blood_summary, blood_targets = analyze_gse251778(gene_sets)
    geo_summary = pd.concat([brain_summary, blood_summary], ignore_index=True)
    geo_targets = pd.concat([brain_targets, blood_targets], ignore_index=True, sort=False)
    geo_summary.to_csv(TABLES / "h5_geo_contrasts.csv", index=False)
    geo_targets.to_csv(TABLES / "h5_geo_target_results.csv", index=False)
    set_results, set_summary = geo_set_tables(gene_sets, geo_targets)
    set_results.to_csv(TABLES / "h5_geo_set_results.csv", index=False)
    set_summary.to_csv(TABLES / "h5_geo_set_summary.csv", index=False)
    nhanes, modifiers = analyze_nhanes()
    nhanes.to_csv(TABLES / "h5_nhanes_validation.csv", index=False)
    modifiers.to_csv(TABLES / "h5_nhanes_modifiers.csv", index=False)
    plot_geo(geo_summary, set_summary)
    plot_nhanes(nhanes, modifiers)
    print(
        f"geo_contrasts={len(geo_summary)}; geo_target_rows={len(geo_targets)}; "
        f"nhanes_validation_rows={len(nhanes)}; modifier_rows={len(modifiers)}"
    )


if __name__ == "__main__":
    main()
