"""Bind event 1983 to a pair and a display, never to a page or figure number."""
from collections import Counter
import json
import re

import science08


def event_evidence():
    from compose import records
    watch = [r for r in records("experiment/tables/audit5_events.csv") if r["event"] == "1983"]
    lead = [r for r in records("experiment/tables/priority_event_audit.csv")
            if r["event_id"] == "1983" and (r["cid_a"], r["cid_b"]) == ("5794", "9839306")]
    neural = [r for r in lead if not r["excluded"]]
    return {
        "audit5_bridge | PBO + pyrethrins | audit5_events.csv [29]": {
            r["chemical"]: {"records": int(r["records"]),
                            "active": int(r["active"]) if r["active"] else None,
                            "species": r["species"] or None} for r in watch},
        "priority_network / priority_assays | PBO + prallethrin | priority_event_audit.csv [29]": {
            "rat AIDs shared across separate tests": len({r["aid"] for r in lead}),
            "cytotoxicity controls excluded": sum(r["excluded"] == "cytotoxicity control" for r in lead),
            "neural readouts": len(neural), "calls": dict(Counter(r["status"] for r in neural))}
    }


def prompt():
    return (
        "Event 1983 [29]. Bind each caption and its following interpretation to the display key. "
        "In audit5_bridge count PBO records alone. Zero pyrethrins records means missing coverage. "
        "The 4 active PBO records include the LDH cytotoxicity control AID 2284068. Never describe rat results for both ingredients in this caption. No shared rat denominator or prallethrin mechanism belongs to this panel. "
        "In priority_assays distinguish matched AIDs from neural readouts after removing controls. "
        "These are separate exposures, with no signed mixture response. "
        "During correction remove the misplaced comparison only at its flagged address. "
        "Keep other findings, sources and display order intact.\n" +
        json.dumps(event_evidence(), ensure_ascii=False))


_WATCH = re.compile(r"\bpyrethrins?\b", re.I)
_LEAD = re.compile(r"\bprallethrin\b", re.I)
_SHARED = re.compile(
    r"\b19\s+(?:(?:common|shared|matched|paired|overlapping)\s+(?:rat[- ](?:cell\s+)?|rat\s+)?"
    r"(?:AIDs?|assay(?:s| IDs?)?|readouts?)|rat[- ](?:cell\s+)?(?:AIDs?|assay(?:s| IDs?)?)\s+(?:in common|shared|matched))\b"
    r"|\b(?:shared|matched|common)\s+(?:rat[- ](?:cell\s+)?)?(?:AIDs?|assay(?:s| IDs?)?)\D{0,12}19\b"
    r"|\b19\s+(?:rat[- ](?:cell\s+)?)?(?:AIDs?|assay(?:s| IDs?)?)\s+(?:(?:were|are)\s+)?(?:shared|matched|in common)\b"
    r"|\b17\s+(?:rat[- ](?:cell\s+)?)?(?:neural|neuronal)\s+(?:readouts|assays|AIDs|endpoints)\b"
    r"|\b(?:2|two)\b.{0,25}active.{0,35}\b(?:10|ten)\b.{0,22}inactive.{0,35}\b(?:5|five)\b.{0,14}discordant", re.I)
_NEGATED = re.compile(r"\b(?:not|never|no|neither|unlike|without|cannot|lack(?:s|ed)?)\b", re.I)
_MESSAGE = ("Correct the event 1983 attribution [29]. PBO + pyrethrins has 19 rat records for "
            "PBO alone (4 active) and no pyrethrins records in this extract. Missing coverage is "
            "not inactivity. Remove shared-AID, 17-readout and prallethrin bridge claims here. "
            "Only PBO + prallethrin has the matched 19 AIDs. Keep the panel-specific interpretation.")


def issues(sections):
    """Only an affirmative, pair-specific collision warrants a correction."""
    for i, blocks in enumerate(sections):
        for_watch = False
        for j, block in enumerate(blocks):
            if block[0] != "P":
                for_watch = tuple(block[:2]) == ("FIG", "audit5_bridge")
            scope = for_watch
            for line in science08.sentences(block[-1]):
                for clause in re.split(r";|\b(?:whereas|while|but|in contrast)\b", line, flags=re.I):
                    if _LEAD.search(clause):
                        if not _NEGATED.search(clause):
                            scope = False
                        continue
                    if _WATCH.search(clause):
                        scope = True
                    if scope and _SHARED.search(clause) and not _NEGATED.search(clause):
                        yield f"s{i}.b{j}", _MESSAGE
                        break
                else:
                    continue
                break
