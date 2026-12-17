"""Search Europe PMC for literature that co-mentions each of the 48 product pairs.

The saved table is a screening audit.  A positive human-neuro conclusion requires
manual confirmation of population, exposure, comparator, and outcome in the
title/abstract metadata returned by Europe PMC.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests


ALIASES = {
    "Piperonyl butoxide": ["piperonyl butoxide"],
    "Pyrethrins": ["pyrethrin", "pyrethrins", "pyrethrum"],
    "페퍼민트오일": ["peppermint oil", "Mentha piperita oil"],
    "d-Phenothrin": ["d-phenothrin", "phenothrin", "sumithrin"],
    "Zeta-Cypermethrin": ["zeta-cypermethrin", "cypermethrin"],
    "α-Cypermethrin": ["alpha-cypermethrin", "cypermethrin"],
    "(Z)-9-octadecenoic acid": ["oleic acid"],
    "Polyoxyethylene octylphenylether": ["polyoxyethylene octylphenyl ether", "octoxynol"],
    "Polyoxyethylene(1,1,3,3-tetramethylbutyl) phenyl ether": ["polyoxyethylene tetramethylbutyl phenyl ether", "Nonidet P-40"],
    "Sodium dodecyl sulfate": ["sodium dodecyl sulfate", "SDS"],
    "Sorbitan monooleate": ["sorbitan monooleate", "Span 80"],
}

HUMAN = re.compile(r"\b(human\w*|patient\w*|participant\w*|volunteer\w*|cohort\w*|child\w*|adult\w*|prenatal\w*|pregnan\w*|clinical\w*|case report\w*|poison control\w*)", re.I)
NEURO = re.compile(r"\b(neuro\w*|brain\w*|cognit\w*|mental\w*|psychi\w*|depress\w*|anxi\w*|schizophren\w*|autis\w*|seizure\w*|convulsion\w*|paresthes\w*|paraesthes\w*|develop\w*|behavio\w*|headache\w*|dizz\w*)", re.I)
EXPOSURE = re.compile(r"\b(expos\w*|poison\w*|intoxic\w*|toxic\w*|adverse\w*|mixture\w*|combin\w*|co-?expos\w*|product\w*|spray\w*|insecticide\w*|pesticide\w*)", re.I)


def terms(name: str) -> list[str]:
    return ALIASES.get(name, [name])


def clause(name: str) -> str:
    return "(" + " OR ".join(f'TITLE_ABS:\"{x}\"' for x in terms(name)) + ")"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--page-size", type=int, default=100)
    args = parser.parse_args()
    root = args.root
    pairs = pd.read_csv(root / "experiment/tables/case_pair_shared_evidence.csv", dtype=str).fillna("")
    endpoint = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
    def search(item):
        pair_index, pair = item
        a, b = pair["chemical_a"], pair["chemical_b"]
        query = f"{clause(a)} AND {clause(b)}"
        status, error, total = "success", "", 0
        source_url = endpoint
        try:
            response = requests.get(endpoint, params={"query": query, "format": "json", "pageSize": args.page_size,
                                                     "resultType": "core"}, timeout=40)
            response.raise_for_status()
            source_url = response.url
            payload = response.json()
            total = int(payload["hitCount"])
            records = payload.get("resultList", {}).get("result", [])
        except (requests.RequestException, ValueError, KeyError, json.JSONDecodeError) as exc:
            status, error, records = "request_failed", f"{type(exc).__name__}: {exc}", []
        local = []
        if not records:
            local.append({"pair_index": pair_index + 1, "chemical_a": a, "chemical_b": b,
                         "query": query, "query_status": status, "total_hits": total,
                         "returned_hits": 0, "pmid": "", "pmcid": "", "year": "", "title": "",
                         "human_terms": False, "neuro_terms": False,
                         "exposure_terms": False, "human_neuro_screen": False,
                         "manual_classification": "search_failed" if status != "success" else "no_co_mention",
                         "screening_note": error or "No title/abstract co-mention returned by this exact-name/alias query.",
                         "source_url": source_url,
                         "retrieved_at": date.today().isoformat()})
        for record in records:
            title = record.get("title", "") or ""
            abstract = record.get("abstractText", "") or ""
            text = title + " " + abstract
            human, neuro, exposure = bool(HUMAN.search(text)), bool(NEURO.search(text)), bool(EXPOSURE.search(text))
            candidate = human and neuro and exposure
            local.append({"pair_index": pair_index + 1, "chemical_a": a, "chemical_b": b,
                         "query": query, "query_status": status, "total_hits": total,
                         "returned_hits": len(records), "pmid": record.get("pmid", ""),
                         "pmcid": record.get("pmcid", ""), "year": record.get("pubYear", ""),
                         "title": title, "human_terms": human,
                         "neuro_terms": neuro, "exposure_terms": exposure,
                         "human_neuro_screen": candidate,
                         "manual_classification": "candidate_for_manual_review" if candidate else "not_human_neuro_screen",
                         "screening_note": "Keyword screen only; inspect design and outcome before treating as human evidence.",
                         "source_url": f"https://europepmc.org/article/MED/{record.get('pmid')}" if record.get("pmid") else
                                       f"https://europepmc.org/article/PMC/{record.get('pmcid')}",
                         "retrieved_at": date.today().isoformat()})
        return local
    rows: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for local in pool.map(search, list(pairs.iterrows())):
            rows.extend(local)
    out = pd.DataFrame(rows)
    out.to_csv(root / "data/papers48_screen.csv", index=False)
    summary = out.groupby(["pair_index", "chemical_a", "chemical_b"], as_index=False).agg(
        query_status=("query_status", "first"), total_hits=("total_hits", "max"),
        returned_records=("title", lambda x: int(x.ne("").sum())),
        keyword_human_neuro_candidates=("human_neuro_screen", "sum"),
        pmids=("pmid", lambda x: "|".join(sorted(set(x[x.ne("")])))),
    )
    summary["interpretation"] = summary.apply(
        lambda x: "request failed" if x.query_status != "success" else
        ("no co-mention in title/abstract search" if x.total_hits == 0 else
         ("manual review required" if x.keyword_human_neuro_candidates else "co-mention found; screen did not identify a human neuro/mental exposure study")), axis=1)
    summary.to_csv(root / "data/papers48_summary.csv", index=False)
    review = summary[["pair_index", "chemical_a", "chemical_b", "query_status", "total_hits",
                      "returned_records", "keyword_human_neuro_candidates"]].copy()
    review["direct_human_pair_exposure"] = False
    review["direct_human_neuro_or_mental_outcome"] = False
    review["best_human_record"] = ""
    review["manual_evidence_class"] = "no direct human pair neuro/mental study identified in returned title/abstract records"
    review["manual_note"] = "Keyword candidates were rejected when they were animal/vector studies, analytical methods, reviews, in vitro studies, or did not study both named ingredients as human exposures."
    annotations = {
        1: ("PMID 15018801; PMID 15538961", "human biological-matrix analytical methods", "Both compounds were analytes; no participant exposure-outcome comparison."),
        4: ("PMID 19306908; PMID 8132164", "direct human pair context without a neuro/mental endpoint", "Poison-control surveillance emphasized dermal/respiratory events; dermal absorption study measured uptake. PMID 23768029 involved PBO with bifenthrin and esbiothrin, not the named pyrethrins pair."),
        6: ("PMID 40795420", "computational respiratory-mechanism article", "Human wording did not constitute a two-ingredient neuro/mental exposure study."),
        8: ("PMID 40559739", "direct human product context without a neuro/mental endpoint", "Children were studied for malaria prevention with deltamethrin-PBO nets, not neurotoxicity or mental health."),
        9: ("PMID 15018801; PMID 40795420", "analytical or computational context", "No two-ingredient human neuro/mental outcome was measured."),
    }
    for index, (record, cls, note) in annotations.items():
        mask = review.pair_index.eq(index)
        review.loc[mask, ["best_human_record", "manual_evidence_class", "manual_note"]] = [record, cls, note]
        if index in (4, 8):
            review.loc[mask, "direct_human_pair_exposure"] = True
    review.to_csv(root / "data/papers48_review.csv", index=False)
    print(f"pairs={len(summary)} failures={(summary.query_status != 'success').sum()} hits={(summary.total_hits > 0).sum()} candidates={summary.keyword_human_neuro_candidates.sum()}")


if __name__ == "__main__":
    main()
