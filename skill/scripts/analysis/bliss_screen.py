"""Offline eligibility audit for independent action. No simulation of biological responses."""
import csv
import hashlib
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
SNAP = DATA / "interaction"
TABLES = ROOT / "experiment/tables"
PAIRS = {("Piperonyl butoxide", "Prallethrin"): "lead",
         ("Permethrin", "Prallethrin"): "alternative",
         ("Piperonyl butoxide", "Pyrethrins"): "surveillance"}


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def save(name, records):
    with (TABLES / ("priority_bliss_" + name + ".csv")).open("w", encoding="utf8", newline="") as stream:
        out = csv.DictWriter(stream, fieldnames=records[0].keys(), lineterminator="\n")
        out.writeheader()
        out.writerows(records)


def snapshot(name):
    return json.loads((SNAP / (name + ".json")).read_bytes())


def verify_records():
    log = snapshot("requests")
    for request in log:
        if request["name"] == "abstract review, not redistributed":
            continue
        file = SNAP / (request["name"] + ".json")
        if hashlib.sha256(file.read_bytes()).hexdigest() != request["sha256"]:
            raise ValueError("Public record changed: " + file.name)
    protein = snapshot("P08684")
    if (protein["primaryAccession"], protein["organism"]["taxonId"],
        protein["genes"][0]["geneName"]["value"]) != ("P08684", 9606, "CYP3A4"):
        raise ValueError("Unexpected UniProt identity")
    for key, endpoint, assay, value in [(17706609, "IC50", "CHEMBL3887280", 3000),
                                        (5066653, "Potency", "CHEMBL1613886", 501.2)]:
        rec = snapshot("activity_" + str(key))
        if (rec["activity_id"], rec["target_chembl_id"], rec["molecule_chembl_id"], rec["assay_chembl_id"],
            rec["standard_type"], rec["standard_units"], float(rec["standard_value"]), rec["target_organism"]) != (
                key, "CHEMBL340", "CHEMBL1201131", assay, endpoint, "nM", value, "Homo sapiens"):
            raise ValueError("Unexpected activity identity or endpoint")
    hits = {}
    for key in (*PAIRS.values(), "clearance", "methods"):
        rec = snapshot(key)["esearchresult"]
        hits[key] = set(rec["idlist"])
        if len(hits[key]) != int(rec["count"]):
            raise ValueError("Truncated PubMed result")
    unique = set.union(*hits.values())
    reviews = rows(TABLES / "interaction_literature_review.csv")
    if (len(unique) != len(reviews) or unique != {r["pmid"] for r in reviews}
            or unique != set(snapshot("bibliography")["result"]["uids"])):
        raise ValueError("Literature decisions do not cover the retrieved set")
    for row in reviews:
        pmid = row["pmid"]
        if (set(row["queries"].split("|")) != {g for g in hits if pmid in hits[g]}
                or not row["reason"].strip()
                or row["decision"] != ("methods only" if pmid in hits["methods"] else "ineligible")):
            raise ValueError("Review new evidence before placing it in the comparison")
    return hits


def contrast(a=None, b=None, joint=None):
    """Only comparable, normalized fractions with an increasing effect axis belong here.

    Equality is a point comparison, never a statistical test of equivalence.
    """
    values = []
    for raw in (a, b, joint):
        if raw in ("", None):
            values.append(None)
            continue
        if isinstance(raw, bool):
            raise ValueError("Activity calls are not effect fractions")
        value = Decimal(str(raw))
        if not value.is_finite() or not 0 <= value <= 1:
            raise ValueError("Expected a normalized effect in [0,1]")
        values.append(value)
    a, b, joint = values
    expected = None if a is None or b is None else a + b - a*b
    delta = None if expected is None or joint is None else joint - expected
    direction = ("not estimable" if delta is None else "above expectation" if delta > 0
                 else "below expectation" if delta < 0 else "at expectation")
    return dict(effect_a=a, effect_b=b, joint_effect=joint, expected=expected, delta=delta, direction=direction)


def comparable_response(records):
    """Only increasing fractional effects measured in a matching context can be compared."""
    groups = defaultdict(dict)
    fields = ("study", "species", "system", "endpoint", "time", "baseline", "exposure_match")
    for record in records:
        if record.get("scale") != "increasing_fraction" or record.get("arm") not in {"A","B","AB"}:
            continue
        scope = tuple(record.get(k) for k in fields)
        if not all(scope) or record.get("fraction") in (None, ""):
            continue
        if record["arm"] in groups[scope]:
            raise ValueError("Duplicate arm. Review replicates before comparison.")
        groups[scope][record["arm"]] = record["fraction"]
    return [contrast(v["A"],v["B"],v["AB"]) for v in groups.values() if set(v)=={"A","B","AB"}]


