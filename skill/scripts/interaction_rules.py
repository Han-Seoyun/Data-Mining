"""Appraisal of a matched-outcome comparison, separate from node-based ranking."""
import csv
import json
import re
from collections import Counter

from closing_sections import plan_decision

GUIDE = """INTERACTION AND SOURCE CHECK
Use priority_network and priority_assays as consecutive evidence for the decision. In the network, E04 is the in vitro PBO inhibition record [28]. E10 depends on CYP3A4 contributing materially to prallethrin clearance and on incomplete compensation by other routes. Any change in internal parent exposure is hypothetical [28]. E08 applies a class mechanism by analogy. E09 is the curated neural sequence [29]. In Conclusion connect the rank [26] to this conditional metabolic explanation [28] and to the class-level neural hypothesis [29] without claiming a measured joint response [44].
In priority_assays A compare human-target AIDs [28]. B counts separate rat-cell activity calls [29]. C shows the illustrative Bliss reference [43] and the study screen [44]. Use experiment/tables/priority_bliss_screen.csv for the 48-pair result. No pair in the stored extracts has comparable fractional effects for both agents alone and together. The three types remain unassigned [44]. Do not quote a 0% effect or a count of additive pairs. Use experiment/tables/priority_bliss_example.csv only as a teaching illustration [43] [44]. Keep hypothetical values in the graphic. A larger normalized effect indicates greater adverse response. Expected = A + B - A*B. Joint minus expected below, equal to or above zero indicates antagonism, additivity or synergy relative to Bliss. Report only descriptive directions for illustrative points. Use uncertainty for observed data. Wolansky [4] uses a different dose-addition null for an 11-pyrethroid rat mixture that includes permethrin and does not include prallethrin; it is not pair evidence. The missing Bliss comparison does not evaluate psychiatric causation. If using [45], the partner is hydramethylnon and the system is bronchial epithelium. It supplies no PBO pair or neural comparison.
Do a local citation check before finishing each caption. Cite every panel using all assigned IDs together after a single comparison label. Keep the interpretation in the paragraph below. db_questions needs extract scope [24], AIDs [28] and AOP evidence [29]; 442 is the AOP identifier and 7 is the extracted event-row count. analysis_corrections needs audit [24], cohort [26], NR3C1 [27], AIDs [28], STRING [30]. Repeat the appropriate ID in any sentence using that fact. A bare [24] cannot support a specific biological result. In a patch, preserve unflagged fields."""


def comparison_packet(root, registry):
    """Same reviewed contrasts in complete, section and correction requests."""
    def rows(name):
        with (root / name).open(encoding="utf-8-sig", newline="") as file:
            return list(csv.DictReader(file))

    base = "data/neuro_comparison/"
    studies = rows(base + "study_extract.csv")
    pairs = rows("experiment/tables/priority_interactions.csv")
    review = rows(base + "archive_review.csv")
    table = json.loads((root / base / "bayley_table2.json").read_bytes())
    for item in studies:
        if registry[int(item["citation"])]["id"] != "PMID " + item["pmid"]:
            raise ValueError("Compare bibliography and contrast " + item["contrast"])
    labels = {v["id"]: k for k,v in registry.items()}
    placements = {}
    for r in pairs:
        if r["pair_index"] in {"1","4","7","8","10"}:
            placements[r["pair_index"]] = {k:r[k] for k in ("a","b","overlap","single_name_pmids")}
    facts = {
        "data/neuro_comparison/study_extract.csv": studies,
        "data/neuro_comparison/bayley_table2.json [51] Table 2":table["adjusted_high_Mn_by_lead"],
        "experiment/tables/priority_interactions.csv [50]":{
            "pairs": len(pairs), "selected studies":len({r["pmid"] for r in studies}),
            "ingredient match":dict(Counter(r["overlap"] for r in pairs)), "examples":placements,
            "unique PMIDs screened":len({p for r in pairs for p in r["unique_pmids"].split("|") if p}),
            "search hits":len({p for r in pairs for p in r["screen_hits"].split("|") if p}),
            "unique manual decisions including targeted checks":len(review)},
        "data/neuro_comparison/archive_review.csv [50] selected audits":[
            dict(r, citation=labels["PMID "+r["pmid"]]) for r in review
            if r["pmid"] in {"23460558","2547381","35296421"}],
    }
    return """EXTERNAL NEUROTOXICITY COMPARISONS
Use FIG priority_interactions after assay_comparison. Keep the figure, the short interpretation and the consequence for selection together. Cite the plotted studies in the caption so they reach References. Choose one insight for prose. Do not recite the grid.
A [51] is a difference in lead slopes for manganese quintile 5 versus quintiles 2–4 in overlapping samples. Ages 12 and 24 months refer to blood sampling. The two 12-month intervals exclude zero. Both 24-month intervals span zero. Neither a time interaction nor equivalence follows from comparing significance. The coefficients are not risks or Bliss deltas.
B compares study-specific directions. [13] is a PBO association. Permethrin and prallethrin are different. [46] measured parent-rated ADHD symptoms and found no pesticide class interaction. [47] authors interpreted metal associations as synergistic or antagonistic. [48] six-pyrethroid oxidative responses were compatible with dose addition. [49] the same binary contrast changed direction across conditions in a human-derived cell line. [52] is cellular antagonism on an isobologram. Keep these findings within their systems and models.
C [50] compares names within a single contrast in ONLY seven purposively selected studies. It is separate from the broader archived audit and the 48-pair Bliss screen [44]. Preserve the network selection criterion [26]. Leave the full ranking in the figure. Report the difference between named overlap and matched responses. Pooling studies creates spurious matches for deltamethrin + PBO and lambda-cyhalothrin + PBO [50]. The fish observation for lambda-cyhalothrin + PBO [53] is outside the seven. The secondary review on PBO + prallethrin [55] motivates follow-up without a primary matched human endpoint or interaction classification. Keep the CYP3A4 bridge conditional [28] [29].
For Experimental Challenges and Improvements use one documented correction [50]. Pooling studies produced two spurious matches. Matching within a contrast removed both. Alternatively explain why an electrophoresis reagent for pair 27 [54] was excluded. Never claim an actual change to the original network ranking. During correction only edit authorized fields.
""" + json.dumps(facts, ensure_ascii=False, separators=(",",":"))


