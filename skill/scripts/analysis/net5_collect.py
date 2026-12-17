#!/usr/bin/env python3
"""Collect frozen STRING and pathway-library snapshots for the net5 analysis.

This is the only network-enabled step.  It derives the focal gene sets from the
project's fixed expanded-edge tables, downloads STRING v12.5 networks and exact
Enrichr KEGG/Reactome library snapshots, then records response hashes.
"""

from __future__ import annotations

import argparse
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

import pandas as pd
import requests


STRING_BASE = "https://version-12-5.string-db.org/api/tsv/network"
ENRICHR_BASE = "https://maayanlab.cloud/Enrichr/geneSetLibrary"
KEGG_LIST_URL = "https://rest.kegg.jp/list/pathway/hsa"
FOCAL_A = "Piperonyl butoxide"
FOCAL_B = "Pyrethrins"


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def fetch(session: requests.Session, url: str, params: dict[str, object]) -> tuple[bytes, str]:
    response = session.get(url, params=params, timeout=120)
    response.raise_for_status()
    if not response.content:
        raise RuntimeError(f"Empty response: {response.url}")
    return response.content, response.url


def derive_gene_sets(root: Path) -> pd.DataFrame:
    edges = pd.read_csv(root / "experiment" / "tables" / "expanded_edges.csv")
    pairs = pd.read_csv(root / "experiment" / "tables" / "expanded_pairs.csv")
    prior_string = pd.read_csv(root / "data" / "human" / "human_string.csv")

    focal = pairs[(pairs["chemical_a"] == FOCAL_A) & (pairs["chemical_b"] == FOCAL_B)]
    if len(focal) != 1:
        raise RuntimeError("Expected exactly one focal-pair row")

    a_genes = set(edges.loc[edges["chemical"] == FOCAL_A, "symbol"].dropna().astype(str))
    b_genes = set(edges.loc[edges["chemical"] == FOCAL_B, "symbol"].dropna().astype(str))
    shared = a_genes & b_genes
    recorded = set(str(focal.iloc[0]["shared_ids"]).split("|"))
    id_to_symbol = {
        str(int(float(row.gene_id))): str(row.symbol)
        for row in edges[["gene_id", "symbol"]].dropna().drop_duplicates().itertuples(index=False)
    }
    recorded_symbols = {id_to_symbol[x] for x in recorded if x in id_to_symbol}
    if shared != recorded_symbols:
        raise RuntimeError(
            f"Shared-gene mismatch: edge intersection={sorted(shared)}, "
            f"pair table={sorted(recorded_symbols)}"
        )

    mental = set(prior_string["preferredName_A"]).union(prior_string["preferredName_B"])
    mental = {str(x) for x in mental if pd.notna(x)}
    def chemical_genes(excluded_sources: set[str]) -> tuple[set[str], set[str]]:
        kept = edges[~edges["source"].isin(excluded_sources)]
        left = set(kept.loc[kept["chemical"] == FOCAL_A, "symbol"].dropna().astype(str))
        right = set(kept.loc[kept["chemical"] == FOCAL_B, "symbol"].dropna().astype(str))
        return left, right

    a_no_pubchem, b_no_pubchem = chemical_genes({"PubChem"})
    a_no_epa, b_no_epa = chemical_genes({"EPA"})
    a_no_both, b_no_both = chemical_genes({"PubChem", "EPA"})
    sets = {
        "pbo_mapped": a_genes,
        "pyrethrins_mapped": b_genes,
        "pair_background": a_genes | b_genes,
        "focal_shared": shared,
        "pair_background_no_pubchem": a_no_pubchem | b_no_pubchem,
        "focal_shared_no_pubchem": a_no_pubchem & b_no_pubchem,
        "pair_background_no_epa": a_no_epa | b_no_epa,
        "focal_shared_no_epa": a_no_epa & b_no_epa,
        "pair_background_no_pubchem_epa": a_no_both | b_no_both,
        "focal_shared_no_pubchem_epa": a_no_both & b_no_both,
        "project_mapped_background": set(edges["symbol"].dropna().astype(str)),
        "mental_bridge": mental,
        "network_union": shared | mental,
    }
    expected_shared_sizes = {
        "focal_shared": 7,
        "focal_shared_no_pubchem": 6,
        "focal_shared_no_epa": 4,
        "focal_shared_no_pubchem_epa": 1,
    }
    observed_shared_sizes = {name: len(sets[name]) for name in expected_shared_sizes}
    if observed_shared_sizes != expected_shared_sizes:
        raise RuntimeError(f"Unexpected DB-exclusion shared-gene sizes: {observed_shared_sizes}")
    symbol_to_ids = (
        edges[["symbol", "gene_id"]]
        .dropna()
        .assign(gene_id=lambda x: x["gene_id"].astype(float).astype(int).astype(str))
        .groupby("symbol")["gene_id"]
        .agg(lambda values: "|".join(sorted(set(values), key=int)))
        .to_dict()
    )
    rows = [
        {"gene_set": name, "gene_symbol": gene, "entrez_gene_id": symbol_to_ids.get(gene, "")}
        for name, genes in sets.items()
        for gene in sorted(genes)
    ]
    return pd.DataFrame(rows).sort_values(["gene_set", "gene_symbol"], kind="stable")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[3],
        help="Final-project root (default: inferred from this script)",
    )
    args = parser.parse_args()
    root = args.root.resolve()
    out = root / "data" / "net5"
    out.mkdir(parents=True, exist_ok=True)

    gene_sets = derive_gene_sets(root)
    gene_sets.to_csv(out / "net5_gene_sets.csv", index=False, lineterminator="\n")

    session = requests.Session()
    session.headers.update({"User-Agent": "Duksung-data-mining-net5/1.0"})
    retrieved = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    manifest: list[dict[str, object]] = []

    for set_name in ("focal_shared", "mental_bridge", "network_union"):
        genes = gene_sets.loc[gene_sets["gene_set"] == set_name, "gene_symbol"].tolist()
        identifiers = "\r".join(genes)
        for network_type in ("functional", "physical"):
            params = {
                "identifiers": identifiers,
                "species": 9606,
                "required_score": 700,
                "add_nodes": 0,
                "network_type": network_type,
            }
            payload, final_url = fetch(session, STRING_BASE, params)
            filename = f"string_v12_5_{set_name}_{network_type}.tsv"
            (out / filename).write_bytes(payload)
            manifest.append(
                {
                    "source": "STRING",
                    "version": "12.5",
                    "dataset": f"{set_name}:{network_type}",
                    "retrieved_utc": retrieved,
                    "query": urlencode(params).replace("%0D", "%0D"),
                    "url": final_url,
                    "file": filename,
                    "sha256": sha256_bytes(payload),
                    "bytes": len(payload),
                }
            )

    for library in ("KEGG_2021_Human", "Reactome_2022"):
        params = {"mode": "text", "libraryName": library}
        payload, final_url = fetch(session, ENRICHR_BASE, params)
        filename = f"{library}.gmt"
        (out / filename).write_bytes(payload)
        manifest.append(
            {
                "source": "Enrichr",
                "version": library,
                "dataset": library,
                "retrieved_utc": retrieved,
                "query": urlencode(params),
                "url": final_url,
                "file": filename,
                "sha256": sha256_bytes(payload),
                "bytes": len(payload),
            }
        )

    payload, final_url = fetch(session, KEGG_LIST_URL, {})
    filename = "kegg_hsa_pathway_list.tsv"
    (out / filename).write_bytes(payload)
    manifest.append(
        {
            "source": "KEGG REST",
            "version": "live pathway list snapshot",
            "dataset": "Homo sapiens pathway identifiers and names",
            "retrieved_utc": retrieved,
            "query": "list/pathway/hsa",
            "url": final_url,
            "file": filename,
            "sha256": sha256_bytes(payload),
            "bytes": len(payload),
        }
    )

    pd.DataFrame(manifest).to_csv(
        out / "net5_source_manifest.csv", index=False, lineterminator="\n"
    )
    print(f"Wrote {len(manifest)} frozen source snapshots to {out}")
    print(gene_sets.groupby("gene_set")["gene_symbol"].nunique().to_string())


if __name__ == "__main__":
    main()
