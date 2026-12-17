from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import re
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import requests


import tempfile
ROOT = Path(__file__).resolve().parents[3] / "data/upstream"
OUT = Path(tempfile.mkdtemp(prefix="neurotox-collection-"))
OUT.mkdir(exist_ok=True)
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "neurotox-data-integration/1.0"

AOP_URL = "https://aopwiki.org/aops/442.json"
CHEMBL = "https://www.ebi.ac.uk/chembl/api/data"
CTD_DISEASES = "https://ctdbase.org/reports/CTD_diseases.tsv.gz"
CTD_GENE_DISEASES = "https://ctdbase.org/reports/CTD_curated_genes_diseases.tsv.gz"
CHEMICAL_XLSX = ROOT / "inventory/Insecticide_Ingredient_Combinations_Analyzed.xlsx"
CTD_CHEM_GENE = ROOT / "ctd/ctd_chemical_gene_interactions.csv"

AOP_KER_PAGE_IDS = [2605, 2625, 3242, 3243, 749, 748]
AOP_EVENT_LEVEL = {
    1353: "Molecular",
    1977: "Cellular",
    1983: "Cellular",
    2005: "Cellular",
    757: "Tissue",
    758: "Tissue",
    402: "Individual",
}
AOP_EVENT_CONTEXT = {
    1353: ("eukaryotic cell", "voltage-gated sodium channel activity (GO:0005248)", "All life stages", "High"),
    1977: ("nervous system", "voltage-gated sodium channel complex (GO:0001518)", "All life stages", "High"),
    1983: ("", "action potential (GO:0001508)", "All life stages", "High"),
    2005: ("neuron; brain", "synapse (GO:0045202)", "During brain development", "High"),
    757: ("brain", "hippocampal formation (UBERON:0002421)", "During brain development", "High"),
    758: ("brain", "chemical synaptic transmission; synapse", "During brain development", "Moderate"),
    402: ("individual", "learning or memory (GO:0007611); cognition (GO:0050890)", "All life stages", "High"),
}
KER_BIOLOGICAL_PLAUSIBILITY = ["Strong", "Strong", "Strong", "Strong", "Strong", "Strong"]
KER_EMPIRICAL_EVIDENCE = ["Strong", "Strong", "Moderate", "Moderate", "Moderate-Strong", "Strong"]
AOP_EVENT_PATHWAY = {
    1353: "Voltage-gated sodium channel / VGSC",
    1977: "Sodium-channel gating kinetics",
    1983: "Action-potential generation",
    2005: "Neurotransmission and synaptic development",
    757: "Hippocampal neuroanatomy",
    758: "Hippocampal synaptic plasticity and physiology",
    402: "Learning, memory and cognition",
}
AOP_EVENT_TITLE = {
    1353: "Binding to voltage-gated sodium channel",
    1977: "Disruption of sodium channel gating kinetics",
    1983: "Disruption, action potential generation",
    2005: "Altered neurotransmission in development",
    757: "Hippocampal anatomy, Altered",
    758: "Hippocampal Physiology, Altered",
    402: "Cognitive function, decreased",
}
AOP_PATTERNS = {
    1353: re.compile(r"voltage.?gated sodium|sodium channel|\bnav\d|\bscn\d", re.I),
    1977: re.compile(r"sodium channel|sodium current|gating kinetics|\bnav\d|\bscn\d", re.I),
    1983: re.compile(r"action potential|firing rate|microelectrode|\bmea\b", re.I),
    2005: re.compile(r"neurotransmission|neurite|synap|neuroprogenitor|neuronal differentiation|neuronal migration", re.I),
    757: re.compile(r"hippocamp|neurite|dendrit|synaptogenesis", re.I),
    758: re.compile(r"hippocamp|long.?term potentiation|\bltp\b|synaptic plasticity", re.I),
    402: re.compile(r"cogniti|learning|memory", re.I),
}
SCN_GENES = [
    "SCN1A", "SCN2A", "SCN3A", "SCN4A", "SCN5A", "SCN8A", "SCN9A",
    "SCN10A", "SCN11A", "SCN1B", "SCN2B", "SCN3B", "SCN4B",
]
NEURONAL_SCN = {"SCN1A", "SCN2A", "SCN3A", "SCN8A", "SCN9A", "SCN10A", "SCN11A", "SCN1B", "SCN2B", "SCN3B", "SCN4B"}
CHEMBL_IDENTITY = {
    "Bifenthrin": ("CHEMBL2227975", "exact_structure", ""),
    "Ethoxylated castor oil": ("CHEMBL2107950", "identity_candidate", "Polyoxyl 35 castor oil candidate; ethoxylation grade not specified"),
    "Cyphenothrin": ("CHEMBL3182113", "exact_structure", ""),
    "Imiprothrin": ("CHEMBL1437391", "stereoisomer_candidate", "Source stereochemistry unspecified"),
    "d-Phenothrin": ("CHEMBL1322884", "exact_stored_structure", ""),
    "Prallethrin": ("CHEMBL1876311", "stereoisomer_candidate", "Source stereochemistry unspecified"),
    "Bis(2-ethylhexyl) maleate": ("CHEMBL1881816", "exact_structure", ""),
    "Deltamethrin": ("CHEMBL1593566", "exact_structure", ""),
    "Sodium dodecyl sulfate": ("CHEMBL23393", "exact_structure", ""),
    "Piperonyl butoxide": ("CHEMBL1201131", "exact_structure", ""),
    "Etofenprox": ("CHEMBL2105573", "exact_structure", ""),
    "Lambda-cyhalothrin": ("CHEMBL2251732", "exact_stereochemical_structure", ""),
    "Metofluthrin": ("CHEMBL3561952", "exact_structure", ""),
    "Permethrin": ("CHEMBL1525", "exact_structure", ""),
    "Polyoxyethylene sorbitan monooleate": ("CHEMBL1697847", "named_polymer_concept", "Polysorbate 80 concept"),
    "Polyoxyethylene Sorbitan Trioleate": ("CHEMBL2107937", "named_polymer_concept", "Polysorbate 85 concept"),
    "Polyethylene glycol monostearate": ("CHEMBL2355383", "representative_fragment_candidate", "Discrete glycol monostearate does not represent variable PEG ester"),
    "Sorbitan monooleate": ("CHEMBL1894187", "exact_structure", ""),
    "Pyrethrins": ("CHEMBL2108766", "named_mixture_concept", "Pyrethrum extract concept"),
    "α-Hydro-ω-hydroxypoly(oxy-1,2-ethanediyl)": ("CHEMBL1201478", "named_polymer_concept", "Polyethylene glycol concept"),
    "페퍼민트오일": ("CHEMBL2108758", "named_mixture_concept", "Peppermint oil concept"),
    "Transfluthrin": ("CHEMBL3184657", "exact_structure", ""),
    "(Z)-9-octadecenoic acid": ("CHEMBL8659", "exact_structure", "Oleic acid"),
    "α-Cypermethrin": ("CHEMBL373204", "identity_candidate", "Name matches alpha-cypermethrin but ChEMBL structure is non-stereochemical"),
}
PUBCHEM_CORRECTIONS = {
    "Zeta-Cypermethrin": (12617362, "exact_stereochemical_structure", "Replaced generic cypermethrin CID 2912"),
    "Pyrethrins": (60202781, "named_mixture_concept", "Mixture concept, not a single discrete structure"),
    "Calcium dodecylbenzenesulfonate": (156614057, "named_salt_concept", "Commercial/UVCB identity may vary"),
    "α-Cypermethrin": (93357, "exact_stereochemical_structure", ""),
}
EXACT_CHEMBL_IDENTITY = {"exact_structure", "exact_stereochemical_structure", "exact_stored_structure"}
SCN_CHEMBL_TARGETS = [
    "CHEMBL1845", "CHEMBL4187", "CHEMBL5163", "CHEMBL2072", "CHEMBL1980",
    "CHEMBL3585", "CHEMBL5202", "CHEMBL4296", "CHEMBL5451", "CHEMBL5167",
    "CHEMBL2096682", "CHEMBL2331043", "CHEMBL4523624", "CHEMBL4523668",
    "CHEMBL4523669", "CHEMBL4523670", "CHEMBL4523671", "CHEMBL4523672",
    "CHEMBL4630760", "CHEMBL4630762", "CHEMBL4630763", "CHEMBL4630765",
]


