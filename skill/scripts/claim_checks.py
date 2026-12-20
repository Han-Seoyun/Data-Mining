"""High-precision semantic claim checks learned from the report-10 audit.

These checks validate units, comparison frames, species and study context.  They
return correction instructions only and never generate manuscript prose.
"""
from __future__ import annotations

import re


class Critical(str):
    """A specific contradiction suitable for one bounded correction request."""


# Kept public so the bounded partial-correction harness can allow exactly these
# machine-authored findings without allowing arbitrary local prose.
INVENTORY_CITATION = "Source [2] covers reported illnesses. Use [23] alone for inventory counts and BH tests. Cite the CDC observation separately with [2]."
CHILD_CONTEXT = "Keep the child ADHD study [11] separate from the adult PHQ-9 survey [33]."
SOURCE_SENSITIVITY = (
    "Keep node counts separate from rank stability: PBO + prallethrin has 65, 50, 65 and 0 nodes "
    "with all sources, without PubChem, without EPA and without both; its fixed-cohort ranks are "
    "1, 1, 1 and tied 5 [26].")
CTD_JOIN_COUNTS = (
    "For J04, the chemical-gene extract has 1,313 distinct Entrez IDs, the disease-gene extract has "
    "3,510, their intersection has 400 and the many-to-many join has 7,880 rows [24].")
UNEVALUABLE_PAIRS = (
    "Among 48 observed pairs, 20 are evaluable (including two measured zero-overlap pairs); of the "
    "28 unevaluable pairs, 26 lack a mapping for one ingredient and two lack mappings for both [26].")
MESSAGES = frozenset({
    INVENTORY_CITATION, CHILD_CONTEXT, SOURCE_SENSITIVITY, CTD_JOIN_COUNTS, UNEVALUABLE_PAIRS,
    "J04 uses distinct Entrez Gene IDs: 400 of 1,313 chemical-gene-side IDs match the disease-gene extract; the join produces 7,880 rows [24].",
    "Name the J04 unit as distinct Entrez Gene IDs and distinguish 400 matched IDs from 7,880 joined rows [24].",
    "Use [24] for the J04 Entrez-ID join counts.",
    "Under either single-source omission PBO + prallethrin is sole rank 1; a tied rank occurs only after omitting both EPA and PubChem [26].",
    "The contrast-wide BH families are 20,848 tested genes for GSE53987 and 16,333 retained genes for GSE251778; candidate coverage uses 45/46 or 7/7 [32].",
    "Use [32] for the contrast-wide GEO BH-family sizes.",
    "Compare like units after assay restriction: 46 to 31 genes and 65 to 45 total nodes [26] [28].",
    "Tie PBO-CYP3A4 inhibition to directional activity 17706609 (single-protein IC50 3,000 nM) [28], or describe activity 5066653 as mode unresolved.",
    "Source [1] supports inhibition of insect detoxification enzymes but does not identify esterase; use the broader enzyme description.",
    "Attribute increased CYP3A4 mRNA to human hepatocytes; describe the rat CYP endpoints separately [5].",
    "Separate the [11] contrasts: 1.50 is per tenfold urinary 3-PBA rise; OR 2.42 compares detected versus nondetected 3-PBA.",
    "Source [18] confirms in-vitro inhibition; the human mechanism remained unresolved despite the felodipine result.",
    "Describe the [20] population as deliberate self-harm patients with acute ingestion before interpreting admission OR 2.55.",
    "Label these chemical-specific gene examples as standalone CTD records; expanded paths can contain different common-gene routes [27].",
    "Use [31] for the 133-gene pair background and 46 selected genes.",
    "Use [28] in the sentence that says the ChEMBL row does not resolve activity mode.",
})


