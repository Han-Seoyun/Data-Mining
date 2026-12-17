"""Screen all 48 co-occurring pairs against ClinicalTrials.gov API v2.

Registry-text intersections are mechanical. Product-label follow-up is kept as a
separate evidence class and never upgrades a trial to a neurotoxicity study.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

API = "https://clinicaltrials.gov/api/v2/studies"
ALIASES = {
    "페퍼민트오일": ["peppermint oil"],
    "Piperonyl butoxide": ["piperonyl butoxide"],
    "Pyrethrins": ["pyrethrins", "pyrethrin", "pyrethrum"],
    "d-Phenothrin": ["d-phenothrin", "phenothrin"],
    "Zeta-Cypermethrin": ["zeta-cypermethrin"],
    "α-Cypermethrin": ["alpha-cypermethrin"],
    "(Z)-9-octadecenoic acid": ["oleic acid"],
    "Sorbitan monooleate": ["sorbitan monooleate", "span 80"],
    "Polyoxyethylene sorbitan monooleate": ["polyoxyethylene sorbitan monooleate", "polysorbate 80"],
    "Polyoxyethylene octylphenylether": ["polyoxyethylene octylphenyl ether", "octoxynol"],
    "Polyoxyethylene(1,1,3,3-tetramethylbutyl) phenyl ether": ["nonidet p-40", "igepal ca-630"],
    "Sodium dodecyl sulfate": ["sodium dodecyl sulfate", "sodium lauryl sulfate"],
}
NEURO = re.compile(r"neuro|neurolog|cognit|memory|attention|seiz|convuls|tremor|paresthe|paraesthe|headache|dizzi|motor|sensory", re.I)
PSYCH = re.compile(r"psychi|depress|anxiety|mood|schizoph|psychos|suicid|mental health|behavior|behaviour|autis", re.I)


def aliases(name: str) -> list[str]:
    return list(dict.fromkeys(ALIASES.get(name, [name])))


def page_query(session: requests.Session, alias: str) -> list[dict]:
    token, studies = None, []
    while True:
        params = {"query.term": f'"{alias}"', "pageSize": 100, "format": "json"}
        if token:
            params["pageToken"] = token
        response = session.get(API, params=params, timeout=45)
        response.raise_for_status()
        payload = response.json()
        # API search applies stemming. Retain literal phrase matches so
        # pyrethrin is not silently expanded to pyrethroid.
        needle = alias.casefold()
        studies.extend(s for s in payload.get("studies", []) if needle in plain(s).casefold())
        token = payload.get("nextPageToken")
        if not token:
            return studies


def plain(study: dict) -> str:
    # Derived MeSH browse terms can introduce a chemical absent from the
    # submitted record. Search only sponsor-submitted protocol/results text.
    return json.dumps({k: study.get(k, {}) for k in ("protocolSection", "resultsSection")}, ensure_ascii=False)


def in_same_intervention(study: dict, chemical_a: str, chemical_b: str) -> bool:
    interventions = study.get("protocolSection", {}).get("armsInterventionsModule", {}).get("interventions", [])
    aliases_a = [x.casefold() for x in aliases(chemical_a)]
    aliases_b = [x.casefold() for x in aliases(chemical_b)]
    for intervention in interventions:
        text = json.dumps(intervention, ensure_ascii=False).casefold()
        if any(x in text for x in aliases_a) and any(x in text for x in aliases_b):
            return True
    return False


def protocol_fields(study: dict) -> dict:
    protocol = study.get("protocolSection", {})
    ident = protocol.get("identificationModule", {})
    status = protocol.get("statusModule", {})
    design = protocol.get("designModule", {})
    conditions = protocol.get("conditionsModule", {})
    outcomes = protocol.get("outcomesModule", {})
    interventions = protocol.get("armsInterventionsModule", {})
    text_outcome = json.dumps(outcomes, ensure_ascii=False)
    return {
        "nct_id": ident.get("nctId", ""),
        "title": ident.get("briefTitle", ""),
        "status": status.get("overallStatus", ""),
        "enrollment": design.get("enrollmentInfo", {}).get("count", ""),
        "conditions": "|".join(conditions.get("conditions", [])),
        "interventions": "|".join(x.get("name", "") for x in interventions.get("interventions", [])),
        "arms": "|".join(x.get("label", "") for x in interventions.get("armGroups", [])),
        "neuro_outcome_text": bool(NEURO.search(text_outcome)),
        "psychiatric_outcome_text": bool(PSYCH.search(text_outcome)),
        "has_posted_results": bool(study.get("resultsSection")),
        "study_url": "https://clinicaltrials.gov/study/" + ident.get("nctId", ""),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pairs", type=Path, required=True)
    parser.add_argument("--curated", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    pairs = pd.read_csv(args.pairs, dtype=str).fillna("")
    names = sorted(set(pairs.chemical_a) | set(pairs.chemical_b))
    session = requests.Session()
    session.headers["User-Agent"] = "data-mining-course-project/1.0"
    indexes, studies, audit = {}, {}, []
    for name in names:
        ids = set()
        for alias in aliases(name):
            found = page_query(session, alias)
            found_ids = set()
            for study in found:
                fields = protocol_fields(study)
                found_ids.add(fields["nct_id"])
                studies[fields["nct_id"]] = study
            ids |= found_ids
            audit.append([date.today(), name, alias, len(found_ids), API, "exact quoted phrase across full registry record"])
            time.sleep(0.05)
        indexes[name] = ids

    curated = pd.read_csv(args.curated, dtype=str).fillna("")
    curated_ids = set(curated.nct_id)
    selected = frozenset(["Piperonyl butoxide", "Pyrethrins"])
    pair_rows, common_ids, product_follow_ids = [], set(), set()
    for row in pairs.itertuples(index=False):
        common = indexes[row.chemical_a] & indexes[row.chemical_b]
        same_intervention = {nct for nct in common if in_same_intervention(studies[nct], row.chemical_a, row.chemical_b)}
        evidence_class = "registry_text_intersection" if common else "none"
        supplemental = set()
        if frozenset([row.chemical_a, row.chemical_b]) == selected:
            supplemental = curated_ids - common
            if supplemental and not common:
                evidence_class = "product_label_follow_up_only"
            elif supplemental:
                evidence_class += "+product_label_follow_up"
        all_ids = common | supplemental
        pair_rows.append({
            "retrieved_at": date.today(), "chemical_a": row.chemical_a, "chemical_b": row.chemical_b,
            "query_trials_a": len(indexes[row.chemical_a]), "query_trials_b": len(indexes[row.chemical_b]),
            "registry_common_trials": len(common), "registry_common_nct_ids": "|".join(sorted(common)),
            "same_intervention_trials": len(same_intervention), "same_intervention_nct_ids": "|".join(sorted(same_intervention)),
            "product_follow_up_trials": len(supplemental), "product_follow_up_nct_ids": "|".join(sorted(supplemental)),
            "evidence_class": evidence_class,
            "direct_pair_neuro_or_psychiatric_trial": False,
            "interpretation": "No trial jointly measures both named ingredients and a central neurologic or psychiatric endpoint" if not common else "Manual outcome review required; registry co-mention alone is not joint exposure",
        })
        common_ids |= all_ids
        product_follow_ids |= supplemental
    pair_frame = pd.DataFrame(pair_rows)

    study_rows = []
    curated_by_id = curated.set_index("nct_id")
    for nct in sorted(common_ids):
        if nct in studies:
            fields = protocol_fields(studies[nct])
        else:
            row = curated_by_id.loc[nct]
            fields = {"nct_id": nct, "title": row.title, "status": row.status, "enrollment": row.enrollment,
                      "conditions": row.condition, "interventions": row.selected_pair_arm, "arms": row.selected_pair_arm,
                      "neuro_outcome_text": row.neuro_outcome != "None specified",
                      "psychiatric_outcome_text": row.psychiatric_outcome != "None specified",
                      "has_posted_results": row.posted_result.startswith("Results posted"), "study_url": row.study_url}
        fields["ingredient_relation"] = "curated product-label follow-up" if nct in product_follow_ids else "registry text"
        fields["central_neuropsychiatric_endpoint"] = False
        fields["review_note"] = "Outcome keyword is a screening flag; no retained study tests central neurotoxicity or psychiatric disease for both ingredients"
        study_rows.append(fields)

    pd.DataFrame(audit, columns=["retrieved_at", "chemical", "query_alias", "nct_count", "api", "query_rule"]).to_csv(args.out/"trials48_query_audit.csv", index=False)
    pair_frame.to_csv(args.out/"trials48_pair_screen.csv", index=False)
    pd.DataFrame(study_rows).to_csv(args.out/"trials48_shared_studies.csv", index=False)
    print(f"chemicals={len(names)} pairs={len(pair_frame)} registry_common_pairs={(pair_frame.registry_common_trials>0).sum()} product_follow_up_pairs={(pair_frame.product_follow_up_trials>0).sum()} retained_studies={len(study_rows)}")


if __name__ == "__main__":
    main()
