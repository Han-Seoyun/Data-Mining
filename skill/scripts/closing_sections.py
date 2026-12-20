"""Locate the scientific decision independently of the post-conclusion reflection."""
import re

IMPROVEMENTS = "Experimental Challenges and Improvements"


def is_improvements(title):
    text = re.sub(r"^\s*(?:\d+[.)]?\s+)?", "", title).strip(" :.")
    return text.casefold() in {IMPROVEMENTS.casefold(), "experimental challenges & improvements",
                               "experimental trial and error and improvements",
                               "experimental challenges and improvements made"}


def decision_index(headings, *, template_summary=True):
    """Use the explicit decision when present, with a legacy last-section fallback."""
    eligible = [i for i, title in enumerate(headings)
                if not is_improvements(title) and title.strip().casefold() != "references"
                and not (template_summary and i == 0 and title.strip().casefold() == "summary")]
    for pattern in (r"\bconclusions?\b", r"\b(?:decisions?|recommendations?)\b"):
        for i in reversed(eligible):
            if re.search(pattern, headings[i], re.I):
                return i
    return eligible[-1] if eligible else None


def plan_decision(plan, sections):
    headings = [item.get("heading", "") for item in plan.get("sections", [])]
    # Older diagnostics can have only one generic heading for several groups.
    if len(headings) != len(sections):
        return len(sections) - 1 if sections else None
    # The plan holds overview separately. A legacy author section called
    # Summary can still be the closing discussion in that representation.
    return decision_index(headings, template_summary=False)


def event_decision(events):
    indices = [i for i, item in enumerate(events) if item[0] == "H"]
    index = decision_index([events[i][1] for i in indices])
    return indices[index] if index is not None else None


def arrange(events):
    """Only move an intact, identifiable Solar paragraph. Never compose missing prose."""
    if any(e[0] == "H" and is_improvements(e[1]) for e in events):
        return [("H", IMPROVEMENTS) if e[0] == "H" and is_improvements(e[1]) else e
                for e in events]
    start = event_decision(events)
    if start is None or not re.search(r"\bconclusions?\b", events[start][1], re.I):
        return events
    tail = events[start + 1:]
    if len(tail) < 2 or any(e[0] != "P" for e in tail):
        return events
    from evidence_gate import closing_correction
    candidates = [i for i, (_, text) in enumerate(tail) if closing_correction(text)
                  and not re.search(r"surveill|synerg|causation|molecular follow.up", text, re.I)]
    if len(candidates) != 1:
        return events
    paragraph = tail.pop(candidates[0])
    if not any(re.search(r"surveill|synerg|monitor|molecular follow.up", e[1], re.I) for e in tail):
        return events
    return [*events[:start + 1], *tail, ("H", IMPROVEMENTS), paragraph]