def get_json(url: str, params: dict | None = None, retries: int = 3) -> dict:
    for attempt in range(retries):
        response = SESSION.get(url, params=params, timeout=120)
        if response.ok:
            return response.json()
        if attempt + 1 == retries:
            response.raise_for_status()
        time.sleep(2 ** attempt)
    raise RuntimeError("unreachable")


def get_bytes(url: str) -> bytes:
    response = SESSION.get(url, timeout=240)
    response.raise_for_status()
    return response.content


def write_csv(frame: pd.DataFrame, name: str) -> None:
    frame.to_csv(OUT / name, index=False)


def mygene_query(queries: list[str], scopes: str) -> pd.DataFrame:
    rows = []
    unique = list(dict.fromkeys(str(x) for x in queries if str(x) and str(x) != "nan"))
    for start in range(0, len(unique), 500):
        chunk = unique[start:start + 500]
        response = SESSION.post(
            "https://mygene.info/v3/query",
            data={
                "q": ",".join(chunk), "scopes": scopes,
                "fields": "symbol,name,entrezgene,ensembl.gene,uniprot.Swiss-Prot",
                "species": "human",
            },
            timeout=120,
        )
        response.raise_for_status()
        payload = response.json()
        hits = payload if isinstance(payload, list) else payload.get("hits", [])
        for hit in hits:
            uniprot = hit.get("uniprot", {})
            accession = uniprot.get("Swiss-Prot", "") if isinstance(uniprot, dict) else ""
            if isinstance(accession, list):
                accession = "|".join(accession)
            rows.append(
                {
                    "query": hit.get("query", ""),
                    "gene_symbol": hit.get("symbol", ""),
                    "gene_name": hit.get("name", ""),
                    "entrez_gene_id": hit.get("entrezgene", ""),
                    "uniprot_accession": accession,
                    "notfound": bool(hit.get("notfound", False)),
                }
            )
    return pd.DataFrame(rows).drop_duplicates("query")


def build_aop442() -> tuple[pd.DataFrame, pd.DataFrame]:
    aop = get_json(AOP_URL)
    event_rows = []
    ordered = aop["aop_mies"] + aop["aop_kes"] + aop["aop_aos"]
    relationships = aop["relationships"]
    for index, event in enumerate(ordered, start=1):
        relation = relationships[index - 1] if index <= len(relationships) else {}
        context, ontology_object, life_stage, human_applicability = AOP_EVENT_CONTEXT[event["event_id"]]
        event_rows.append(
            {
                "aop_id": aop["id"],
                "aop_title": aop["title"],
                "sequence": index,
                "event_type": {"MolecularInitiatingEvent": "MIE", "KeyEvent": "KE", "AdverseOutcome": "AO"}[event["event_type"]],
                "event_id": event["event_id"],
                "event_title": event["event"].strip(),
                "biological_level": AOP_EVENT_LEVEL[event["event_id"]],
                "biological_context": context,
                "ontology_process_or_object": ontology_object,
                "pathway_axis": AOP_EVENT_PATHWAY[event["event_id"]],
                "next_event_id": relation.get("downstream_event_id", ""),
                "aop_relationship_record_id": relation.get("relation", ""),
                "ker_page_id": AOP_KER_PAGE_IDS[index - 1] if index <= len(AOP_KER_PAGE_IDS) else "",
                "ker_biological_plausibility_aop_overall": KER_BIOLOGICAL_PLAUSIBILITY[index - 1] if index <= len(AOP_KER_PAGE_IDS) else "",
                "ker_empirical_evidence_aop_overall": KER_EMPIRICAL_EVIDENCE[index - 1] if index <= len(AOP_KER_PAGE_IDS) else "",
                "human_applicability": human_applicability,
                "life_stage": life_stage,
                "prototypical_stressor": "Pyrethrins and Pyrethroids",
                "oecd_status": "WPHA/WNT Endorsed",
                "source_url": f"https://aopwiki.org/events/{event['event_id']}",
                "aop_source_url": "https://aopwiki.org/aops/442",
            }
        )
    event_frame = pd.DataFrame(event_rows)
    write_csv(event_frame, "aop442_key_event_chain.csv")

    annotations = mygene_query(SCN_GENES, "symbol").rename(columns={"query": "input_gene"})
    target_rows = []
    for gene in SCN_GENES:
        hit = annotations[annotations["input_gene"] == gene]
        row = hit.iloc[0].to_dict() if len(hit) else {}
        target_rows.append(
            {
                "aop_id": 442,
                "event_id": 1353,
                "event_title": "Binding to voltage-gated sodium channel",
                "gene_symbol": gene,
                "gene_name": row.get("gene_name", ""),
                "entrez_gene_id": row.get("entrez_gene_id", ""),
                "uniprot_accession": row.get("uniprot_accession", ""),
                "neuronal_relevance": gene in NEURONAL_SCN,
                "mapping_type": "VGSC family mapping; not an AOP-Wiki assertion that every isoform is an empirical AOP442 target",
                "evidence_basis": "AOP442 identifies neuronal VGSC alpha and beta subunits; exact chemical–isoform sensitivity is stressor and species dependent",
                "source_url": "https://aopwiki.org/aops/442",
            }
        )
    target_frame = pd.DataFrame(target_rows)
    write_csv(target_frame, "aop442_human_vgsc_targets.csv")
    (OUT / "aop442_raw.json").write_text(json.dumps(aop, ensure_ascii=False, indent=2), encoding="utf-8")
    return event_frame, target_frame


