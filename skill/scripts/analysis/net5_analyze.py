#!/usr/bin/env python3
"""Offline-reproducible STRING channel sensitivity and pathway ORA.

The analysis reads only frozen files in data/net5.  It uses the actual mapped
gene universe for the two focal ingredients, Fisher exact over-representation
tests, Benjamini-Hochberg correction within each library/hit-set family, and
NetworkX summaries for fixed STRING v12.5 networks.
"""

from __future__ import annotations

import argparse
import hashlib
import math
import re
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from scipy.stats import fisher_exact


LIBRARIES = {
    "KEGG_2021_Human": "KEGG_2021_Human.gmt",
    "Reactome_2022": "Reactome_2022.gmt",
}
QUERY_SETS = ("focal_shared", "mental_bridge", "network_union")
NETWORK_FILTERS = (
    "full_functional",
    "non_text_supported",
    "experimental_any",
    "experimental_high",
    "physical",
)
COLORS = {
    "full_functional": "#4472C4",
    "non_text_supported": "#70AD47",
    "experimental_any": "#ED7D31",
    "experimental_high": "#FFC000",
    "physical": "#A5A5A5",
}
FILTER_LABELS = {
    "full_functional": "Full",
    "non_text_supported": "Non-text",
    "experimental_any": "Experiment >0",
    "experimental_high": "Experiment ≥0.7",
    "physical": "Physical",
}


def load_sets(path: Path) -> dict[str, set[str]]:
    df = pd.read_csv(path)
    return {
        name: set(part["gene_symbol"].astype(str))
        for name, part in df.groupby("gene_set", sort=True)
    }


def parse_gmt(path: Path) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            fields = line.rstrip("\n").split("\t")
            if len(fields) < 3:
                continue
            term = fields[0].strip()
            genes = {g.strip().upper() for g in fields[2:] if g.strip()}
            if term and genes:
                result[term] = genes
    if not result:
        raise RuntimeError(f"No gene sets parsed from {path}")
    return result


def benjamini_hochberg(values: pd.Series) -> np.ndarray:
    p = np.asarray(values, dtype=float)
    n = len(p)
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    adjusted = ranked * n / np.arange(1, n + 1)
    adjusted = np.minimum.accumulate(adjusted[::-1])[::-1]
    adjusted = np.clip(adjusted, 0.0, 1.0)
    out = np.empty(n, dtype=float)
    out[order] = adjusted
    return out


def read_kegg_ids(path: Path) -> dict[str, str]:
    mapping: dict[str, str] = {}
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            fields = line.rstrip("\n").split("\t", 1)
            if len(fields) != 2:
                continue
            identifier = fields[0].replace("path:", "")
            name = re.sub(r"\s+-\s+Homo sapiens \(human\)$", "", fields[1]).strip()
            mapping[name.casefold()] = identifier
    if not mapping:
        raise RuntimeError(f"No KEGG pathway identifiers parsed from {path}")
    return mapping


def pathway_id(library: str, term: str, kegg_ids: dict[str, str]) -> str:
    if library.startswith("Reactome"):
        match = re.search(r"(R-HSA-\d+)", term)
        return match.group(1) if match else ""
    if library.startswith("KEGG"):
        return kegg_ids.get(term.casefold(), "")
    return ""