def screen():
    hits = verify_records()
    studies = rows(DATA / "papers48_review.csv")
    trials = rows(DATA / "trials48_pair_screen.csv")
    # The historical top-100 export was subsequently paginated in a separate audit.
    expanded = defaultdict(set)
    for hit in rows(TABLES / "audit5_literature.csv"):
        expanded[hit["pair"]].add(hit["source_id"])
    assessed = defaultdict(list)
    for hit in rows(TABLES / "audit5_screen.csv"):
        if hit["source_id"] not in expanded[hit["pair"]] or not hit["scope"]:
            raise ValueError("Missing supplemental literature assessment")
        assessed[hit["pair"]].append(hit)
    def key(r):
        return r["chemical_a"], r["chemical_b"]
    registry = {key(t): t for t in trials}
    if (len(studies) != 48 or len(trials) != 48 or len(registry) != 48
            or set(registry) != set(map(key, studies)) or not PAIRS.keys() <= registry.keys()):
        raise ValueError("The two independent screens must cover the same 48 named pairs")
    # Link like-for-like single-substance rat-cell assays. An AID labels an assay,
    # not a joint exposure, and a concentration is not a fractional response.
    by_substance = defaultdict(set)
    assays = defaultdict(list)
    for r in rows(DATA / "pubchem_aop442_neuro_assays.csv"):
        if (r["system_organism"] == "Rattus norvegicus" and r["aop442_event_id"] == "1983"
                and "cytotoxicity" not in r["assay_name"].casefold()):
            by_substance[r["chemical_name"]].add((r["aid"],r["system_type"],r["assay_name"]))
            assays[r["chemical_name"]].append(r)
    events = rows(TABLES / "priority_event_audit.csv")
    lead_ids = {r["aid"] for r in events if not r["excluded"]}
    if any(r["mixture"] != "unavailable" for r in events):
        raise ValueError("New mixture records require a matched endpoint review")
    surveillance = rows(DATA / "pair_human_review.csv")
    study_records = {r["nct_id"]:r for r in rows(DATA / "trials48_shared_studies.csv")}
    literature = rows(TABLES / "interaction_literature_review.csv")
    results = []
    for paper in studies:
        pair = key(paper)
        trial = registry[pair]
        if (paper["query_status"] != "success" or paper["direct_human_neuro_or_mental_outcome"] != "False"
                or trial["direct_pair_neuro_or_psychiatric_trial"] != "False"):
            raise ValueError("Reassess the underlying clinical record before using it")
        idx = paper["pair_index"]
        retrieved = len(expanded[idx]) if expanded[idx] else int(paper["returned_records"])
        if retrieved != int(paper["total_hits"]):
            raise ValueError("Review incomplete retrieval before updating eligibility")
        group = PAIRS.get(pair, "")
        a, b = pair
        shared = sorted({r[0] for r in by_substance[a] & by_substance[b]}, key=int)
        if group == "lead" and set(shared) != lead_ids:
            raise ValueError("Lead neural readouts disagree with Figure 6B")
        study_ids = [n for k in ("registry_common_nct_ids","product_follow_up_nct_ids")
                     for n in trial[k].split("|") if n]
        clinical = [study_records[n] for n in study_ids]
        if any(r["central_neuropsychiatric_endpoint"] != "False" for r in clinical):
            raise ValueError("Review a new trial endpoint")
        cases = [r for r in surveillance if key(r) == pair]
        case_limits = [r["limit"] for r in cases]
        if group == "surveillance" and not any("single-agent comparator" in v for v in case_limits):
            raise ValueError("Recheck the surveillance denominator")
        reason = " ".join(case_limits) if cases else (
            "Only separate activity calls at shared neural AIDs." if shared
            else "No shared neural AID in this single-substance extract.")
        # Keep activity calls categorical. Concentrations, case counts and screening
        # flags are not standardized response fractions.
        evidence = [dict(study=r["aid"], species=r["system_organism"], system=r["system_type"],
                         endpoint=r["assay_name"], arm=arm, scale="activity_call", value=r["activity_outcome"])
                    for arm,chem in (("A",a),("B",b)) for r in assays[chem] if r["aid"] in shared]
        evidence.extend(cases + clinical + assessed[idx] + [paper, trial])
        evidence.extend(r for r in literature if r["pmid"] in hits.get(group, ()))
        matches = comparable_response(evidence)
        if len(matches)>1:
            raise ValueError("Keep distinct endpoint triplets separate")
        effects = matches[0] if matches else contrast()
        results.append(dict(pair_index=paper["pair_index"], a=a, b=b, targeted_query=group,
                            pubmed_ids="|".join(sorted(hits.get(group, ()))),
                            archive_screened=paper["returned_records"], archive_hits=paper["total_hits"],
                            archive_retrieved_after_pagination=retrieved, extra_records_assessed=len(assessed[idx]),
                            registry_common_trials=trial["registry_common_trials"],
                            matched_neural_aids=len(shared), aid_ids="|".join(shared),
                            registry_ids="|".join(study_ids), context_records="|".join(r["record"] for r in cases),
                            eligible_triplets=len(matches), **effects, reason=reason))
    return results


def main():
    results = screen()
    save("screen", results)
    # Generic Week 14 p. 11 teaching inputs. None of these numbers represents a candidate.
    labels = {"below expectation":"antagonism", "at expectation":"additivity", "above expectation":"synergy"}
    example = []
    for hypothetical in ("0.40", "0.58", "0.75"):
        point = contrast("0.30", "0.40", hypothetical)
        example.append(dict(scope="teaching example only", **point, illustrative_type=labels[point["direction"]]))
    save("example",example)
    print("Bliss screening:", len(results), "pairs,", sum(r["eligible_triplets"] for r in results),
          "eligible single/single/joint response sets")


if __name__ == "__main__":
    main()