def literature_advice(text):
    """Local reference feedback, never a generation or approval gate."""
    for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text):
        if re.search(r"\b(?:no |non[- ]significant ).{0,30}interaction.{0,45}(?:confirm|indicat|prov|establish|imply)\w* (?:an )?additiv",sentence,re.I):
            yield "A null interaction test is inconclusive about additivity. Check the reference scale [46]."
        for pattern, ref in ((r"\bEadeh\b",46), (r"\bFreire\b|\bINMA\b",47),
                             (r"\bRomero\b",48), (r"\bCheng\b|\bSK-N-SH\b",49),
                             (r"\bClaus Henn\b|Bayley.{0,70}manganese",51), (r"\bHinojosa\b",52),
                             (r"\bPiner\b|Oreochromis",53), (r"\bIshikawa\b|electrophoresis",54),
                             (r"\bSingh\b.{0,80}\bprallethrin\b",55)):
            if re.search(pattern,sentence,re.I) and f"[{ref}]" not in sentence:
                yield f"Check the study attribution in this sentence against [{ref}]."


def contradictions(sentence):
    """Only clear claims about a study pair can trigger existing bounded correction."""
    t = sentence.casefold().replace("piperonyl butoxide", "pbo")
    if re.search(r"\b(?:no|none|never|not|neither|cannot|without|hypothetical|illustrative|example|"
                 r"hypothesis|unresolved|unconfirmed|uncertain|unmeasured|unavailable|could|might|may)\b", t):
        return []
    pair = (r"(?:\b(?:pbo|permethrin)\s*(?:\+|and|with|plus|[–-])\s*(?:prallethrin|pyrethrins)\b"
            r"|\b(?:lead|selected|primary|surveillance) (?:pair|combination|mixture)\b)")
    # Handle a reversed assertion and explicit project pair IDs without matching external pairs.
    if (re.search(r"\b(?:confirms?|proves?|establishes?|demonstrates?)\s+(?:human |clinical )?"
                  r"(?:synergy|antagonism|additivity)\s+(?:for|of|in|between)\s+" + pair, t)
            or re.search(r"\b(?:project |candidate )?pair\s*#?(?:[1-9]|[1-3]\d|4[0-8])\s+(?:showed|proved|confirmed|exhibited)"
                         r"\s+(?:synergy|antagonism|additivity)\s+in humans\b", t)):
        return ["Keep study-specific findings separate from the unclassified project pairs [44] [50]."]
    if re.search(pair + r".{0,45}\b(?:was|is|proved|demonstrated|showed|confirmed|exhibited|produced|classified as)"
                 r"\s+(?:(?:a|an|as|significant|statistically|clearly|bliss[- ]defined|bliss|strong|human) )*"
                 r"(?:synerg(?:y|ism|istic)|antagonis(?:m|tic)|additiv(?:e|ity))\b", t):
        return ["Remove the unsupported type assignment. No matched single and joint effects are available [44]."]
    if (re.search(pair, t) and "bliss" in t and re.search(r"\b0\.58\b|\b58\s*%", t)
            and re.search(r"observed|measured|expected|calculated", t)):
        return ["The 58% Bliss reference belongs only to the teaching example [43] [44]."]
    return []


def editorial_notes(plan, sections):
    """Keep detail and source-completeness advice outside the approval criteria."""
    displays = {b[1] for group in sections for b in group if b[0] in ("FIG", "TABLE")}
    if "priority_assays" not in displays:
        return
    idx = plan_decision(plan, sections)
    if idx is None:
        return
    prose = [(j,b[1]) for j,b in enumerate(sections[idx]) if b[0] == "P"]
    if not prose:
        return
    conclusion = " ".join(t for _,t in prose)
    if not all(re.search(pattern, conclusion, re.I) for pattern in
               (r"CYP3A4", r"prallethrin", r"clearance|metabol|exposure", r"\[28\]", r"\[29\]")):
        decision = next((j for j,t in reversed(prose) if re.search(r"prallethrin", t, re.I)), prose[-1][0])
        yield f"s{idx}.b{decision}", "Connect the conditional CYP3A4 and prallethrin exposure hypothesis [28] to a class-level neural inference [29]."
    for i, group in enumerate(sections):
        for j, b in enumerate(group):
            if tuple(b[:2]) == ("FIG","priority_assays"):
                if not re.search(r"Bliss",b[-1],re.I):
                    yield f"s{i}.b{j}", "Identify the illustrative Bliss panel [43] and the separate eligibility result [44]."