CITATION_CONTEXT = {
    "aop events": (29, "Cite the AOP 442 event count or event sequence with [29]. Keep [24] only when describing the saved-extract question or row inventory."),
    "fixed cohort": (26, "Cite the same-12-pair fixed cohort and source-exclusion comparison with [26]."),
    "matched aids": (28, "Cite the 57-to-48 matched-AID filtering result with [28]."),
    "string mapping": (30, "Cite the exact STRING mapping result of 44 human proteins with [30]."),
    "nr3c1 omission": (27, "Cite the NR3C1 omission result, 9 to 3 common-gene mental terms, with [27]."),
}


def _sentences(text: str) -> list[str]:
    protected = re.sub(r"\bet al\.", "et al§", text, flags=re.I)
    return [part.strip().replace("§", ".") for part in
            re.split(r"(?<=[.!?])\s+|\n+", protected) if part.strip()]


def _has(text: str, pattern: str) -> bool:
    return bool(re.search(pattern, text, re.I))


def _swapped_omission(text: str) -> bool:
    """Only inspect a single, explicit condition and named pair, never pooled contrasts."""
    if not _has(text, r"\b(?:PBO|piperonyl butoxide)\s*(?:\+|and|with|-)\s*prallethrin\b"):
        return False
    if _has(text, r"\b(?:not|never|neither|both|rather than|instead of|from|versus|vs|all sources?)\b"):
        return False
    sources = re.findall(r"\b(?:PubChem|EPA)\b", text, re.I)
    if len(sources)!=1 or len(re.findall(r"\b(?:50|65)\b", text))!=1:
        return False
    db=sources[0]
    wrong="65" if db.lower()=="pubchem" else "50"
    omission=rf"(?:without|omitting|after removing|excluding|dropping)\s+{db}\b"
    return (_has(text, rf"\b{omission}\b.{{0,60}}\b(?:left|leaves|retained|had|scored|has|yielded) (?:it (?:at|with) )?{wrong} (?:total )?nodes\b")
            or _has(text, rf"\b{wrong} (?:total )?nodes {omission}"))


def citation_context_advice(text: str) -> list[str]:
    """Flag missing source numbers for high-risk, result-specific statements.

    These findings are deliberately advisory.  They direct a bounded Solar
    correction but never suppress a DOCX when the prose is otherwise usable.
    A caption or adjacent paragraph cannot supply a citation for the current
    sentence.
    """
    result: list[str] = []
    for sentence in _sentences(text.replace("−", "-")):
        clean = sentence.replace("–", "-").replace("‑", "-")
        refs = {int(number) for number in re.findall(r"\[(\d+)\]", sentence)}
        checks = (
            ("aop events", _has(clean, r"\b(?:7|seven)\s+(?:curated\s+)?events?\b.{0,55}\bAOP(?:-Wiki)?\s*442\b|"
                                      r"\bAOP(?:-Wiki)?\s*442\b.{0,55}\b(?:7|seven)\s+(?:curated\s+)?events?\b")),
            ("fixed cohort", _has(clean, r"\b(?:same|fixed|common)\s+(?:set\s+of\s+)?12\s+(?:evaluable\s+)?pairs?\b|"
                                        r"\b12\s+(?:evaluable\s+)?pairs?\b.{0,35}\b(?:all four|source[- ]exclusion|screen|scenario)")),
            ("matched aids", _has(clean, r"\b57\b.{0,55}\bAIDs?\b.{0,32}\b48\b|"
                                        r"\b57\b.{0,45}\b48\b.{0,25}\bAIDs?\b|"
                                       r"\b57\s*(?:to|->|→)\s*48\s+AIDs?\b|"
                                       r"\bAIDs?\b.{0,25}\b57\b.{0,45}\b48\b")),
            ("string mapping", _has(clean, r"\b44(?:/46)?\s+(?:exact(?:ly)?\s+matched\s+)?human\s+proteins?\b|"
                                         r"\bSTRING\b.{0,55}\b44/46\b")),
            ("nr3c1 omission", _has(clean, r"\bNR3C1\b.{0,75}\b(?:9|nine)\b.{0,35}\b(?:3|three)\b|"
                                         r"\b(?:9|nine)\b.{0,35}\b(?:3|three)\b.{0,75}\bNR3C1\b")),
        )
        for name, applies in checks:
            source, message = CITATION_CONTEXT[name]
            if applies and source not in refs:
                result.append(message)
    return list(dict.fromkeys(result))


