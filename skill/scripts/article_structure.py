"""Registered section labels and lossless layout boundaries, shared by both author paths."""
import re

# Labels belong to the document template. No finding or paragraph is supplied here.
SUMMARY = "Summary"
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
            "The renderer adds the Summary heading. Supply only overview prose, never a second Summary section. "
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
    r"The (?:both.detected (?:model|sample)|two blood findings|bed.net study|"
    r"South India hospital cohort|survey modifier panels|historical seven.gene|"
    r"Wagner.Schuman analysis|primary q values|strongest measured single.chemical record)|"
    r"In the hippocampal|In the Korean|Prenatal PBO))", re.I)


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

# A table answers a different question from its companion figure. These are
# author instructions, never text inserted into a document.
VISUAL_TASK = {
    "priority_coverage": "Explain how repeated identifiers affect the interpretation of matched rows.",
    "db_questions": "Decide which evidence can be linked for screening and what still lacks a common exposure.",
    "network48": "Distinguish missing coverage from measured zero overlap and explain why expanding sources matters.",
    "audit5_comparison": "Explain why frequency informs surveillance while shared targets guide molecular screening.",
    "priority_ranks": "Explain the shared-node rule and contrast single removals with joint exclusion on the same cohort. Leave the sequence of totals and ranks in the figure.",
    "candidate_decisions": "Weigh the strongest alternative and explain why the primary choice still merits follow-up. Skip row summaries.",
    "priority_network": "Trace one informative join. Separate measured inhibition from the conditional exposure and neural mechanism.",
    "priority_assays": "Distinguish single-agent readouts, illustrative Bliss outcomes and eligibility for actual mixture classification.",
    "assay_comparison": "Explain whether the leading pair survives filtering and what the restricted comparison can support.",
    "priority_interactions": "Compare reference models and explain why observed examples do not classify the candidate pairs.",
    "priority_sensitivity": "Explain how the evidence channel and prespecified background change confidence in the signal.",
    "analysis_corrections": "Explain which correction changes the comparison most and why it matters for selection.",
    "audit5_bridge": "Interpret the one-sided rat coverage for the surveillance pair and separate the pathway lookup.",
    "audit5_mental": "Explain how different genes reach a shared disease label and what hub removal reveals.",
    "priority_geo": "Weigh the adjusted tissue findings against confounding and missing pair exposure. The grid shows gene counts. Explain why the blood result does or does not change molecular priority.",
    "priority_human": "Move from GEO to individual variation. Distinguish the drug evidence, pesticide hypothesis and survey modifiers.",
    "priority_survey": "Explain what agreement across variance methods means for the product term. Leave all sample-size rows, coefficients, intervals and modifier q-values in the graphics.",
    "clinical_context": "Explain how population and denominator differences shape surveillance. Leave study estimates in the table. Compare the relevant designs and stop before reciting studies row by row.",
}


def layout_example(route):
    """Give the model the complete section boundaries without authoring any findings."""
    import json
    for heading, keys in GROUPS:
        included = [key for key in keys if key in route]
        if not included:
            continue
        yield json.dumps(["H", heading], separators=(",", ":"))
        for key in included:
            kind = route[key]["kind"]
            refs = " ".join(f"[{number}]" for number in route[key]["cite"])
            yield json.dumps([kind, key, f"Brief name of the comparison {refs}."], separators=(",", ":"))
            yield json.dumps(["P", VISUAL_TASK[key] + " Cite the relevant evidence."], separators=(",", ":"))
