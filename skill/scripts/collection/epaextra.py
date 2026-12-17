"""Extract exact-CAS active human single-gene ToxCast records.

The source is EPA invitrodb v4.3.  Chemical identity is checked against an
exact CAS synonym returned by PubChem before an EPA DTXSID is accepted.
"""
from __future__ import annotations

import concurrent.futures
from datetime import date
import os
from pathlib import Path
import re
import tarfile
import tempfile

import pandas as pd
import requests


ROOT = Path(__file__).resolve().parents[3]
TARGET_URL = "https://clowder.edap-cluster.com/api/files/68af6bd3e4b02565fc7c3aa0"
ARCHIVE_URL = "https://clowder.edap-cluster.com/api/files/6a85a260e4b0731a36bd04cc"


def download(url: str, path: Path) -> None:
    if path.exists():
        return
    with requests.get(url, stream=True, timeout=120) as response:
        response.raise_for_status()
        with path.open("wb") as handle:
            for chunk in response.iter_content(1024 * 1024):
                handle.write(chunk)


def main() -> None:
    crosswalk = pd.read_csv(ROOT / "experiment/tables/chemical_identifier_crosswalk.csv", dtype=str).fillna("")
    with tempfile.TemporaryDirectory(prefix="epa43-") as work:
        work = Path(work)
        target_path = work / "targets.xlsx"
        archive_path = work / "pubchem.zip"
        download(TARGET_URL, target_path)
        download(ARCHIVE_URL, archive_path)
        targets = pd.read_excel(target_path)
        human = targets[(targets.target_type == "entrez_gene_id") & (targets.ncbi_taxon_id == 9606)].copy()
        all_gene_counts = targets[targets.target_type == "entrez_gene_id"].groupby("aeid").target_id.nunique()
        human_counts = human.groupby("aeid").target_id.nunique()
        single = set(all_gene_counts[all_gene_counts == 1].index) & set(human_counts[human_counts == 1].index)
        human = human[human.aeid.isin(single)].drop_duplicates("aeid").set_index("aeid")

        identities = []
        for row in crosswalk.itertuples():
            if not row.pubchem_cid.isdigit():
                identities.append([row.chemical_name, row.cas, row.pubchem_cid, "", False, "no PubChem CID"])
                continue
            url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{row.pubchem_cid}/synonyms/JSON"
            synonyms = requests.get(url, timeout=30).json()["InformationList"]["Information"][0]["Synonym"]
            dtxsid = next((value for value in synonyms if re.fullmatch(r"DTXSID\d+", value)), "")
            exact = row.cas in synonyms
            note = "eligible" if dtxsid and exact else "DTXSID missing or project CAS absent from PubChem synonyms"
            identities.append([row.chemical_name, row.cas, row.pubchem_cid, dtxsid, exact, note])
        identity = pd.DataFrame(identities, columns=["chemical_name", "cas", "pubchem_cid", "dtxsid", "cas_exact", "identity_note"])
        eligible = identity[identity.cas_exact & identity.dtxsid.ne("")]
        dtxsids = set(eligible.dtxsid)

        with tarfile.open(archive_path) as archive:
            archive.extractall(work / "archive", filter="data")
        files = {}
        for path in (work / "archive").rglob("*.xlsx"):
            match = re.search(r"aeid(\d+)_", path.name)
            if match:
                files[int(match.group(1))] = path

        def read_endpoint(aeid: int) -> list:
            path = files.get(aeid)
            if path is None:
                return []
            result = pd.read_excel(path, sheet_name="Results", usecols=[
                "PUBCHEM_EXT_DATASOURCE_REGID", "PUBCHEM_ACTIVITY_OUTCOME", "PUBCHEM_ACTIVITY_URL"
            ])
            result = result[result.PUBCHEM_ACTIVITY_OUTCOME == 2].copy()
            result["dtxsid"] = result.PUBCHEM_ACTIVITY_URL.fillna("").str.extract(r"(DTXSID\d+)")
            return [(aeid, *values) for values in result[result.dtxsid.isin(dtxsids)][
                ["dtxsid", "PUBCHEM_EXT_DATASOURCE_REGID"]].itertuples(index=False, name=None)]

        rows = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
            for values in pool.map(read_endpoint, list(human.index)):
                rows.extend(values)
        records = []
        for aeid, dtxsid, sample_id in rows:
            assay = human.loc[aeid]
            for chemical in eligible[eligible.dtxsid == dtxsid].itertuples():
                records.append([chemical.chemical_name, chemical.cas, dtxsid, int(assay.target_id),
                                assay.official_symbol, aeid, assay["assay_component_endpoint_name.x"], sample_id])
        raw = pd.DataFrame(records, columns=["chemical_name", "cas", "dtxsid", "gene_id", "gene_symbol",
                                             "aid", "assay_endpoint", "sample_id"])
        edges = raw.groupby(["chemical_name", "cas", "dtxsid", "gene_id", "gene_symbol", "aid", "assay_endpoint"],
                            as_index=False).agg(active_sample_count=("sample_id", "nunique"))
        edges["source_url"] = "https://comptox.epa.gov/dashboard/assay-endpoints/"
        edges["release"] = "invitrodb v4.3 (August 2025); PubChem submission archive 19 August 2026"
        edges["retrieved_at"] = date.today().isoformat()
        edges.to_csv(ROOT / "data/epaextra_edges.csv", index=False)

        counts = edges.groupby("chemical_name").agg(active_edges=("aid", "size"), active_genes=("gene_id", "nunique"))
        audit = identity.merge(counts, left_on="chemical_name", right_index=True, how="left")
        audit[["active_edges", "active_genes"]] = audit[["active_edges", "active_genes"]].fillna(0).astype(int)
        audit["release"] = "invitrodb v4.3"
        audit["retrieved_at"] = date.today().isoformat()
        audit.to_csv(ROOT / "data/epaextra_coverage.csv", index=False)
        pairs = pd.read_csv(ROOT / "experiment/tables/network48.csv")
        by_name = edges.groupby('chemical_name').gene_id.agg(set).to_dict()
        result = []
        for a,b in zip(pairs.chemical_a,pairs.chemical_b):
            left,right = by_name.get(a,set()),by_name.get(b,set())
            result.append([a,b,len(left),len(right),len(left & right),bool(left and right)])
        pd.DataFrame(result,columns="chemical_a chemical_b epa_genes_a epa_genes_b epa_shared_genes epa_pair_covered".split()).to_csv(ROOT / "data/epaextra_pair_coverage.csv",index=False)
        print(f"chemicals={len(audit)} exact_cas={audit.cas_exact.sum()} active={audit.active_genes.gt(0).sum()} edges={len(edges)}")


if __name__ == "__main__":
    main()