def errors(text: str) -> list[str]:
    """Return actionable scientific corrections for semantically wrong claims."""
    result: list[str] = []
    for sentence in _sentences(text.replace("−", "-")):
        clean = re.sub(r"\[(\d+)\]", "", sentence).replace("–", "-").replace("‑", "-")
        refs = {int(number) for number in re.findall(r"\[(\d+)\]", sentence)}

        if (2 in refs and _has(clean, r"\b(?:8\s*(?:/|of)\s*111|0\.0001984|0\.125)\b")
                and _has(clean, r"product|co[- ]?list|inventory|630 pairs")
                and not _has(clean, r"illness|surveillance (?:data|reports?)|34\b|94\b|neurolog|CDC|symptoms? (?:cases|reports)")):
            result.append(INVENTORY_CITATION)
        if (11 in refs and 33 not in refs and _has(clean,r"\b(?:2\.42|1\.50)\b")
                and _has(clean, r"adult (?:sample|PHQ-9|NHANES)|NHANES 2013[-–]14")
                and not _has(clean, r"child|aged 8|8[-–]15")):
            result.append(CHILD_CONTEXT)
        if _has(clean, r"\b400\b.{0,35}\b1,?313\b|\b1,?313\b.{0,35}\b400\b"):
            if _has(clean, r"disease[- ]gene (?:pairs?|rows?|associations?)"):
                result.append(
                    "J04 uses distinct Entrez Gene IDs: 400 of 1,313 chemical-gene-side IDs match the disease-gene extract; the join produces 7,880 rows [24].")
            elif not _has(clean, r"distinct Entrez(?: Gene)? IDs?|unique Entrez(?: Gene)? IDs?"):
                result.append(
                    "Name the J04 unit as distinct Entrez Gene IDs and distinguish 400 matched IDs from 7,880 joined rows [24].")
            if 24 not in refs:
                result.append("Use [24] for the J04 Entrez-ID join counts.")

        # The 400 IDs are the intersection, not the disease-gene-side universe.
        # Keep this deliberately narrower than a general co-occurrence check so a
        # correct statement such as "400 matched the disease-gene extract" passes.
        if (_has(clean, r"(?:\b400(?: distinct| unique)?(?: Entrez(?: Gene)?)?(?: IDs?)? (?:on|in) the disease[- ]gene side\b|"
                        r"\bdisease[- ]gene (?:side|extract) (?:had|contained|comprised|included|yielded|holds?) (?:only )?400\b)")
                and not _has(clean,r"\b400 (?:of|among|from|out of)\b|\b400\b.{0,40}\b(?:match|overlap|shared|intersect|in common)|"
                                   r"\b(?:matched|shared|overlap|intersection|not)\b.{0,15}\b400\b")):
            result.append(Critical(CTD_JOIN_COUNTS))

        if _swapped_omission(clean):
            result.append(Critical(SOURCE_SENSITIVITY))

        # A report-12 summary preserved the lead's rank but incorrectly preserved
        # its 65-node count across both single-source exclusions. PubChem removal
        # reduces that count to 50; EPA removal leaves it at 65.
        if (_has(clean, r"\b65\s+nodes?\b")
                and _has(clean, r"\b(?:preserv\w*|retain\w*|remain\w*|unchanged)\b")
                and _has(clean, r"\b(?:all sources?.{0,45}single[- ]source exclusions?|"
                                r"single[- ]source exclusions?.{0,45}all sources?)\b")):
            if not _has(clean, r"\b50\b|\b(?:retain\w*|preserv\w*) (?:its |the )?(?:top |first[- ]place )?rank\b"):
                result.append(Critical(SOURCE_SENSITIVITY))

        # "lacked mappings on both sides" was used for all 28 unevaluable pairs,
        # although only two lack both ingredient mappings and 26 lack one side.
        coverage = re.sub(r"\b(?:one|either)(?: side| ingredient)? or both\b", "one", clean, flags=re.I)
        if (_has(clean, r"\b28\b") and not _has(clean, r"\b(?:two|2|26)\b.{0,24}\black(?:ed|ing)?\b|"
                                                    r"\b(?:two|2) (?:of|among) (?:the |these )?28\b|"
                                                    r"\bnot (?:all |every )?(?:the )?28\b") and
                (_has(coverage, r"\black(?:ed|ing)? mappings? on both sides\b") or
                 _has(coverage, r"\bboth (?:ingredients?|sides)(?:(?!\b(?:and|but|whereas|while)\b|[;,.]).){0,20}\black(?:ed|ing)? (?:a )?mapp") or
                 _has(coverage, r"\black(?:ed|ing)? (?:a )?mapp.{0,20}both (?:ingredients?|sides)"))):
            result.append(Critical(UNEVALUABLE_PAIRS))

        if (_has(clean, r"(?:dropping|removing|omitting|without).{0,32}(?:either|one).{0,24}(?:source|EPA|PubChem)")
                and _has(clean, r"(?:tie|tied|joint|shared).{0,15}(?:rank|first|1)|rank 1.{0,15}(?:tie|tied|joint|shared)")):
            result.append(
                "Under either single-source omission PBO + prallethrin is sole rank 1; a tied rank occurs only after omitting both EPA and PubChem [26].")

        family = _has(clean, r"\b(?:20,?848|16,?333)\b")
        reversed_family = (
            _has(clean, r"\bGSE53987\b[^,;]{0,36}\b16,?333\b") and not _has(clean, r"\b20,?848\b") or
            _has(clean, r"\bGSE251778\b[^,;]{0,36}\b20,?848\b") and not _has(clean, r"\b16,?333\b") or
            _has(clean, r"GSE53987.{0,32}16,?333.{0,32}GSE251778.{0,32}20,?848|"
                        r"GSE251778.{0,32}20,?848.{0,32}GSE53987.{0,32}16,?333"))
        # Do not reject the correct contrast "candidate coverage is not the BH
        # family". Only a reversed study mapping or a direct denial that a known
        # contrast-wide count is the BH family is an error.
        denied_family = _has(clean,
            r"\b(?:20,?848|16,?333)\s+(?:tested |retained )?(?:genes?|counts?)\b"
            r".{0,16}\b(?:is|are|was|were)\s+not\b.{0,20}\b(?:BH|FDR)\b.{0,12}\b(?:famil|denominator|universe)")
        if family and (reversed_family or denied_family):
            result.append(
                "The contrast-wide BH families are 20,848 tested genes for GSE53987 and 16,333 retained genes for GSE251778; candidate coverage uses 45/46 or 7/7 [32].")
        if family and _has(clean, r"GSE(?:53987|251778)|\b(?:BH|FDR|GEO)\b|contrast-wide") and 32 not in refs:
            result.append("Use [32] for the contrast-wide GEO BH-family sizes.")

        if (_has(clean, r"46[- ]gene (?:full )?screen") and _has(clean, r"45[- ]node assay")
                and _has(clean, r"(?:differ|reduc|strict|filter)")):
            result.append(
                "Compare like units after assay restriction: 46 to 31 genes and 65 to 45 total nodes [26] [28].")

        directional_pbo = _has(clean, r"\bPBO\b.{0,32}\b(?:inhibit\w*|inhibition)\b.{0,24}\bCYP3A4\b|"
                                      r"\bCYP3A4\b.{0,24}\b(?:inhibit\w*|inhibition)\b.{0,32}\bPBO\b")
        directional_record = (_has(clean, r"(?:activity\s*)?17706609")
                              and _has(clean, r"\bIC50\b.{0,12}\b3,?000\s*nM\b|\b3,?000\s*nM\b.{0,12}\bIC50\b")
                              and 28 in refs)
        mode_unspecified = _has(clean, r"inhibitors? and substrates?|(?:unresolved|uncertain|cannot|does not|did not|fails? to)"
                                       r".{0,24}inhibit|inhibition (?:versus|or) substrate")
        if directional_pbo and not directional_record and not mode_unspecified:
            result.append(
                "Tie PBO-CYP3A4 inhibition to directional activity 17706609 (single-protein IC50 3,000 nM) [28], or describe activity 5066653 as mode unresolved.")

        if 1 in refs and _has(clean, r"\besterase (?:inhibit\w*|block\w*)\b"):
            result.append(
                "Source [1] supports inhibition of insect detoxification enzymes but does not identify esterase; use the broader enzyme description.")

        if (5 in refs and _has(clean, r"\brat and human hepatocytes\b|\bhuman and rat hepatocytes\b")
                and _has(clean, r"\bCYP3A4 mRNA\b")):
            result.append(
                "Attribute increased CYP3A4 mRNA to human hepatocytes; describe the rat CYP endpoints separately [5].")

        if (11 in refs and _has(clean, r"\b(?:ten[- ]?fold|10[- ]?fold|ten times)\b")
                and _has(clean, r"\b2\.42\b") and not _has(clean, r"detect\w*.{0,22}(?:versus|vs\.?|compared with|and).{0,16}(?:non|un)?detect|(?:non|un)?detect\w*.{0,22}(?:versus|vs\.?|compared with).{0,16}detect")):
            result.append(
                "Separate the [11] contrasts: 1.50 is per tenfold urinary 3-PBA rise; OR 2.42 compares detected versus nondetected 3-PBA.")

        if (18 in refs and _has(clean, r"peppermint oil.{0,36}inhibit\w*.{0,20}CYP3A4")
                and _has(clean, r"in vitro and in vivo|in vivo and in vitro")):
            result.append(
                "Source [18] confirms in-vitro inhibition; the human mechanism remained unresolved despite the felodipine result.")

        if (20 in refs and _has(clean, r"south india|iyadurai|\b379\b")
                and _has(clean, r"(?:type II|type 2).{0,65}(?:admission|hospital)|(?:admission|hospital).{0,65}(?:type II|type 2)")
                and not _has(clean, r"deliberate|self[- ]harm|suicid|acute poison")):
            result.append(
                "Describe the [20] population as deliberate self-harm patients with acute ingestion before interpreting admission OR 2.55.")

        standalone_pattern = (
            _has(clean, r"PBO.{0,24}CYP1A1.{0,16}CYP1A2") and
            _has(clean, r"pyrethrins.{0,24}CYP2B6") and
            _has(clean, r"autis")
        ) or (
            _has(clean, r"PBO.{0,24}IL1B") and
            _has(clean, r"pyrethrins.{0,24}AKT1.{0,16}CASP4") and
            _has(clean, r"schizophren")
        )
        if standalone_pattern and not _has(clean, r"stand[- ]?alone CTD|strict CTD|direct CTD|CTD[- ](?:alone|only|standalone)|CTD in isolation"):
            result.append(
                "Label these chemical-specific gene examples as standalone CTD records; expanded paths can contain different common-gene routes [27].")

        if (_has(clean, r"primary pair[- ]background|pair background")
                and _has(clean, r"\b133\b") and _has(clean, r"\b46\b") and 31 not in refs):
            result.append("Use [31] for the 133-gene pair background and 46 selected genes.")

        if (_has(clean, r"\b(?:that|this) ChEMBL row\b|\b(?:that|this) row\b")
                and _has(clean, r"inhibition versus substrate|inhibitor (?:or|versus) substrate")
                and 28 not in refs):
            result.append("Use [28] in the sentence that says the ChEMBL row does not resolve activity mode.")

    return list(dict.fromkeys(result))
