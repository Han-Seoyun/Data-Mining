"""Registered section labels and lossless layout boundaries, shared by both author paths."""
import re

# Labels belong to the document template. No finding or paragraph is supplied here.
GROUPS = (
    ("Database Integration and Coverage", ("priority_coverage", "db_questions")),
    ("Candidate Prioritization", ("network48", "audit5_comparison", "priority_ranks", "candidate_decisions")),
    ("Molecular Mechanisms and Mixture Assessment", ("priority_network", "priority_assays", "assay_comparison")),
    ("Observed Interactions in Published Studies", ("priority_interactions",)),
    ("Network and Pathway Sensitivity", ("priority_sensitivity", "analysis_corrections")),
    ("Surveillance and Psychiatric Evidence", ("audit5_bridge", "audit5_mental", "priority_geo")),
    ("Individual Variability and Clinical Evidence", ("priority_human", "priority_survey", "clinical_context")),
)
SECTION_BY_DISPLAY = {key:title for title, keys in GROUPS for key in keys}


def author_map():
    return ("RESULTS SECTIONS. Use a distinct H record for every represented group below. "
            "Follow this sequence. Keep paired displays together. Add subtopics when needed. "
            "Separate a heading from prose, and never collapse the research under one H. "
            "Omit empty sections. The overview precedes the first H. "
            "In a patch or individual-section request, keep existing sections and addresses.\n"
            + "\n".join(title + " — " + ", ".join(keys) for title, keys in GROUPS))


# Split only at complete sentence boundaries tied to a new scientific question.
# Matching the beginning, rather than all citations, keeps a compound's reasoning intact.
SHIFT = re.compile(
    r"(?<=[.!?]) (?=(?:The (?:reduced.source counterexample|separate surveillance priority|"
    r"molecular priority|main unresolved question|strongest counterexample|full.pair screen)|"
    r"(?:If |When )?(?:human )?CYP3A4\b|Human (?:joint effects|associations|cohorts)\b|"
    r"Human.derived cell|In (?:human.derived|contrast,|the bed.net study|the South India)|"
    r"(?:In |For )?the same 12 (?:fixed |evaluable )?pairs|After (?:both|joint) exclusions?|"
    r"(?:PBO|Piperonyl butoxide) (?:\+|plus) pyrethrins\b|"
    r"Permethrin (?:\+|plus) prallethrin\b|(?:The )?NHANES\b|ClinPGx\b|"
    r"The RID record|The primary pathway analysis|A separate (?:flaw|study|analysis)|"
    r"Removing the highest.impact hub|The seven.gene and legacy 12.gene analyses|"
    r"In the Korean|Prenatal PBO))", re.I)


def paragraphs(text):
    """Offer whitespace changes only. Never strip, synthesize or relocate a claim."""
    start = 0
    for boundary in SHIFT.finditer(text):
        if boundary.start() - start < 125 or len(text) - boundary.end() < 90:
            continue
        # A sequence of estimates for the same endpoint belongs together.
        topic = re.match(r"(?:The )?(NHANES|ClinPGx)\b", text[boundary.end():], re.I)
        if topic and re.match(r"(?:The )?" + topic[1] + r"\b", text[start:], re.I):
            continue
        yield text[start:boundary.start()]
        start = boundary.end()
    yield text[start:]

def layout_example(route):
    """Give the model the complete section boundaries without authoring any findings."""
    import json
    # Demonstrate where the scientific question changes, without setting a
    # paragraph count or supplying prose for the author to copy.
    second_focus = {
        "candidate_decisions": "Explain the strongest counterexample and its effect on selection.",
        "priority_network": "Separate the conditional mechanism from recorded evidence.",
        "priority_interactions": "Distinguish the study comparison from the limits of transfer to the inventory.",
        "priority_human": "Interpret the genetic network separately from population differences.",
    }
    for heading, keys in GROUPS:
        included = [key for key in keys if key in route]
        if not included:
            continue
        yield json.dumps(["H", heading], separators=(",", ":"))
        for key in included:
            kind = route[key]["kind"]
            yield json.dumps([kind, key, "Caption with source numbers."], separators=(",", ":"))
            yield '["P","Interpret the comparison in context with its citations."]'
            if key in second_focus:
                yield json.dumps(["P",second_focus[key]], separators=(",", ":"))