def load_chemicals() -> pd.DataFrame:
    source = pd.read_excel(CHEMICAL_XLSX, sheet_name="Unique Substances")
    keep = [
        "Canonical name", "CAS", "Role(s)", "Source case IDs", "PubChem CID",
        "Molecular formula", "Molecular weight", "Canonical SMILES", "ChEMBL ID",
    ]
    chemicals = source[keep].rename(
        columns={
            "Canonical name": "chemical_name", "CAS": "cas", "Role(s)": "roles",
            "Source case IDs": "source_case_ids", "PubChem CID": "source_pubchem_cid",
            "Molecular formula": "molecular_formula", "Molecular weight": "molecular_weight",
            "Canonical SMILES": "canonical_smiles", "ChEMBL ID": "source_chembl_id",
        }
    )
    chemicals["source_pubchem_cid"] = pd.to_numeric(chemicals["source_pubchem_cid"], errors="coerce").astype("Int64")
    chemicals["source_chembl_id"] = chemicals["source_chembl_id"].fillna("")
    validated_cid, pubchem_status, pubchem_note = [], [], []
    validated_chembl, chembl_status, chembl_note = [], [], []
    for row in chemicals.itertuples(index=False):
        if row.chemical_name in PUBCHEM_CORRECTIONS:
            cid, status, note = PUBCHEM_CORRECTIONS[row.chemical_name]
        elif pd.notna(row.source_pubchem_cid):
            cid, status, note = int(row.source_pubchem_cid), "source_record_not_revalidated_for_uniqueness", ""
        else:
            cid, status, note = pd.NA, "no_pubchem_record", ""
        validated_cid.append(cid)
        pubchem_status.append(status)
        pubchem_note.append(note)
        chembl_id, identity_status, identity_note = CHEMBL_IDENTITY.get(
            row.chemical_name, ("", "no_exact_match", "")
        )
        validated_chembl.append(chembl_id)
        chembl_status.append(identity_status)
        chembl_note.append(identity_note)
    chemicals["pubchem_cid"] = pd.array(validated_cid, dtype="Int64")
    chemicals["pubchem_identity_status"] = pubchem_status
    chemicals["pubchem_identity_note"] = pubchem_note
    chemicals["chembl_id"] = validated_chembl
    chemicals["chembl_identity_status"] = chembl_status
    chemicals["chembl_identity_note"] = chembl_note
    return chemicals


def chembl_molecule(chembl_id: str) -> dict:
    if not chembl_id:
        return {}
    try:
        return get_json(f"{CHEMBL}/molecule/{chembl_id}.json")
    except requests.HTTPError:
        return {}


def lookup_chembl_exact(name: str) -> str:
    data = get_json(
        f"{CHEMBL}/molecule.json",
        {"pref_name__iexact": name.upper(), "limit": 5},
    )
    molecules = data.get("molecules", [])
    return molecules[0].get("molecule_chembl_id", "") if molecules else ""


def fetch_all_chembl_activities(chembl_id: str) -> list[dict]:
    activities = []
    offset = 0
    while True:
        data = get_json(
            f"{CHEMBL}/activity.json",
            {
                "molecule_chembl_id": chembl_id,
                "target_organism": "Homo sapiens",
                "limit": 1000,
                "offset": offset,
            },
        )
        batch = data.get("activities", [])
        activities.extend(batch)
        total = int(data.get("page_meta", {}).get("total_count", len(activities)))
        offset += len(batch)
        if not batch or offset >= total:
            break
    return activities


def target_details(target_id: str, cache: dict[str, dict]) -> dict:
    if not target_id:
        return {}
    if target_id not in cache:
        try:
            cache[target_id] = get_json(f"{CHEMBL}/target/{target_id}.json")
        except requests.HTTPError:
            cache[target_id] = {}
    return cache[target_id]


def assay_details(assay_id: str, cache: dict[str, dict]) -> dict:
    if not assay_id:
        return {}
    if assay_id not in cache:
        try:
            cache[assay_id] = get_json(f"{CHEMBL}/assay/{assay_id}.json")
        except requests.HTTPError:
            cache[assay_id] = {}
    return cache[assay_id]


def target_gene_fields(target: dict) -> tuple[str, str]:
    genes, accessions = [], []
    for component in target.get("target_components", []) or []:
        if component.get("accession"):
            accessions.append(component["accession"])
        for synonym in component.get("target_component_synonyms", []) or []:
            if synonym.get("syn_type") == "GENE_SYMBOL" and synonym.get("component_synonym"):
                genes.append(synonym["component_synonym"])
    return "|".join(sorted(set(genes))), "|".join(sorted(set(accessions)))


def classify_chembl_activity(activity: dict) -> str:
    comment = str(activity.get("activity_comment") or "").strip().lower()
    validity = str(activity.get("data_validity_comment") or "").strip().lower()
    if validity:
        return "questionable"
    if comment in {"not active", "inactive", "inconclusive", "unspecified"}:
        return comment.replace(" ", "_")
    if comment == "active":
        return "active"
    try:
        pchembl = float(activity.get("pchembl_value"))
    except (TypeError, ValueError):
        pchembl = np.nan
    relation = str(activity.get("standard_relation") or "")
    if np.isfinite(pchembl) and pchembl >= 5 and relation in {"=", "<", "<="}:
        return "active_by_pchembl>=5"
    return "measured_unclassified"


