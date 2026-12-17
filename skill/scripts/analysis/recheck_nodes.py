"""Independent recount of shared genes and gene-mediated mental-disorder nodes.

The script starts from the 48 observed product pairs, the typed chemical-gene
edge table, and the reviewed human CTD disease source.  It does not read
``week14_nodes.csv`` or ``expanded_paths.csv`` when calculating results.  Those
files are used only by the final regression comparison.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
TABLES = ROOT / "experiment" / "tables"

SCENARIOS = {
    "all": frozenset(),
    "without_PubChem": frozenset({"PubChem"}),
    "without_EPA": frozenset({"EPA"}),
    "without_EPA_PubChem": frozenset({"EPA", "PubChem"}),
}
FOCAL = {
    ("Piperonyl butoxide", "Prallethrin"),
    ("Permethrin", "Prallethrin"),
    ("Piperonyl butoxide", "Pyrethrins"),
}


def read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        raise ValueError(f"no rows for {path.name}")
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def reviewed_gene_ids() -> set[str]:
    ids: set[str] = set()
    for row in read(DATA / "expanded_uniprot.csv"):
        if row["Organism (ID)"] != "9606":
            continue
        ids.update(x for x in row["GeneID"].strip(";").split(";") if x)
    return ids


def mental_map() -> dict[str, set[str]]:
    reviewed = reviewed_gene_ids()
    result: dict[str, set[str]] = defaultdict(set)
    for row in read(DATA / "ctd_neuro_mental_gene_disease.csv"):
        slims = set(row["slim_mappings"].split("|"))
        if (
            "Mental disorder" in slims
            and "Nervous system disease" not in slims
            and row["pubmed_ids"]
            and row["gene_id"] in reviewed
        ):
            result[row["gene_id"]].add(row["disease_id"])
    return result


def pair_key(row: dict[str, str]) -> tuple[str, str]:
    return row["chemical_a"], row["chemical_b"]


def dense_rank(value: int, pool: list[int]) -> str:
    return f"{1 + sum(v > value for v in pool)}/{len(pool)}"


def main() -> None:
    pairs = read(TABLES / "network48.csv")
    if len(pairs) != 48 or len({pair_key(p) for p in pairs}) != 48:
        raise ValueError("expected 48 unique observed product pairs")

    typed_edges = read(TABLES / "expanded_edges.csv")
    symbols = {edge["gene_id"]: edge["symbol"] for edge in typed_edges}
    diseases = mental_map()
    gene_sets: dict[str, dict[str, set[str]]] = {}
    for scenario, excluded in SCENARIOS.items():
        sets: dict[str, set[str]] = defaultdict(set)
        for edge in typed_edges:
            if edge["tier"] == "screen" and edge["source"] not in excluded:
                sets[edge["chemical"]].add(edge["gene_id"])
        gene_sets[scenario] = sets

    # The strictest scenario defines a cohort that is evaluable in all scenarios.
    strict = gene_sets["without_EPA_PubChem"]
    fixed = {
        pair_key(p)
        for p in pairs
        if strict.get(p["chemical_a"]) and strict.get(p["chemical_b"])
    }
    if len(fixed) != 12:
        raise ValueError(f"expected 12 fixed-cohort pairs, got {len(fixed)}")

    rows: list[dict[str, object]] = []
    cache: dict[tuple[str, str, str], tuple[set[str], set[str]]] = {}
    for scenario, sets in gene_sets.items():
        for pair in pairs:
            a, b = pair_key(pair)
            evaluable = bool(sets.get(a) and sets.get(b))
            shared = sets.get(a, set()) & sets.get(b, set()) if evaluable else set()
            mental = {d for g in shared for d in diseases.get(g, set())}
            cache[scenario, a, b] = shared, mental
            rows.append(
                {
                    "a": a,
                    "b": b,
                    "scenario": scenario,
                    "evaluable": int(evaluable),
                    "fixed12": int((a, b) in fixed),
                    "shared_genes": len(shared) if evaluable else "",
                    "mental_nodes": len(mental) if evaluable else "",
                    "combined_nodes": len(shared) + len(mental) if evaluable else "",
                    "gene_ids": "|".join(sorted(shared)),
                    "mental_ids": "|".join(sorted(mental)),
                    "gene_rank_available": "",
                    "combined_rank_available": "",
                    "gene_rank_fixed12": "",
                    "combined_rank_fixed12": "",
                }
            )

    for row in rows:
        if not row["evaluable"]:
            continue
        available = [
            x for x in rows if x["scenario"] == row["scenario"] and x["evaluable"]
        ]
        cohort = [x for x in available if x["fixed12"]]
        row["gene_rank_available"] = dense_rank(
            int(row["shared_genes"]), [int(x["shared_genes"]) for x in available]
        )
        row["combined_rank_available"] = dense_rank(
            int(row["combined_nodes"]), [int(x["combined_nodes"]) for x in available]
        )
        if row["fixed12"]:
            row["gene_rank_fixed12"] = dense_rank(
                int(row["shared_genes"]), [int(x["shared_genes"]) for x in cohort]
            )
            row["combined_rank_fixed12"] = dense_rank(
                int(row["combined_nodes"]), [int(x["combined_nodes"]) for x in cohort]
            )

    write(TABLES / "recheck_node_sensitivity.csv", rows)

    # Pair-specific leave-one-gene-out stress test.  Removing the gene also
    # removes disorder nodes that no remaining shared gene supports.
    hub_rows: list[dict[str, object]] = []
    for scenario in SCENARIOS:
        evaluable_pairs = [
            pair_key(p)
            for p in pairs
            if cache[scenario, *pair_key(p)][0]
            or (gene_sets[scenario].get(p["chemical_a"]) and gene_sets[scenario].get(p["chemical_b"]))
        ]
        stressed: dict[tuple[str, str], tuple[str, int, int, int, int]] = {}
        for a, b in evaluable_pairs:
            shared, mental = cache[scenario, a, b]
            candidates = []
            for gene in sorted(shared):
                remaining = shared - {gene}
                after_mental = {d for g in remaining for d in diseases.get(g, set())}
                candidates.append((len(remaining) + len(after_mental), gene, len(mental - after_mental)))
            if candidates:
                after, gene, lost = min(candidates)
            else:
                after, gene, lost = 0, "", 0
            stressed[a, b] = (gene, lost, len(shared), len(mental), after)
        pool = [v[4] for v in stressed.values()]
        for (a, b), (gene, lost, n_gene, n_mental, after) in stressed.items():
            hub_rows.append(
                {
                    "a": a,
                    "b": b,
                    "scenario": scenario,
                    "fixed12": int((a, b) in fixed),
                    "removed_gene": gene,
                    "removed_symbol": symbols.get(gene, ""),
                    "genes_before": n_gene,
                    "mental_before": n_mental,
                    "combined_before": n_gene + n_mental,
                    "mental_nodes_lost": lost,
                    "combined_after": after,
                    "combined_rank_after_available": dense_rank(after, pool),
                }
            )
    write(TABLES / "recheck_hub_impact.csv", hub_rows)

    coverage_rows = []
    for scenario in SCENARIOS:
        scenario_rows = [r for r in rows if r["scenario"] == scenario]
        available = [r for r in scenario_rows if r["evaluable"]]
        zero = [r for r in available if int(r["shared_genes"]) == 0]
        coverage_rows.append(
            {
                "scenario": scenario,
                "observed_pairs": len(scenario_rows),
                "evaluable_pairs": len(available),
                "not_evaluable_pairs": len(scenario_rows) - len(available),
                "evaluable_with_zero_shared_gene": len(zero),
                "fixed_cohort_pairs": len([r for r in scenario_rows if r["fixed12"]]),
            }
        )
    write(TABLES / "recheck_coverage.csv", coverage_rows)

    # Audit how each focal common gene is supported on the two chemical sides.
    source_rows: list[dict[str, object]] = []
    all_sources: dict[tuple[str, str], set[str]] = defaultdict(set)
    for edge in typed_edges:
        if edge["tier"] == "screen":
            all_sources[edge["chemical"], edge["gene_id"]].add(edge["source"])
    for a, b in sorted(FOCAL):
        shared, _ = cache["all", a, b]
        for gene in sorted(shared):
            sources_a = all_sources[a, gene]
            sources_b = all_sources[b, gene]
            source_rows.append(
                {
                    "a": a,
                    "b": b,
                    "gene_id": gene,
                    "symbol": symbols.get(gene, ""),
                    "sources_a": "|".join(sorted(sources_a)),
                    "sources_b": "|".join(sorted(sources_b)),
                    "same_source_support": "|".join(sorted(sources_a & sources_b)),
                    "cross_source_only": int(not bool(sources_a & sources_b)),
                }
            )
    write(TABLES / "recheck_source_support.csv", source_rows)

    surveillance = {
        (r["a"], r["b"]): r for r in read(TABLES / "audit5_ranking.csv")
    }
    def winner(scenario):
        first, = [r for r in rows if r["scenario"] == scenario and r["evaluable"]
                  and r["combined_rank_available"].startswith("1/")]
        return first

    main_pair = winner("all")
    alternate = winner("without_EPA_PubChem")
    decision_rows = [
        {
            "criterion": "all_source_common_nodes",
            "selected_pair": f"{main_pair['a']} + {main_pair['b']}",
            "result": (f"{main_pair['combined_nodes']} nodes; {main_pair['combined_rank_available']} available "
                       f"and {main_pair['combined_rank_fixed12']} fixed-cohort"),
            "interpretation": "primary molecular interaction candidate under the course common-node rule",
        },
        {
            "criterion": "strict_source_exclusion_common_nodes",
            "selected_pair": f"{alternate['a']} + {alternate['b']}",
            "result": (f"{alternate['combined_nodes']} nodes; {alternate['combined_rank_available']} "
                       "after excluding EPA and PubChem"),
            "interpretation": "countercandidate under joint source exclusion",
        },
        {
            "criterion": "human_symptom_surveillance",
            "selected_pair": "Piperonyl butoxide + Pyrethrins",
            "result": (
                f"{surveillance['Piperonyl butoxide', 'Pyrethrins']['cases']} of 111 listings; "
                f"BH q={float(surveillance['Piperonyl butoxide', 'Pyrethrins']['q']):.3f}"
            ),
            "interpretation": "product and symptom surveillance priority",
        },
    ]
    write(TABLES / "recheck_decision.csv", decision_rows)

    # Regression comparison with the previously published two-scenario table.
    prior = read(TABLES / "week14_nodes.csv")
    index = {(r["scenario"], r["a"], r["b"]): r for r in rows}
    for old in prior:
        new = index[old["scenario"], old["a"], old["b"]]
        expected = (old["genes"], old["mental_ids"], old["nodes"])
        actual = (
            str(new["shared_genes"]) if new["evaluable"] else "",
            str(new["mental_nodes"]) if new["evaluable"] else "",
            str(new["combined_nodes"]) if new["evaluable"] else "",
        )
        if expected != actual:
            raise ValueError((old["scenario"], old["a"], old["b"], expected, actual))

    for row in rows:
        if (row["a"], row["b"]) in FOCAL and row["scenario"] in {
            "all", "without_EPA_PubChem"
        }:
            print(
                row["scenario"], row["a"], "+", row["b"],
                row["shared_genes"], row["mental_nodes"], row["combined_nodes"],
                row["combined_rank_available"], row["combined_rank_fixed12"],
            )


if __name__ == "__main__":
    main()