def run_ora(
    gene_sets: dict[str, set[str]],
    libraries: dict[str, dict[str, set[str]]],
    kegg_ids: dict[str, str],
) -> pd.DataFrame:
    analyses = {
        "focal_shared": ("pair_full", gene_sets["focal_shared"], gene_sets["pair_background"]),
        "pbo_mapped": ("pair_full", gene_sets["pbo_mapped"], gene_sets["pair_background"]),
        "pyrethrins_mapped": ("pair_full", gene_sets["pyrethrins_mapped"], gene_sets["pair_background"]),
        "focal_shared_no_pubchem": (
            "exclude_pubchem",
            gene_sets["focal_shared_no_pubchem"],
            gene_sets["pair_background_no_pubchem"],
        ),
        "focal_shared_no_epa": (
            "exclude_epa",
            gene_sets["focal_shared_no_epa"],
            gene_sets["pair_background_no_epa"],
        ),
        "focal_shared_no_pubchem_epa": (
            "exclude_pubchem_epa",
            gene_sets["focal_shared_no_pubchem_epa"],
            gene_sets["pair_background_no_pubchem_epa"],
        ),
        "focal_shared_project_background": (
            "all_project_mapped",
            gene_sets["focal_shared"],
            gene_sets["project_mapped_background"],
        ),
    }
    rows: list[dict[str, object]] = []
    for library, terms in libraries.items():
        for hit_name, (background_scenario, raw_hits, background) in analyses.items():
            hits = raw_hits & background
            for term, members in terms.items():
                eligible = members & background
                if not eligible:
                    continue
                overlap = hits & eligible
                a = len(overlap)
                b = len(hits - eligible)
                c = len(eligible - hits)
                d = len(background - hits - eligible)
                odds, p_value = fisher_exact([[a, b], [c, d]], alternative="greater")
                rows.append(
                    {
                        "library": library,
                        "hit_set": hit_name,
                        "background_scenario": background_scenario,
                        "term": term,
                        "pathway_id": pathway_id(library, term, kegg_ids),
                        "background_size": len(background),
                        "hit_count": len(hits),
                        "pathway_background_count": len(eligible),
                        "overlap_count": a,
                        "odds_ratio": float(odds),
                        "p_value": float(p_value),
                        "overlap_genes": "|".join(sorted(overlap)),
                    }
                )
    frame = pd.DataFrame(rows)
    frame["bh_fdr"] = np.nan
    for _, index in frame.groupby(["library", "hit_set"], sort=True).groups.items():
        frame.loc[index, "bh_fdr"] = benjamini_hochberg(frame.loc[index, "p_value"])
    return frame.sort_values(
        ["hit_set", "library", "bh_fdr", "p_value", "term"], kind="stable"
    ).reset_index(drop=True)


