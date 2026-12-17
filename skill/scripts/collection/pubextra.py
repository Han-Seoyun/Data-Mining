"""Freeze active PubChem BioAssay target-gene links for exact project chemicals."""
from __future__ import annotations

import concurrent.futures
import json
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[3]
PUG = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


def get_json(url: str, attempts: int = 3, allow_not_found: bool = False) -> dict:
    for attempt in range(attempts):
        try:
            response = requests.get(url, timeout=60)
            if allow_not_found and response.status_code == 404:
                return {}
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError):
            if attempt + 1 == attempts:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("unreachable")


def main() -> None:
    crosswalk = pd.read_csv(ROOT / "experiment/tables/chemical_identifier_crosswalk.csv")
    candidates = crosswalk[crosswalk.pubchem_cid.notna()].copy()
    candidates["pubchem_cid"] = candidates.pubchem_cid.astype("int64")

    def retrieve(record):
        cid = int(record.pubchem_cid)
        synonyms = get_json(f"{PUG}/compound/cid/{cid}/synonyms/JSON")["InformationList"]["Information"][0].get("Synonym", [])
        cas_match = str(record.cas) in synonyms
        status = str(record.pubchem_identity_status)
        exact = cas_match and status not in {"named_salt_concept", "named_mixture_concept"}
        rows = []
        if exact:
            table = get_json(f"{PUG}/compound/cid/{cid}/assaysummary/JSON", allow_not_found=True).get("Table", {})
            columns = table.get("Columns", {}).get("Column", [])
            for row in table.get("Row", []):
                values = row.get("Cell", [])
                values += [""] * (len(columns) - len(values))
                item = dict(zip(columns, values))
                if item.get("Activity Outcome") == "Active" and str(item.get("Target GeneID", "")).isdigit():
                    rows.append({"chemical_name": record.chemical_name, "cas": record.cas, "pubchem_cid": cid,
                                 "gene_id": int(item["Target GeneID"]), "aid": item.get("AID", ""),
                                 "assay_name": item.get("Assay Name", ""),
                                 "source_url": f"https://pubchem.ncbi.nlm.nih.gov/bioassay/{item.get('AID', '')}"})
        audit = {"chemical_name": record.chemical_name, "cas": record.cas, "pubchem_cid": cid,
                 "identity_status": status, "cas_in_pubchem_synonyms": cas_match,
                 "eligible_exact_structure": exact, "active_target_rows_before_human_filter": len(rows),
                 "retrieved_at": date.today().isoformat(),
                 "assay_summary_url": f"{PUG}/compound/cid/{cid}/assaysummary/JSON"}
        return audit, rows

    audits, active = [], []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for audit, rows in pool.map(retrieve, candidates.itertuples(index=False)):
            audits.append(audit)
            active.extend(rows)

    gene_ids = sorted({row["gene_id"] for row in active})
    gene_map = {}
    for start in range(0, len(gene_ids), 150):
        ids = gene_ids[start:start + 150]
        if not ids:
            continue
        payload = get_json(f"{EUTILS}/esummary.fcgi?db=gene&id={','.join(map(str, ids))}&retmode=json")
        for gene_id in ids:
            item = payload["result"].get(str(gene_id), {})
            gene_map[gene_id] = (item.get("name", ""), item.get("organism", {}).get("scientificname", ""))

    raw = pd.DataFrame(active)
    if raw.empty:
        raw = pd.DataFrame(columns=["chemical_name", "cas", "pubchem_cid", "gene_id", "aid", "assay_name", "source_url"])
    raw["gene_symbol"] = raw.gene_id.map(lambda gene_id: gene_map.get(gene_id, ("", ""))[0])
    raw["target_organism"] = raw.gene_id.map(lambda gene_id: gene_map.get(gene_id, ("", ""))[1])
    if raw.gene_symbol.eq("").any() or raw.target_organism.eq("").any():
        raise ValueError("NCBI Gene did not resolve every active Target GeneID")
    raw = raw.sort_values(["chemical_name", "gene_id", "aid", "assay_name"], kind="stable")
    raw.to_csv(ROOT / "data/pubextra_active_targets.csv", index=False)
    human = raw[raw.target_organism.eq("Homo sapiens")].copy()
    human[["chemical_name", "gene_id", "gene_symbol", "aid", "source_url"]].drop_duplicates().sort_values(
        ["chemical_name", "gene_symbol", "aid"], kind="stable").to_csv(ROOT / "data/pubextra_edges.csv", index=False)
    audit = pd.DataFrame(audits).sort_values("chemical_name", kind="stable")
    counts = human.groupby("chemical_name").size()
    audit["active_human_target_rows"] = audit.chemical_name.map(counts).fillna(0).astype(int)
    audit.to_csv(ROOT / "data/pubextra_coverage.csv", index=False)
    pair_source = pd.read_csv(ROOT / "experiment/tables/network48.csv")
    gene_sets = human.groupby("chemical_name").gene_id.agg(lambda values: set(values)).to_dict()
    pair_rows = []
    for pair in pair_source.itertuples(index=False):
        left, right = gene_sets.get(pair.chemical_a, set()), gene_sets.get(pair.chemical_b, set())
        pair_rows.append({"chemical_a": pair.chemical_a, "chemical_b": pair.chemical_b,
                          "previous_ctd_covered": bool(pair.ctd_covered),
                          "pubchem_genes_a": len(left), "pubchem_genes_b": len(right),
                          "pubchem_both_covered": bool(left and right),
                          "pubchem_shared_genes": len(left & right),
                          "pubchem_shared_gene_ids": "|".join(map(str, sorted(left & right)))})
    pd.DataFrame(pair_rows).to_csv(ROOT / "data/pubextra_pair_coverage.csv", index=False)
    missing = [row for row in pair_rows if not row["previous_ctd_covered"]]
    if len(audit) != 21 or int(audit.eligible_exact_structure.sum()) != 18 or len(missing) != 41:
        raise ValueError("Coverage universe changed; inspect the new source records")
    print(f"CID candidates={len(audit)} exact={audit.eligible_exact_structure.sum()} active human rows={len(human)} chemicals={human.chemical_name.nunique()} "
          f"missing-pairs both-covered={sum(row['pubchem_both_covered'] for row in missing)}/{len(missing)}")


if __name__ == "__main__":
    main()
