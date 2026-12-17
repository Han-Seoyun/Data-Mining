#!/usr/bin/env python3
"""Regression and independent-replay checks for the offline net5 analysis."""

from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_once(script: Path, root: Path, output: Path) -> None:
    subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(script), "--root", str(root), "--output-root", str(output), "--check"],
        check=True,
        text=True,
        capture_output=True,
    )


def main() -> None:
    script = Path(__file__).resolve().with_name("net5_analyze.py")
    root = Path(__file__).resolve().parents[3]
    expected = [
        "tables/net5_pathway_ora.csv",
        "tables/net5_string_edges.csv",
        "tables/net5_string_sensitivity.csv",
        "tables/net5_gene_set_summary.csv",
        "tables/net5_pathway_overlap.csv",
        "tables/net5_pathway_source_summary.csv",
        "figures/net5_channel_pathway_sensitivity.png",
    ]
    with tempfile.TemporaryDirectory(prefix="net5_replay_a_") as a_dir, tempfile.TemporaryDirectory(prefix="net5_replay_b_") as b_dir:
        a, b = Path(a_dir), Path(b_dir)
        run_once(script, root, a)
        run_once(script, root, b)
        for relative in expected:
            if sha256(a / relative) != sha256(b / relative):
                raise AssertionError(f"Independent replay mismatch: {relative}")

        summary = pd.read_csv(a / "tables" / "net5_gene_set_summary.csv").set_index("gene_set")
        assert int(summary.loc["focal_shared", "unique_gene_count"]) == 7
        assert int(summary.loc["pair_background", "unique_gene_count"]) == 123
        assert int(summary.loc["project_mapped_background", "unique_gene_count"]) == 1321
        assert int(summary.loc["focal_shared_no_pubchem", "unique_gene_count"]) == 6
        assert int(summary.loc["focal_shared_no_epa", "unique_gene_count"]) == 4
        assert int(summary.loc["focal_shared_no_pubchem_epa", "unique_gene_count"]) == 1
        metrics = pd.read_csv(a / "tables" / "net5_string_sensitivity.csv")
        assert set(metrics["filter"]) == {
            "full_functional", "non_text_supported", "experimental_any",
            "experimental_high", "physical",
        }
        assert len(metrics) == 15
        ora = pd.read_csv(a / "tables" / "net5_pathway_ora.csv")
        assert set(ora["library"]) == {"KEGG_2021_Human", "Reactome_2022"}
        assert set(ora["background_scenario"]) == {
            "pair_full", "exclude_pubchem", "exclude_epa", "exclude_pubchem_epa", "all_project_mapped"
        }
        assert ora["bh_fdr"].between(0, 1).all()
        overlap = pd.read_csv(a / "tables" / "net5_pathway_overlap.csv")
        assert overlap["jaccard"].between(0, 1).all()
        assert set(overlap["library"]) == {"KEGG_2021_Human", "Reactome_2022"}
        source_summary = pd.read_csv(a / "tables" / "net5_pathway_source_summary.csv")
        assert len(source_summary) == 2
        assert (a / "figures" / "net5_channel_pathway_sensitivity.png").stat().st_size > 100_000

    print("net5 tests passed: two independent offline replays are byte-identical")


if __name__ == "__main__":
    main()
