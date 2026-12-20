"""Compare external human evidence to product pairs without transferring effects."""
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import parse_qs, urlsplit

if __package__:
    from .bliss_screen import DATA, TABLES, rows
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from analysis.bliss_screen import DATA, TABLES, rows
from collection import collect_neuro_comparison as source

SNAP = DATA / "neuro_comparison"


def save(key, records):
    with (TABLES / f"priority_{key}.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def joined(values):
    return "|".join(sorted(set(values), key=int))


def verify_review():
    archive = source.archive()
    pair_ids = defaultdict(set)
    for idx, pmid in archive:
        if pmid:
            pair_ids[pmid].add(idx)
    searched, hits = set(), set()
    for entry in json.loads((SNAP / "requests.json").read_bytes()):
        if entry["file"] == "review.xml":
            continue  # Copyrighted abstracts stay outside the reproducible extracts.
        raw = (SNAP / entry["file"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError("PubMed response changed")
        if entry["file"].startswith("screen_"):
            term = parse_qs(urlsplit(entry["url"]).query)["term"][0]
            group = set(re.findall(r"(\d+)\[uid\]", term))
            result = json.loads(raw)["esearchresult"]
            found = set(result["idlist"])
            if (searched & group or not found <= group or len(found) != int(result["count"])
                    or not term.endswith(" AND " + source.HUMAN + " AND " + source.NEURAL)):
                raise ValueError("Review query coverage and pagination")
            searched.update(group)
            hits.update(found)
    if searched != set(pair_ids):
        raise ValueError("Missing or extra archived PubMed IDs")
    extra = rows(SNAP / "archive_review.csv")
    decisions = {r["pmid"]: r for r in extra}
    if len(extra) != len(decisions) or set(decisions) != hits | set(source.AUDIT):
        raise ValueError("Every screen hit and targeted audit needs one review")
    for pmid, item in decisions.items():
        if item["source_pair_indices"] != joined(pair_ids[pmid]) or not item["decision"]:
            raise ValueError("Check article-to-pair trace: " + pmid)
    studies = rows(SNAP / "study_extract.csv")
    records = json.loads((SNAP / "bibliography.json").read_bytes())["result"]
    if ({r["pmid"] for r in studies} != set(source.EXTERNAL) or
            set(records["uids"]) != set(source.EXTERNAL) | set(decisions)):
        raise ValueError("External comparator and archived record counts do not reconcile")
    for p in records["uids"]:
        if records[p]["uid"] != p or not records[p]["title"]:
            raise ValueError("Broken primary identifier")
    contrasts = {r['contrast']:r for r in studies}
    if len(contrasts) != len(studies):
        raise ValueError("Duplicate literature contrast")
    table = json.loads((SNAP / "bayley_table2.json").read_bytes())
    for key, entry in zip(("H5","H7","H6","H8"), table["adjusted_high_Mn_by_lead"], strict=True):
        r = contrasts[key]
        if (r["pmid"] != table["pmid"] or not r["condition"].startswith(str(entry["month"])+"-month")
                or any(float(r[col]) != entry[col] for col in ("beta","ci_low","ci_high"))
                or not entry["ci_low"] < entry["beta"] < entry["ci_high"]):
            raise ValueError("Table 2 effect or interval disagrees with " + key)
    return studies, archive, hits, decisions


def match(pair, studies):
    """Compare names within a single contrast. Pooled overlap is only a negative control."""
    both = set(pair)
    mapped = [(r, set(filter(None, r["inventory_names"].split("|")))) for r in studies]
    pooled = both & set().union(*(names for _, names in mapped))
    partial = {r["pmid"] for r, names in mapped if len(names & both) == 1}
    together = {r["pmid"] for r, names in mapped if both <= names}
    direct = {r["pmid"] for r, names in mapped if names == both and
              len(r["substances"].split("|")) == 2 and r["design"] == "binary mixture"}
    overlap = ("same contrast" if together else "split across studies" if len(pooled) == 2
               else "one ingredient" if pooled else "neither ingredient")
    return dict(overlap=overlap, shared_names="|".join(sorted(pooled)), single_name_pmids=joined(partial),
                same_contrast_pmids=joined(together), binary_experiment_pmids=joined(direct))


def compare(studies, archive, hits, decisions):
    inventory = {r["chemical_name"]: r["cas"] for r in rows(DATA / "chemical_inventory.csv")}
    for study in studies:
        names = set(filter(None, study["inventory_names"].split("|")))
        observed = set(study["substances"].casefold().split("|"))
        if not names <= inventory.keys() or not {n.casefold() for n in names} <= observed:
            raise ValueError("Check chemical identity, including stereoisomers")
    nodes = {(r["a"], r["b"]): r for r in rows(TABLES / "recheck_node_sensitivity.csv") if r["scenario"] == "all"}
    screen = rows(TABLES / "priority_bliss_screen.csv")
    cases = rows(DATA / "pair_human_review.csv")
    output = []
    for row in sorted(screen, key=lambda r: int(r["pair_index"])):
        key = row["a"], row["b"]
        idx = row["pair_index"]
        pmids = [p for i, p in archive if i == idx]
        contexts = [r["record"] for r in cases if (r["chemical_a"], r["chemical_b"]) == key]
        if len(pmids) != int(row["archive_retrieved_after_pagination"]):
            raise ValueError("Review archive coverage of pair " + idx)
        node = nodes[key]
        output.append(dict(pair_index=idx, a=key[0], b=key[1], cas_a=inventory[key[0]], cas_b=inventory[key[1]],
                           nodes=node["combined_nodes"], rank=node["combined_rank_available"],
                           **match(key, studies), archive_rows=len(pmids), no_pmid=pmids.count(""),
                           unique_pmids=joined(filter(None, pmids)), screen_hits=joined(set(pmids) & hits),
                           manual_audit_pmids=joined(set(pmids) & decisions.keys()), product_context="|".join(contexts),
                           eligible_triplets=row["eligible_triplets"], bliss_status=row["direction"]))
    if len(output) != 48 or len(nodes) != 48 or len({x["pair_index"] for x in output}) != 48:
        raise ValueError("Check pair coverage before comparing the literature")
    return output


def main():
    review = verify_review()
    pairs = compare(*review)
    save("interactions", pairs)
    print("External study overlap", Counter(x["overlap"] for x in pairs))
    print("Archived records, PMID screen hits and unique decisions", *(len(x) for x in review[1:]))


if __name__ == "__main__":
    main()