def run_pathway_overlap(
    gene_sets: dict[str, set[str]],
    libraries: dict[str, dict[str, set[str]]],
    kegg_ids: dict[str, str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    background = gene_sets["pair_background"]
    pbo = gene_sets["pbo_mapped"] & background
    pyrethrins = gene_sets["pyrethrins_mapped"] & background
    rows: list[dict[str, object]] = []
    for library, terms in libraries.items():
        for term, members in terms.items():
            eligible = members & background
            if not eligible:
                continue
            left = eligible & pbo
            right = eligible & pyrethrins
            common = left & right
            union = left | right
            rows.append(
                {
                    "library": library,
                    "pathway_id": pathway_id(library, term, kegg_ids),
                    "term": term,
                    "pathway_background_count": len(eligible),
                    "pbo_overlap_count": len(left),
                    "pyrethrins_overlap_count": len(right),
                    "common_gene_count": len(common),
                    "union_gene_count": len(union),
                    "jaccard": len(common) / len(union) if union else 0.0,
                    "pbo_genes": "|".join(sorted(left)),
                    "pyrethrins_genes": "|".join(sorted(right)),
                    "common_genes": "|".join(sorted(common)),
                }
            )
    frame = pd.DataFrame(rows).sort_values(
        ["library", "jaccard", "common_gene_count", "term"],
        ascending=[True, False, False, True],
        kind="stable",
    )
    summary = (
        frame.groupby("library", as_index=False)
        .agg(
            tested_pathways=("term", "size"),
            pathways_with_both_ingredients=("common_gene_count", lambda x: int((x > 0).sum())),
            pathways_with_jaccard_1=("jaccard", lambda x: int((x == 1).sum())),
            median_jaccard=("jaccard", "median"),
            maximum_jaccard=("jaccard", "max"),
            maximum_common_gene_count=("common_gene_count", "max"),
        )
    )
    return frame.reset_index(drop=True), summary


def read_string(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, sep="\t")
    if frame.empty:
        return pd.DataFrame(
            columns=[
                "stringId_A", "stringId_B", "preferredName_A", "preferredName_B",
                "ncbiTaxonId", "score", "nscore", "fscore", "pscore", "ascore",
                "escore", "dscore", "tscore",
            ]
        )
    numeric = ["score", "nscore", "fscore", "pscore", "ascore", "escore", "dscore", "tscore"]
    frame[numeric] = frame[numeric].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    return frame


def canonical_pair(a: str, b: str) -> str:
    return "|".join(sorted((str(a), str(b))))


def analyze_string(data_dir: Path, gene_sets: dict[str, set[str]]) -> tuple[pd.DataFrame, pd.DataFrame]:
    edge_rows: list[pd.DataFrame] = []
    metrics: list[dict[str, object]] = []
    for query_set in QUERY_SETS:
        functional = read_string(data_dir / f"string_v12_5_{query_set}_functional.tsv")
        physical = read_string(data_dir / f"string_v12_5_{query_set}_physical.tsv")
        physical_pairs = {
            canonical_pair(r.preferredName_A, r.preferredName_B)
            for r in physical.itertuples(index=False)
        }
        f = functional.copy()
        if not f.empty:
            f["query_set"] = query_set
            f["edge_key"] = [
                canonical_pair(a, b)
                for a, b in zip(f["preferredName_A"], f["preferredName_B"])
            ]
            f["experimental_support"] = f["escore"] > 0
            f["experimental_high_support"] = f["escore"] >= 0.700
            f["database_support"] = f["dscore"] > 0
            f["text_mining_support"] = f["tscore"] > 0
            non_text_cols = ["nscore", "fscore", "pscore", "ascore", "escore", "dscore"]
            f["non_text_support"] = f[non_text_cols].max(axis=1) > 0
            f["physical_at_0_700"] = f["edge_key"].isin(physical_pairs)
            edge_rows.append(f)

        masks = {
            "full_functional": np.ones(len(f), dtype=bool),
            "non_text_supported": f.get("non_text_support", pd.Series(dtype=bool)).to_numpy(),
            "experimental_any": f.get("experimental_support", pd.Series(dtype=bool)).to_numpy(),
            "experimental_high": f.get("experimental_high_support", pd.Series(dtype=bool)).to_numpy(),
            "physical": f.get("physical_at_0_700", pd.Series(dtype=bool)).to_numpy(),
        }
        expected_nodes = sorted(gene_sets[query_set])
        for filter_name, mask in masks.items():
            subset = f.loc[mask] if len(f) else f
            graph = nx.Graph()
            graph.add_nodes_from(expected_nodes)
            for row in subset.itertuples(index=False):
                graph.add_edge(row.preferredName_A, row.preferredName_B, score=float(row.score))
            components = list(nx.connected_components(graph)) if graph.number_of_nodes() else []
            metrics.append(
                {
                    "query_set": query_set,
                    "filter": filter_name,
                    "query_node_count": graph.number_of_nodes(),
                    "nodes_with_edges": sum(1 for n in graph if graph.degree(n) > 0),
                    "edge_count": graph.number_of_edges(),
                    "isolate_count": len(list(nx.isolates(graph))),
                    "component_count": nx.number_connected_components(graph),
                    "largest_component_nodes": max((len(x) for x in components), default=0),
                    "density": nx.density(graph),
                    "mean_degree": (sum(dict(graph.degree()).values()) / graph.number_of_nodes()),
                    "transitivity": nx.transitivity(graph),
                }
            )
    edges = pd.concat(edge_rows, ignore_index=True) if edge_rows else pd.DataFrame()
    if not edges.empty:
        edges = edges.sort_values(["query_set", "edge_key"], kind="stable")
    return edges, pd.DataFrame(metrics).sort_values(["query_set", "filter"], kind="stable")


def plot_figure(
    edges: pd.DataFrame,
    metrics: pd.DataFrame,
    ora: pd.DataFrame,
    gene_sets: dict[str, set[str]],
    output: Path,
) -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.labelsize": 10,
            "legend.fontsize": 9,
            "figure.dpi": 120,
            "savefig.dpi": 300,
        }
    )
    fig = plt.figure(figsize=(13.6, 7.2), constrained_layout=True)
    grid = fig.add_gridspec(2, 2, width_ratios=(1.0, 1.25), height_ratios=(0.82, 1.18))
    ax_net = fig.add_subplot(grid[:, 0])
    ax_bar = fig.add_subplot(grid[0, 1])
    ax_ora = fig.add_subplot(grid[1, 1])

    union = edges[edges["query_set"] == "network_union"].copy()
    graph = nx.Graph()
    graph.add_nodes_from(sorted(gene_sets["network_union"]))
    for row in union.itertuples(index=False):
        graph.add_edge(
            row.preferredName_A,
            row.preferredName_B,
            experimental=bool(row.experimental_support),
            database=bool(row.database_support),
            physical=bool(row.physical_at_0_700),
            score=float(row.score),
        )
    pos = nx.circular_layout(graph, scale=0.92)
    node_colors = [
        "#4C78A8" if n in gene_sets["focal_shared"] else "#F58518"
        for n in graph.nodes()
    ]
    nx.draw_networkx_nodes(
        graph, pos, node_color=node_colors, node_size=760, edgecolors="white",
        linewidths=1.2, ax=ax_net
    )
    experimental_edges = [(u, v) for u, v, d in graph.edges(data=True) if d["experimental"]]
    other_edges = [(u, v) for u, v, d in graph.edges(data=True) if not d["experimental"]]
    nx.draw_networkx_edges(graph, pos, edgelist=other_edges, edge_color="#B8B8B8", width=1.3, ax=ax_net)
    nx.draw_networkx_edges(graph, pos, edgelist=experimental_edges, edge_color="#2A9D8F", width=3.0, ax=ax_net)
    nx.draw_networkx_labels(graph, pos, font_size=8.5, font_weight="bold", ax=ax_net)
    ax_net.set_title("A. STRING v12.5 union network (score ≥ 0.700)", loc="left", fontweight="bold")
    ax_net.text(
        0.01, 0.01,
        "Blue: focal shared genes  |  Orange: mental-bridge-only genes\n"
        "Green edge: experimental channel > 0  |  Gray: no experimental channel",
        transform=ax_net.transAxes, va="bottom", fontsize=8,
        bbox={"facecolor": "white", "edgecolor": "#DDDDDD", "boxstyle": "round,pad=0.3"},
    )
    ax_net.axis("off")

    pivot = metrics.pivot(index="query_set", columns="filter", values="edge_count").reindex(QUERY_SETS)
    x = np.arange(len(pivot.index))
    width = 0.15
    for i, name in enumerate(NETWORK_FILTERS):
        values = pivot[name].to_numpy()
        bars = ax_bar.bar(x + (i - 2.0) * width, values, width, label=FILTER_LABELS[name], color=COLORS[name])
        ax_bar.bar_label(bars, padding=2, fontsize=8)
    ax_bar.set_xticks(x, [x.replace("_", "\n") for x in pivot.index])
    ax_bar.set_ylabel("Retained STRING edges")
    ax_bar.set_ylim(0, max(1, pivot.max().max()) * 1.30)
    ax_bar.set_title("B. Evidence-channel sensitivity", loc="left", fontweight="bold")
    ax_bar.grid(axis="y", alpha=0.25)
    ax_bar.legend(frameon=False, ncol=3, fontsize=8, loc="upper left")

    focal = ora[(ora["hit_set"] == "focal_shared") & (ora["overlap_count"] > 0)].copy()
    focal = focal.sort_values(["bh_fdr", "p_value", "overlap_count"], ascending=[True, True, False]).head(5)
    focal = focal.sort_values(["bh_fdr", "p_value"], ascending=False)
    labels = [textwrap.fill(t, width=42, break_long_words=False) for t in focal["term"]]
    safe_p = focal["p_value"].clip(lower=np.nextafter(0, 1))
    score = -np.log10(safe_p)
    y = np.arange(len(focal))
    colors = ["#59A14F" if x.startswith("KEGG") else "#B279A2" for x in focal["library"]]
    ax_ora.barh(y, score, color=colors, alpha=0.9)
    ax_ora.set_yticks(y, labels)
    ax_ora.set_xlabel("−log10(nominal Fisher p)    ·    dashed line at p = 0.05")
    ax_ora.set_xlim(0, max(1.4,score.max()) * 1.38)
    ax_ora.set_title("C. Shared-gene ORA: no pathway survives BH correction", loc="left", fontweight="bold")
    ax_ora.grid(axis="x", alpha=0.25)
    ax_ora.axvline(-math.log10(0.05), color="#555555", linestyle="--", linewidth=1.0)
    for yi, (_, row) in enumerate(focal.iterrows()):
        ax_ora.text(
            float(score.iloc[yi]) + 0.02,
            yi,
            f"n={int(row.overlap_count)}, q={row.bh_fdr:.2f}",
            va="center",
            fontsize=7,
        )

    fig.suptitle(
        "Human STRING Channel Sensitivity and Pair-Specific Pathway Enrichment",
        fontsize=16, fontweight="bold",
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=300, bbox_inches="tight", facecolor="white", metadata={"Software": "Matplotlib"})
    plt.close(fig)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--output-root", type=Path, default=None)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    data_dir = root / "data" / "net5"
    output_root = args.output_root.resolve() if args.output_root else root / "experiment"
    tables = output_root / "tables"
    figures = output_root / "figures"
    tables.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)

    gene_sets = load_sets(data_dir / "net5_gene_sets.csv")
    if (
        len(gene_sets["focal_shared"]) != 7
        or len(gene_sets["pair_background"]) != 123
        or len(gene_sets["project_mapped_background"]) != 1321
    ):
        raise RuntimeError("Frozen focal/background sizes changed unexpectedly")
    libraries = {name: parse_gmt(data_dir / file) for name, file in LIBRARIES.items()}
    kegg_ids = read_kegg_ids(data_dir / "kegg_hsa_pathway_list.tsv")
    ora = run_ora(gene_sets, libraries, kegg_ids)
    pathway_overlap, pathway_source_summary = run_pathway_overlap(gene_sets, libraries, kegg_ids)
    edges, metrics = analyze_string(data_dir, gene_sets)

    ora_path = tables / "net5_pathway_ora.csv"
    edge_path = tables / "net5_string_edges.csv"
    metric_path = tables / "net5_string_sensitivity.csv"
    summary_path = tables / "net5_gene_set_summary.csv"
    overlap_path = tables / "net5_pathway_overlap.csv"
    source_summary_path = tables / "net5_pathway_source_summary.csv"
    figure_path = figures / "net5_channel_pathway_sensitivity.png"
    ora.to_csv(ora_path, index=False, lineterminator="\n", float_format="%.12g")
    edges.to_csv(edge_path, index=False, lineterminator="\n", float_format="%.12g")
    metrics.to_csv(metric_path, index=False, lineterminator="\n", float_format="%.12g")
    pathway_overlap.to_csv(overlap_path, index=False, lineterminator="\n", float_format="%.12g")
    pathway_source_summary.to_csv(source_summary_path, index=False, lineterminator="\n", float_format="%.12g")
    pd.DataFrame(
        [{"gene_set": name, "unique_gene_count": len(genes)} for name, genes in sorted(gene_sets.items())]
    ).to_csv(summary_path, index=False, lineterminator="\n")
    plot_figure(edges, metrics, ora, gene_sets, figure_path)

    if args.check:
        required = [
            ora_path, edge_path, metric_path, summary_path, overlap_path,
            source_summary_path, figure_path,
        ]
        if any(not p.exists() or p.stat().st_size == 0 for p in required):
            raise RuntimeError("One or more net5 outputs are missing or empty")
        if not set(NETWORK_FILTERS).issubset(set(metrics["filter"])):
            raise RuntimeError("STRING sensitivity filters are incomplete")
        if ora["bh_fdr"].isna().any() or not ora["bh_fdr"].between(0, 1).all():
            raise RuntimeError("Invalid BH FDR values")
        kegg_hits = ora[(ora["library"] == "KEGG_2021_Human") & (ora["overlap_count"] > 0)]
        if (kegg_hits["pathway_id"].fillna("") == "").mean() > 0.10:
            raise RuntimeError("Too many KEGG terms lack stable pathway IDs")

    print(f"Offline net5 analysis complete: {output_root}")
    print(
        f"Focal shared genes: {len(gene_sets['focal_shared'])}; "
        f"pair-mapped background: {len(gene_sets['pair_background'])}; "
        f"project-mapped background: {len(gene_sets['project_mapped_background'])}"
    )
    print(metrics[["query_set", "filter", "edge_count", "nodes_with_edges"]].to_string(index=False))
    print("Output SHA-256:")
    for path in (
        ora_path, edge_path, metric_path, summary_path, overlap_path,
        source_summary_path, figure_path,
    ):
        print(path.name, file_sha256(path))


if __name__ == "__main__":
    main()