def build_chembl(chemicals: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    inventory_rows, activity_rows = [], []
    target_cache: dict[str, dict] = {}
    assay_cache: dict[str, dict] = {}
    for chemical in chemicals.itertuples(index=False):
        chembl_id = chemical.chembl_id
        if not chembl_id:
            try:
                chembl_id = lookup_chembl_exact(chemical.chemical_name)
            except requests.RequestException:
                chembl_id = ""
        molecule = chembl_molecule(chembl_id)
        max_phase = molecule.get("max_phase")
        try:
            max_phase_numeric = float(max_phase) if max_phase is not None else np.nan
        except (TypeError, ValueError):
            max_phase_numeric = np.nan
        first_approval = molecule.get("first_approval")
        withdrawn = molecule.get("withdrawn_flag")
        approved = bool(max_phase_numeric == 4 and first_approval)
        inventory_rows.append(
            {
                **chemical._asdict(),
                "chembl_id": chembl_id,
                "chembl_pref_name": molecule.get("pref_name", ""),
                "molecule_type": molecule.get("molecule_type", ""),
                "max_phase": max_phase_numeric,
                "first_approval": first_approval,
                "withdrawn_flag": withdrawn,
                "approved_human_drug_in_chembl": approved,
                "approval_interpretation": (
                    f"Approved human drug in ChEMBL; withdrawn_flag={bool(withdrawn)}"
                    if approved
                    else "No ChEMBL evidence of approved human drug; this does not assess pesticide registration"
                ),
                "source_url": f"https://www.ebi.ac.uk/chembl/explore/compound/{chembl_id}" if chembl_id else "",
            }
        )
        if not chembl_id:
            continue
        try:
            activities = fetch_all_chembl_activities(chembl_id)
        except requests.RequestException:
            activities = []
        for activity in activities:
            target_id = activity.get("target_chembl_id", "")
            target = target_details(target_id, target_cache)
            assay_id = activity.get("assay_chembl_id", "")
            assay = assay_details(assay_id, assay_cache)
            genes, accessions = target_gene_fields(target)
            activity_rows.append(
                {
                    "chemical_name": chemical.chemical_name,
                    "cas": chemical.cas,
                    "pubchem_cid": chemical.pubchem_cid,
                    "molecule_chembl_id": chembl_id,
                    "identity_match_level": chemical.chembl_identity_status,
                    "identity_note": chemical.chembl_identity_note,
                    "approved_human_drug_in_chembl": approved,
                    "activity_id": activity.get("activity_id"),
                    "assay_chembl_id": assay_id,
                    "assay_type": activity.get("assay_type"),
                    "assay_confidence_score": assay.get("confidence_score"),
                    "assay_description": activity.get("assay_description"),
                    "target_chembl_id": target_id,
                    "target_pref_name": activity.get("target_pref_name") or target.get("pref_name", ""),
                    "target_type": target.get("target_type", ""),
                    "target_organism": activity.get("target_organism", ""),
                    "gene_symbol": genes,
                    "uniprot_accession": accessions,
                    "standard_type": activity.get("standard_type"),
                    "standard_relation": activity.get("standard_relation"),
                    "standard_value": activity.get("standard_value"),
                    "standard_units": activity.get("standard_units"),
                    "pchembl_value": activity.get("pchembl_value"),
                    "activity_comment": activity.get("activity_comment"),
                    "data_validity_comment": activity.get("data_validity_comment"),
                    "activity_evidence_class": classify_chembl_activity(activity),
                    "assay_variant_accession": activity.get("assay_variant_accession"),
                    "bao_label": activity.get("bao_label"),
                    "source_url": f"https://www.ebi.ac.uk/chembl/explore/activity/{activity.get('activity_id')}",
                }
            )
        time.sleep(0.1)
    inventory = pd.DataFrame(inventory_rows)
    activity_frame = pd.DataFrame(activity_rows)
    write_csv(inventory, "chemical_inventory.csv")
    write_csv(activity_frame, "chembl_human_target_activities.csv")
    pyrethroid_names = {
        "Bifenthrin", "Cyphenothrin", "Imiprothrin", "d-Phenothrin", "Prallethrin",
        "Deltamethrin", "Etofenprox", "Lambda-cyhalothrin", "Metofluthrin",
        "Permethrin", "Pyrethrins", "Transfluthrin", "α-Cypermethrin",
    }
    scn_rows = []
    target_filter = ",".join(SCN_CHEMBL_TARGETS)
    for row in inventory[inventory["chemical_name"].isin(pyrethroid_names) & inventory["chembl_id"].ne("")].itertuples():
        data = get_json(
            f"{CHEMBL}/activity.json",
            {
                "molecule_chembl_id": row.chembl_id,
                "target_chembl_id__in": target_filter,
                "limit": 1,
            },
        )
        scn_rows.append(
            {
                "chemical_name": row.chemical_name,
                "molecule_chembl_id": row.chembl_id,
                "identity_match_level": row.chembl_identity_status,
                "human_scn_target_count_checked": len(SCN_CHEMBL_TARGETS),
                "direct_human_scn_activity_count": int(data.get("page_meta", {}).get("total_count", 0)),
                "interpretation": "No ChEMBL direct record; not evidence that biological VGSC activity is absent",
                "source_url": f"{CHEMBL}/activity.json?molecule_chembl_id={row.chembl_id}&target_chembl_id__in={target_filter}",
            }
        )
    write_csv(pd.DataFrame(scn_rows), "chembl_aop442_scn_activity_check.csv")
    return inventory, activity_frame


def pubchem_assay_summary(cid: int) -> pd.DataFrame:
    url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{cid}/assaysummary/CSV"
    response = SESSION.get(url, timeout=180)
    if response.status_code == 404:
        return pd.DataFrame()
    response.raise_for_status()
    return pd.read_csv(io.BytesIO(response.content))


def map_aop_events(text: str) -> list[int]:
    normalized = re.sub(r"[_/]+", " ", text or "")
    return [event_id for event_id, pattern in AOP_PATTERNS.items() if pattern.search(normalized)]


def pubchem_assay_description(aid: int) -> tuple[str, str]:
    url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/assay/aid/{aid}/description/JSON"
    try:
        payload = get_json(url)
        return json.dumps(payload, ensure_ascii=False), "success"
    except requests.RequestException as error:
        return "", f"http_error:{type(error).__name__}"


def classify_assay_system(text: str) -> tuple[str, str, bool]:
    lowered = text.lower()
    organism = "Unknown"
    if re.search(r"homo sapiens|\bhuman\b|\bhnp1\b|\bicell", lowered):
        organism = "Homo sapiens"
    elif re.search(r"rattus norvegicus|\brat\b", lowered):
        organism = "Rattus norvegicus"
    elif re.search(r"mus musculus|\bmouse\b|murine", lowered):
        organism = "Mus musculus"
    elif re.search(r"danio rerio|zebrafish", lowered):
        organism = "Danio rerio"
    if re.search(r"primary .*neuron|primary cortical", lowered):
        system_type = "primary_cell"
    elif re.search(r"neural progenitor|neuroprogenitor|\bhnp1\b", lowered):
        system_type = "stem_or_progenitor_cell"
    elif re.search(r"cell[- ]free|biochemical|purified enzyme|recombinant protein", lowered):
        system_type = "cell_free_or_recombinant"
    elif re.search(r"cell line|hek ?293|sh-sy5y|neuroblastoma", lowered):
        system_type = "established_cell_line"
    elif re.search(r"whole organism|in vivo", lowered):
        system_type = "whole_organism"
    else:
        system_type = "unknown"
    return organism, system_type, organism == "Homo sapiens"


def pubchem_evidence_tier(event_id: int, assay_text: str, human_target: bool) -> tuple[str, str]:
    text = assay_text.lower()
    if event_id in {1353, 1977} and (
        re.search(r"voltage.?gated sodium|\bnav\d|\bscn\d", text)
        or (human_target and "sodium channel" in text)
    ):
        return "DIRECT_KE", "VGSC/Nav binding or gating wording/target"
    if event_id == 1983 and re.search(r"action potential|firing rate|microelectrode|\bmea[_ -]", text):
        return "KE_SUPPORTIVE", "action-potential or neural firing phenotype"
    if event_id == 2005 and re.search(r"neurotransmission|synaptic transmission|synaptogenesis", text):
        return "KE_SUPPORTIVE", "neurotransmission/synaptic endpoint"
    if event_id in {757, 758} and "hippocamp" in text:
        return "KE_SUPPORTIVE", "hippocampal structural/functional endpoint"
    if event_id in {2005, 757, 758} and re.search(r"neurite|neuroprogenitor|neural progenitor|synap", text):
        return "RELATED", "neural-development or synaptic phenotype, not exact KE"
    return "KEYWORD_ONLY", "automated keyword candidate requiring assay-level review"


def build_pubchem(chemicals: pd.DataFrame) -> pd.DataFrame:
    rows = []
    gene_ids = []
    for chemical in chemicals.dropna(subset=["pubchem_cid"]).itertuples(index=False):
        cid = int(chemical.pubchem_cid)
        try:
            assays = pubchem_assay_summary(cid)
        except (requests.RequestException, pd.errors.ParserError):
            continue
        for assay in assays.to_dict("records"):
            text = f"{assay.get('Assay Name', '')} {assay.get('Activity Name', '')} {assay.get('Target Accession', '')}"
            events = map_aop_events(text)
            if not events:
                continue
            gene_id = assay.get("Target GeneID")
            if pd.notna(gene_id):
                gene_ids.append(str(int(gene_id)))
            for event_id in events:
                rows.append(
                    {
                        "chemical_name": chemical.chemical_name,
                        "cas": chemical.cas,
                        "cid": cid,
                        "sid": assay.get("SID"),
                        "aid": assay.get("AID"),
                        "activity_outcome": assay.get("Activity Outcome"),
                        "activity_value_uM": assay.get("Activity Value [uM]"),
                        "activity_name": assay.get("Activity Name"),
                        "assay_name": assay.get("Assay Name"),
                        "assay_type": assay.get("Assay Type"),
                        "target_accession": assay.get("Target Accession"),
                        "target_gene_id": int(gene_id) if pd.notna(gene_id) else "",
                        "pubmed_id": assay.get("PubMed ID"),
                        "aop442_event_id": event_id,
                        "aop442_event_title": AOP_EVENT_TITLE[event_id],
                        "aop442_pathway_axis": AOP_EVENT_PATHWAY[event_id],
                        "mapping_method": "keyword mapping to assay title/activity/target; not direct AOP-Wiki evidence",
                        "source_url": f"https://pubchem.ncbi.nlm.nih.gov/bioassay/{int(assay.get('AID'))}" if pd.notna(assay.get("AID")) else "",
                    }
                )
    frame = pd.DataFrame(rows)
    if not frame.empty and gene_ids:
        annotation = mygene_query(gene_ids, "entrezgene").rename(
            columns={"query": "target_gene_id_query", "gene_symbol": "human_gene_symbol"}
        )
        frame["target_gene_id_query"] = frame["target_gene_id"].astype(str)
        frame = frame.merge(
            annotation[["target_gene_id_query", "human_gene_symbol", "gene_name", "uniprot_accession", "notfound"]],
            on="target_gene_id_query", how="left",
        )
        frame["human_target_supported"] = frame["human_gene_symbol"].fillna("").ne("")
        frame = frame.drop(columns=["target_gene_id_query"])
    else:
        frame["human_target_supported"] = False
    if not frame.empty:
        description_cache: dict[int, tuple[str, str]] = {}
        enriched = []
        for row in frame.to_dict("records"):
            aid = int(row["aid"])
            if aid not in description_cache:
                description_cache[aid] = pubchem_assay_description(aid)
            description_text, api_status = description_cache[aid]
            assay_text = f"{row.get('assay_name', '')} {row.get('activity_name', '')} {description_text}"
            organism, system_type, system_is_human = classify_assay_system(assay_text)
            target_is_human = bool(row.get("human_target_supported", False))
            if target_is_human and system_is_human:
                human_class = "HUMAN_TARGET_AND_SYSTEM"
            elif target_is_human:
                human_class = "HUMAN_TARGET_ONLY"
            elif system_is_human:
                human_class = "HUMAN_SYSTEM_ONLY"
            elif organism != "Unknown":
                human_class = "NONHUMAN"
            else:
                human_class = "UNKNOWN"
            tier, basis = pubchem_evidence_tier(row["aop442_event_id"], assay_text, target_is_human)
            row.update(
                {
                    "target_is_human": target_is_human,
                    "system_organism": organism,
                    "system_type": system_type,
                    "system_is_human": system_is_human,
                    "human_relevance_class": human_class,
                    "evidence_tier": tier,
                    "ke_match_basis": basis,
                    "assay_metadata_url": f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/assay/aid/{aid}/description/JSON",
                    "api_status": api_status,
                    "retrieved_at": pd.Timestamp.now(tz="UTC").isoformat(),
                }
            )
            enriched.append(row)
        frame = pd.DataFrame(enriched)
    write_csv(frame, "pubchem_aop442_neuro_assays.csv")
    return frame


def read_ctd_report(raw: bytes, fields: list[str]) -> pd.DataFrame:
    rows = []
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as handle:
        text = io.TextIOWrapper(handle, encoding="utf-8")
        for line in text:
            if line.startswith("#") or not line.strip():
                continue
            values = line.rstrip("\n").split("\t")
            if len(values) == len(fields):
                rows.append(values)
    return pd.DataFrame(rows, columns=fields)


def build_ctd() -> tuple[pd.DataFrame, pd.DataFrame]:
    interactions = pd.read_csv(CTD_CHEM_GENE, low_memory=False)
    human_interactions = interactions[interactions["organism"] == "Homo sapiens"].copy()
    human_interactions = human_interactions.rename(
        columns={
            "interaction": "organism_taxon_id",
            "action": "interaction_statement",
            "pmid": "interaction_action",
        }
    )
    human_interactions["pmid"] = ""
    statement = human_interactions["interaction_statement"].fillna("").str.lower()
    human_interactions["interaction_directness"] = np.select(
        [
            statement.str.contains("co-treated|cotreatment"),
            statement.str.contains(" analog"),
            statement.str.contains(r"inhibits the reaction \[|promotes the reaction \[|affects the reaction \[", regex=True),
        ],
        ["cotreatment", "analog", "nested_modifier"],
        default="standalone",
    )
    action = human_interactions["interaction_action"].fillna("").str.lower()
    human_interactions["interaction_mechanism_class"] = np.select(
        [
            action.str.contains("binding"),
            action.str.contains("activity"),
            action.str.contains("expression"),
            action.str.contains("metabolic processing"),
        ],
        ["binding", "activity", "expression", "metabolism"],
        default="other",
    )
    human_interactions["evidence_scope"] = "CTD curated human chemical–gene interaction"
    human_interactions["source_url"] = (
        "https://ctdbase.org/detail.go?type=chem&acc="
        + human_interactions["ctd_chemical_id"].astype(str)
    )
    write_csv(human_interactions, "ctd_human_chemical_gene_interactions.csv")

    disease_fields = [
        "disease_name", "disease_id", "alt_disease_ids", "definition", "parent_ids",
        "tree_numbers", "parent_tree_numbers", "synonyms", "slim_mappings",
    ]
    association_fields = [
        "gene_symbol", "gene_id", "disease_name", "disease_id", "direct_evidence",
        "omim_ids", "pubmed_ids",
    ]
    diseases = read_ctd_report(get_bytes(CTD_DISEASES), disease_fields)
    associations = read_ctd_report(get_bytes(CTD_GENE_DISEASES), association_fields)
    neuro = diseases[
        diseases["slim_mappings"].str.contains("Nervous system disease|Mental disorder", case=False, na=False)
        | (diseases["disease_id"] == "MESH:D020258")
    ][["disease_name", "disease_id", "slim_mappings"]]
    merged = associations.merge(neuro, on=["disease_name", "disease_id"], how="inner")
    merged["priority_category"] = np.select(
        [
            merged["disease_id"].eq("MESH:D020258"),
            merged["slim_mappings"].str.contains("Nervous system disease", case=False, na=False),
            merged["slim_mappings"].str.contains("Mental disorder", case=False, na=False),
        ],
        [
            "1_neurotoxicity",
            "2_neurological_disease",
            "4_mental_disorder",
        ],
        default="3_nervous_system_adverse_effect",
    )
    merged["source_url"] = "https://ctdbase.org/detail.go?type=disease&acc=" + merged["disease_id"].str.replace("MESH:", "", regex=False)
    write_csv(merged, "ctd_neuro_mental_gene_disease.csv")
    return human_interactions, merged


def build_expression_evidence() -> pd.DataFrame:
    contrast = pd.read_csv(ROOT / "atlas/contrasts_annotated.csv")
    de = pd.read_parquet(ROOT / "atlas/de_neural.parquet")
    human = contrast[
        (contrast["species"] == "Homo sapiens")
        & contrast["class"].isin(["exposure", "disease"])
        & contrast["neural"].eq(True)
    ][["accession", "contrast_id", "class", "agent", "agent_class", "system", "contrast_name", "description"]]
    gxa = de.merge(human, on=["accession", "contrast_id"], how="inner")
    gxa = gxa[(gxa["fdr"] < 0.05) & gxa["gene_name"].notna()].copy()
    description = gxa["description"].fillna("").str.lower()
    gxa_model = np.select(
        [
            description.str.contains("organoid"),
            description.str.contains(r"cell line|cells|culture|ipsc|in vitro", regex=True),
        ],
        ["brain_organoid", "neural_cell"],
        default="brain_tissue",
    )
    gxa_out = pd.DataFrame(
        {
            "database": "Expression Atlas",
            "study_id": gxa["accession"],
            "contrast_id": gxa["contrast_id"],
            "priority_category": np.where(gxa["class"] == "exposure", "1_neurotoxicity", "2_neurological_disease"),
            "condition": gxa["agent"],
            "tissue_system": gxa["system"],
            "human_model_class": gxa_model,
            "gene_symbol": gxa["gene_name"].str.upper(),
            "gene_id": gxa["gene_id"],
            "log2fc": gxa["log2fc"],
            "adjusted_p_value": gxa["fdr"],
            "source_url": "https://www.ebi.ac.uk/gxa/experiments/" + gxa["accession"],
        }
    )

    brain = pd.read_csv(ROOT / "geo/GSE53987_gene_level_differential_expression.csv.gz")
    brain = brain[(brain["padj"] < 0.05) & brain["gene_symbol"].notna()].copy()
    brain_out = pd.DataFrame(
        {
            "database": "GEO",
            "study_id": "GSE53987",
            "contrast_id": brain["tissue"] + ": " + brain["diagnosis"],
            "priority_category": "4_mental_disorder",
            "condition": brain["diagnosis"],
            "tissue_system": brain["tissue"],
            "human_model_class": "brain_tissue",
            "gene_symbol": brain["gene_symbol"].str.upper(),
            "gene_id": brain["probe_id"],
            "log2fc": brain["log2fc"],
            "adjusted_p_value": brain["padj"],
            "source_url": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE53987",
        }
    )
    blood = pd.read_csv(ROOT / "geo/GSE251778_deseq2_differential_expression.csv.gz")
    blood = blood[(blood["padj"] < 0.05) & blood["gene_symbol"].notna()].copy()
    blood_out = pd.DataFrame(
        {
            "database": "GEO",
            "study_id": "GSE251778",
            "contrast_id": "Peripheral whole blood: MDD",
            "priority_category": "4_mental_disorder",
            "condition": "MDD",
            "tissue_system": "Peripheral whole blood",
            "human_model_class": "peripheral",
            "gene_symbol": blood["gene_symbol"].str.upper(),
            "gene_id": blood["ensembl_gene_id"],
            "log2fc": blood["log2fc"],
            "adjusted_p_value": blood["padj"],
            "source_url": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE251778",
        }
    )
    result = pd.concat([gxa_out, brain_out, blood_out], ignore_index=True)
    result = result.drop_duplicates(["database", "study_id", "contrast_id", "gene_symbol"])
    write_csv(result, "human_neuro_expression_evidence.csv")
    return result


def split_genes(value: str) -> set[str]:
    return {x.strip().upper() for x in re.split(r"[|;,/]+", str(value)) if x.strip() and x.strip() != "NAN"}


def build_priority(
    aop_targets: pd.DataFrame,
    chembl_activities: pd.DataFrame,
    pubchem_assays: pd.DataFrame,
    ctd_interactions: pd.DataFrame,
    ctd_diseases: pd.DataFrame,
    expression: pd.DataFrame,
) -> pd.DataFrame:
    evidence: dict[str, dict[str, object]] = defaultdict(dict)

    def mark(gene: str, field: str, value: object = True) -> None:
        gene = str(gene).strip().upper()
        if gene and gene != "NAN":
            evidence[gene][field] = value

    for row in aop_targets.itertuples():
        mark(row.gene_symbol, "aop442_vgsc_family_mapping", True)
        if bool(row.neuronal_relevance):
            mark(row.gene_symbol, "aop442_neuronal_vgsc_mapping", True)

    if not chembl_activities.empty:
        for row in chembl_activities.itertuples():
            if row.identity_match_level not in EXACT_CHEMBL_IDENTITY:
                continue
            for gene in split_genes(row.gene_symbol):
                mark(gene, "chembl_human_target_measured", True)
                if row.activity_evidence_class in {"active", "active_by_pchembl>=5"}:
                    mark(gene, "chembl_human_target_active", True)
                    if bool(row.approved_human_drug_in_chembl):
                        mark(gene, "chembl_approved_drug_target", True)

    if not pubchem_assays.empty:
        active = pubchem_assays[
            pubchem_assays["activity_outcome"].astype(str).str.lower().eq("active")
            & pubchem_assays["human_target_supported"].eq(True)
        ]
        for row in active.itertuples():
            mark(row.human_gene_symbol, "pubchem_active_human_neuro_assay", True)

    for row in ctd_interactions[ctd_interactions["interaction_directness"] == "standalone"].itertuples():
        mark(row.gene_symbol, "ctd_human_chemical_interaction", True)

    direct_ctd = ctd_diseases[ctd_diseases["direct_evidence"].fillna("").ne("")]
    for row in direct_ctd.itertuples():
        field = {
            "1_neurotoxicity": "ctd_neurotoxicity_direct",
            "2_neurological_disease": "ctd_neurological_disease_direct",
            "4_mental_disorder": "ctd_mental_disorder_direct",
        }.get(row.priority_category)
        if field:
            mark(row.gene_symbol, field, True)

    for row in expression.itertuples():
        field = {
            "1_neurotoxicity": "human_neurotox_expression_deg",
            "2_neurological_disease": "human_neurological_disease_deg",
            "4_mental_disorder": "human_mental_disorder_deg",
        }[row.priority_category]
        mark(row.gene_symbol, field, True)

    score_weights = {
        "aop442_vgsc_family_mapping": 2,
        "aop442_neuronal_vgsc_mapping": 3,
        "human_aop442_chemical_target_bridge": 8,
        "chembl_human_target_measured": 1,
        "chembl_human_target_active": 4,
        "chembl_approved_drug_target": 2,
        "pubchem_active_human_neuro_assay": 4,
        "ctd_human_chemical_interaction": 3,
        "ctd_neurotoxicity_direct": 5,
        "ctd_neurological_disease_direct": 2,
        "human_neurotox_expression_deg": 4,
        "human_neurological_disease_deg": 2,
        "ctd_mental_disorder_direct": 1,
        "human_mental_disorder_deg": 1,
    }
    rows = []
    for gene, flags in evidence.items():
        row = {"gene_symbol": gene}
        row.update({field: bool(flags.get(field, False)) for field in score_weights})
        row["human_aop442_chemical_target_bridge"] = bool(
            row["aop442_neuronal_vgsc_mapping"] and row["ctd_human_chemical_interaction"]
        )
        row["evidence_score"] = sum(weight for field, weight in score_weights.items() if row[field])
        row["priority_tier"] = np.select(
            [
                row["ctd_neurotoxicity_direct"] or row["human_aop442_chemical_target_bridge"] or row["human_neurotox_expression_deg"],
                row["ctd_neurological_disease_direct"] or row["human_neurological_disease_deg"],
                row["pubchem_active_human_neuro_assay"],
                row["ctd_mental_disorder_direct"] or row["human_mental_disorder_deg"],
            ],
            [
                "1_neurotoxicity",
                "2_neurological_disease",
                "3_nervous_system_adverse_effect",
                "4_mental_disorder",
            ],
            default="supporting_only",
        ).item()
        rows.append(row)
    result = pd.DataFrame(rows)
    annotation = mygene_query(result["gene_symbol"].tolist(), "symbol")
    result = result.merge(
        annotation[["query", "gene_name", "entrez_gene_id", "uniprot_accession"]].rename(columns={"query": "gene_symbol"}),
        on="gene_symbol", how="left",
    )
    result = result.sort_values(
        ["priority_tier", "human_aop442_chemical_target_bridge", "evidence_score", "gene_symbol"],
        ascending=[True, False, False, True],
    )
    columns = [
        "gene_symbol", "gene_name", "entrez_gene_id", "uniprot_accession", "priority_tier", "evidence_score",
        *score_weights.keys(),
    ]
    result = result[columns]
    write_csv(result, "human_neurotox_gene_priority.csv")
    return result


def enrich_pathways(priority: pd.DataFrame) -> pd.DataFrame:
    genes = priority[priority["evidence_score"] >= 5].head(200)["gene_symbol"].tolist()
    response = SESSION.post(
        "https://biit.cs.ut.ee/gprofiler/api/gost/profile/",
        json={
            "organism": "hsapiens",
            "query": genes,
            "sources": ["GO:BP", "REAC", "KEGG", "WP"],
            "user_threshold": 0.05,
            "significance_threshold_method": "fdr",
        },
        timeout=180,
    )
    response.raise_for_status()
    rows = response.json().get("result", [])
    for row in rows:
        memberships = row.get("intersections", [])
        row["intersection_genes"] = "|".join(
            gene for gene, membership in zip(genes, memberships) if membership
        )
    fields = [
        "source", "native", "name", "p_value", "term_size", "query_size",
        "intersection_size", "effective_domain_size", "intersection_genes",
    ]
    frame = pd.DataFrame(rows).reindex(columns=fields)
    frame["input_gene_rule"] = "Top 200 human candidates with evidence_score >= 5"
    frame["source_url"] = "https://biit.cs.ut.ee/gprofiler/gost"
    write_csv(frame, "human_neurotox_pathway_enrichment.csv")
    neuro_pattern = re.compile(
        r"neuro|nervous|synap|sodium|calcium|action potential|mitochond|oxidative|"
        r"apopto|inflamm|glutamat|gaba|cognit|learning|memory|hippocamp|axon|dendrit",
        re.I,
    )
    focused = frame[frame["name"].fillna("").str.contains(neuro_pattern)].copy()
    focused = focused.sort_values(["p_value", "source", "name"])
    write_csv(focused, "human_neurotox_pathway_priority.csv")
    axis_terms = [
        ("1_VGSC_action_potential", "GO:0001508", "AOP442 KE1983"),
        ("1_sodium_transport", "GO:0006814", "AOP442 MIE1353/KE1977 support"),
        ("2_synaptic_signaling", "GO:0099536", "AOP442 KE2005"),
        ("3_mitochondrial_organization", "GO:0007005", "Broader neurotoxicity mechanism"),
        ("4_oxidative_stress", "GO:0006979", "Broader neurotoxicity mechanism"),
        ("5_apoptosis", "GO:0006915", "Broader neurotoxicity mechanism"),
        ("6_inflammation", "GO:0006954", "Neuroinflammatory/supporting mechanism"),
        ("7_learning_memory", "GO:0007611", "AOP442 AO402"),
        ("8_cognition", "GO:0050890", "AOP442 AO402"),
    ]
    axis_rows = []
    for axis, native, relation in axis_terms:
        match = frame[frame["native"] == native]
        if len(match):
            row = match.iloc[0].to_dict()
            row.update({"pathway_axis": axis, "aop442_relation": relation})
            axis_rows.append(row)
    axis_frame = pd.DataFrame(axis_rows)
    if not axis_frame.empty:
        axis_frame = axis_frame[
            ["pathway_axis", "aop442_relation", "source", "native", "name", "p_value",
             "intersection_size", "intersection_genes", "input_gene_rule", "source_url"]
        ]
    write_csv(axis_frame, "human_neurotox_pathway_axis_summary.csv")
    return frame


def write_manifest() -> None:
    rows = []
    for path in sorted(OUT.glob("*")):
        if not path.is_file() or path.name == "evidence_manifest.csv":
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        rows.append({"file": path.name, "bytes": path.stat().st_size, "sha256": digest})
    script = Path(__file__).resolve()
    rows.append(
        {
            "file": f"../{script.name}",
            "bytes": script.stat().st_size,
            "sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
        }
    )
    write_csv(pd.DataFrame(rows), "evidence_manifest.csv")


def write_database_summary(
    events: pd.DataFrame,
    inventory: pd.DataFrame,
    chembl: pd.DataFrame,
    pubchem: pd.DataFrame,
    ctd_interactions: pd.DataFrame,
    ctd_diseases: pd.DataFrame,
    expression: pd.DataFrame,
    priority: pd.DataFrame,
    pathways: pd.DataFrame,
) -> None:
    rows = [
        ("AOP-Wiki", "aop442_key_event_chain.csv", len(events), "Official AOP442 MIE→KE→AO chain", "Specific SCN symbols are family mappings, not formal AOP gene links"),
        ("ChEMBL", "chemical_inventory.csv", len(inventory), "Validated/candidate molecule identity and drug-development status", "ChEMBL approval fields do not represent pesticide registration"),
        ("ChEMBL", "chembl_human_target_activities.csv", len(chembl), "Human-organism assay targets and activities", "Only exact-identity active records contribute target score"),
        ("PubChem", "pubchem_aop442_neuro_assays.csv", len(pubchem), "AID×SID neuro/AOP keyword candidates with human target/system split", "DIRECT_KE and keyword/related evidence are kept separate"),
        ("CTD", "ctd_human_chemical_gene_interactions.csv", len(ctd_interactions), "Curated Homo sapiens chemical–gene interactions", "PMIDs are absent from the saved source export; nested/cotreatment are flagged"),
        ("CTD", "ctd_neuro_mental_gene_disease.csv", len(ctd_diseases), "Curated neurotoxicity, nervous-system and mental-disorder gene associations", "Association is not proof of chemical causality"),
        ("GEO + Expression Atlas", "human_neuro_expression_evidence.csv", len(expression), "Significant human expression evidence with model class", "Brain tissue, organoid, neural cell and peripheral samples are separated"),
        ("Integrated", "human_neurotox_gene_priority.csv", len(priority), "Human gene evidence bands and score", "Priority score supports triage, not causal probability"),
        ("g:Profiler", "human_neurotox_pathway_enrichment.csv", len(pathways), "GO/Reactome/KEGG/WikiPathways enrichment", "Input is top 200 candidates with score≥5; background is g:Profiler annotated domain"),
    ]
    write_csv(
        pd.DataFrame(rows, columns=["database", "file", "rows", "scope", "critical_caveat"]),
        "database_collection_summary.csv",
    )


def main() -> None:
    aop_events, aop_targets = build_aop442()
    chemicals = load_chemicals()
    inventory, chembl_activities = build_chembl(chemicals)
    pubchem_assays = build_pubchem(inventory)
    ctd_interactions, ctd_diseases = build_ctd()
    expression = build_expression_evidence()
    priority = build_priority(
        aop_targets, chembl_activities, pubchem_assays,
        ctd_interactions, ctd_diseases, expression,
    )
    pathways = enrich_pathways(priority)
    write_database_summary(
        aop_events, inventory, chembl_activities, pubchem_assays,
        ctd_interactions, ctd_diseases, expression, priority, pathways,
    )
    write_manifest()
    print(
        f"AOP events={len(aop_events)}; chemicals={len(inventory)}; "
        f"ChEMBL human activities={len(chembl_activities)}; PubChem AOP assays={len(pubchem_assays)}; "
        f"CTD human interactions={len(ctd_interactions)}; CTD neuro/mental associations={len(ctd_diseases)}; "
        f"expression rows={len(expression)}; priority genes={len(priority)}; pathways={len(pathways)}"
    )


if __name__ == "__main__":
    print("Collection output:", OUT)
    main()
