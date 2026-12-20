"""High-precision semantic claim checks learned from the report-10 audit.

These checks validate units, comparison frames, species and study context.  They
return correction instructions only and never generate manuscript prose.
"""
from __future__ import annotations

import re


# Kept public so the bounded partial-correction harness can allow exactly these
# machine-authored findings without allowing arbitrary local prose.
INVENTORY_CITATION = "Source [2] covers reported illnesses. Use [23] alone for inventory counts and BH tests. Cite the CDC observation separately with [2]."
CHILD_CONTEXT = "Keep the child ADHD study [11] separate from the adult PHQ-9 survey [33]."
MESSAGES = frozenset({
    INVENTORY_CITATION, CHILD_CONTEXT,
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


def _sentences(text: str) -> list[str]:
    protected = re.sub(r"\bet al\.", "et al§", text, flags=re.I)
    return [part.strip().replace("§", ".") for part in
            re.split(r"(?<=[.!?])\s+|\n+", protected) if part.strip()]


def _has(text: str, pattern: str) -> bool:
    return bool(re.search(pattern, text, re.I))


def errors(text: str) -> list[str]:
    """Return actionable scientific corrections for semantically wrong claims."""
    result: list[str] = []
    for sentence in _sentences(text.replace("−", "-")):
        clean = re.sub(r"\[(\d+)\]", "", sentence)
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
        if family and (reversed_family or _has(clean,
                r"(?:not|aren.t).{0,30}(?:BH|FDR|correction) (?:famil|denominator|universe)")):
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
