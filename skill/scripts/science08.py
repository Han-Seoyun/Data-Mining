"""High-specificity scientific guards learned from the 07 report audit.

The functions in this module never rewrite prose.  They separate factual errors
that can change a conclusion from editorial advice, so advice cannot prevent a
reproducible report from being produced.
"""
from __future__ import annotations

import csv
import json
import re
from functools import lru_cache
from pathlib import Path

import claim_checks


REGISTRY = Path(__file__).resolve().parents[1] / "references" / "sections.json"


@lru_cache(maxsize=1)
def publications():
    return {int(n):v for n,v in json.loads(REGISTRY.read_text(encoding="utf-8"))["sources"].items()}


@lru_cache(maxsize=1)
def citation_identities() -> dict[str, tuple[int, str]]:
    """Return author/organization tokens mapped to their registered source."""
    data = publications()
    identities: dict[str, tuple[int, str]] = {}
    for number, entry in data.items():
        label = entry["label"]
        first = re.match(r"([A-Z][A-Za-zÀ-ž-]+)(?:\s+[A-Z]{1,4})?\s+(?:et al\.|Journal|NHANES)", label)
        if first and first.group(1).casefold() not in {"cdc", "ncbi"}:
            identities[first.group(1).casefold()] = (int(number), entry["id"])
        if entry["id"].startswith("CDC MMWR"):
            identities["cdc mmwr"] = (int(number), entry["id"])
        if label.startswith("EFSA "):
            identities["efsa"] = (int(number), entry["id"])
    return identities


def _sentences(text: str) -> list[str]:
    protected = re.sub(r"\bet al\.", "et al§", text, flags=re.I)
    return [s.strip().replace("§", ".") for s in re.split(r"(?<=[.!?])\s+|\n+", protected) if s.strip()]


sentences = _sentences


def _negated(prefix: str) -> bool:
    return bool(re.search(
        r"(?:does|did|is|was|are|were|can|could)\s+not(?:\s+\w+){0,3}\s*$|"
        r"\bcannot(?:\s+\w+){0,3}\s*$|\b(?:no|not)\s+$|\bavoids?\s+$", prefix, re.I))


@lru_cache(maxsize=1)
def ctd_pmids():
    file=REGISTRY.parents[2]/"experiment/tables/priority_network_edges.csv"
    with file.open(encoding="utf-8-sig",newline="") as stream:
        return {row["record_id"] for row in csv.DictReader(stream) if row["source_database"]=="CTD"}


def citation_errors(text: str) -> list[str]:
    """Detect explicit author/PMID-to-number contradictions.

    Missing citations are handled by the established evidence rules.  This
    function only blocks a positive mismatch, which keeps its false-positive
    rate low.
    """
    errors: list[str] = []
    identities = citation_identities()
    for sentence in _sentences(text):
        refs = {int(n) for n in re.findall(r"\[(\d+)\]", sentence)}
        folded=sentence.casefold()
        for token,(expected,source_id) in identities.items():
            hit=re.search(rf"(?<![\w-]){re.escape(token)}(?![\w-])",folded)
            if not hit:
                continue
            rest=folded[hit.end():]
            year=re.match(r"(?:\s+[a-z]{1,3})?(?:\s+et al\.?)?[, (\s]+((?:19|20)\d{2})\b",rest)
            if year:
                registered=re.search(r"\b(?:19|20)\d{2}\b",publications()[expected]["label"])
                if registered and year[1]!=registered[0] and not (expected==4 and year[1]=="2010"):
                    errors.append(f"Check {token} year against [{expected}] ({source_id}), registered {registered[0]}.")
            if (refs or year or rest.lstrip().startswith("et al")) and expected not in refs:
                errors.append(f"Citation identity mismatch: {token} is [{expected}] ({source_id}), found {sorted(refs)}.")
            elif len(refs)>1:
                # An immediately attached, self-contained wrong citation is still wrong
                # when another clause happens to contain the correct number.
                local=re.match(r"(?:\s+et al\.?)?(?:[ ,(]*(?:19|20)\d{2}\)?)?\s*((?:\[\d+\]\s*)+)",rest)
                if local and f"[{expected}]" not in local[1]:
                    errors.append(f"Adjacent citation for {token} must include [{expected}].")
        for number,entry in publications().items():
            pmid=re.fullmatch(r"PMID\s+(\d+)",entry["id"])
            if pmid and re.search(rf"\b{pmid[1]}\b",sentence) and number not in refs:
                errors.append(f"PMID {pmid[1]} must cite [{number}], found {sorted(refs)}.")
        for pmid in re.findall(r"\bPMID\s*:?\s*(\d{6,9})\b",sentence,re.I):
            if "PMID "+pmid in ctd_pmids() and 27 in refs:
                continue
            if not any(entry["id"]=="PMID "+pmid for entry in publications().values()):
                errors.append(f"Unregistered PMID {pmid}. Use a registered publication.")
    return errors


FACT_RULES = (
    (r"\b(?:twenty|20) (?:available |eligible )?pairs (?:are|were) (?:shown|displayed) in the full scenario",
     "The rank figure plots three representative pairs. Twenty and twelve are comparison denominators [26]."),
    (r"\b(?:PBO|piperonyl butoxide)\s*\+\s*prallethrin (?:leads|led|ranked first|ranks first) (?:the )?(?:full|expanded|overall)[^.!?]{0,65}\b(?!65\b)\d+ (?:common |shared )?nodes\b",
     "The full-screen leader has 46 shared genes plus 19 terms, or 65 nodes [26]."),
    (r"across all four source (?:conditions|scenarios).{0,90}(?:leader|first|rank 1)\b.{0,35}PBO\s*\+\s*prallethrin|PBO\s*\+\s*prallethrin.{0,50}(?:first|led|rank 1)\b.{0,40}(?:all four|every source)",
     claim_checks.Critical("PBO + prallethrin leads three conditions and falls to tied fifth without EPA and PubChem [26].")),
    (r"\b(?:12|twelve)\b (?:psychiatric |mental )?(?:terms|disorders|diseases|MeSH IDs).{0,48}(?:through|via|by) (?:the )?(?:seven |7 )?(?:shared|common) genes",
     claim_checks.Critical("Shared labels total 12 but only 9 are reached through shared genes [27].")),
    (r"\b(?:each|every) additional channel requirement (?:lowers|reduces|decreases) the edge count",
     "Surveillance STRING counts are 4, 4, 3, 1. The first filter preserves four edges [30]."),
    (r"greater than expected by chance.{0,160}\bq\s*(?:=|of)\s*0\.125\b",
     "Report an observed/expected ratio of 3.48 with BH q=0.125 [23]."),
    (r"(?:activity\s+5066653|CHEMBL5066653)[^.]{0,100}\b(?:inhibit(?:s|ed|ion)|inhibitory)\b",
     "ChEMBL activity 5066653 reports active Potency 501.2 nM; that row does not establish inhibitor direction."),
    (r"\bAID\s*2131\b", "Use the EPA assay namespace AEID 2131, not PubChem AID 2131."),
    (r"\bAID\s*2283374\b[^.!?]{0,120}\bpermethrin\b|\bpermethrin\b[^.!?]{0,120}\bAID\s*2283374\b",
     "AID 2283374 does not contain a permethrin record in the frozen assay table."),
    (r"(?:entire|whole|all|the)\s+AOP(?:-Wiki)?\s+(?:chain|pathway)[^.]{0,70}\b(?:dashed|inferred)\b",
     "Only the chemical-to-AOP class link is inferred; curated AOP event 1353 to AO 402 is database-recorded and solid."),
    (r"\bSTRING\b.{0,25}\b(?:was|is|as)\s+(?:an? )?(?:input|common[- ]node screen source)|(?:full scenario retains|common[- ]node (?:inputs?|sources?) (?:include|were)|screen (?:included|used))[^.!?]{0,90}\bSTRING\b",
     "STRING is a downstream PPI analysis, not an input source for the 46 shared-gene common-node calculation."),
    (r"\b(?:66/66|12/12|7/7)\b.{0,45}\b(?:was|is|defined|formed|used as)\b.{0,28}(?:BH|FDR|multiple[- ]test|correction) (?:family|universe|denominator|correction universe)|denominators are the within-contrast universes for the GEO",
     claim_checks.Critical("GEO set coverage denominators are not the contrast-wide BH family (20,848 or 16,333 genes).")),
    (r"\b8\s*(?:of|/)\s*(?:the )?133\b|\b8 shared genes among the 133-gene pair background|\b8\s+hits?\s+(?:among|of)\s+218\s+(?:tests?|genes?)\b",
     "KEGG has 8 hits among 46 selected genes from a 133-gene background; 218 is the number of pathways tested."),
    (r"(?:p\s*=\s*0\.0001984|q\s*=\s*0\.125)[^.!?]{0,100}\b(?:significant|surviv(?:es|ed)|greater than expected by chance)\b|\b(?:significant|surviv(?:es|ed)|greater than expected by chance)\b[^.!?]{0,100}(?:p\s*=\s*0\.0001984|q\s*=\s*0\.125)",
     "The inventory signal has BH q=0.125 across 630 pairs and does not pass a 0.05 FDR threshold."),
    (r"\b1\.50\b[^.!?]{0,90}\b(?:per|for)\s+(?:a\s+)?tenfold increase in\s+(?:hyperactivity|impulsivity|symptoms?)",
     "The 1.50 count ratio is per tenfold increase in urinary 3-PBA concentration, not per tenfold increase in symptoms."),
    (r"\binventory\b[^.!?]{0,100}\b(?:adverse[- ]event|symptom)\s+rates?\b|\b(?:adverse[- ]event|symptom)\s+rates?\b[^.!?]{0,100}\binventory\b",
     "The ingredient inventory measures product co-occurrence, not adverse-event rates."),
    (r"\bCDC\b[^.!?]{0,140}\bdoes not identify (?:the )?pair\b|\bdoes not identify (?:the )?pair\b[^.!?]{0,140}\bCDC\b",
     "The CDC report explicitly identifies pyrethrins/PBO exposure reports; it lacks an exposed-population incidence denominator."),
    (r"\bPBO\s*(?:\+|and|with|–|-)\s*prallethrin\b[^.!?]{0,130}\bpyrethrins\b[^.!?]{0,50}\b(?:CTD|CYP3A4|mRNA)\b|\bpyrethrins\b[^.!?]{0,50}\b(?:CTD|CYP3A4|mRNA)\b[^.!?]{0,130}\bPBO\s*(?:\+|and|with|–|-)\s*prallethrin\b",
     "Do not use pyrethrins-specific CTD evidence as evidence for the PBO + prallethrin molecular lead."),
)


def block_errors(text: str) -> list[str]:
    errors = [*citation_errors(text), *claim_checks.errors(text)]
    for sentence in _sentences(text.replace("−", "-")):
        if re.search(r"\b(?:503|140) headache (?:events|reports|cases)\b",sentence,re.I) and (
                "[16]" in sentence or re.search(r"bed[- ]?net|deltamethrin|Ilombe",sentence,re.I)):
            errors.append("Use [16] for 3 headache entries among 503 adverse-event entries and 0 among 140. Both totals include all event types.")
        if (re.search(r"\bclinical (?:records|studies|reports|cohorts) (?:lacked|did not (?:record|measure|assess)) (?:joint|combined) exposure\b",sentence,re.I)
                and not re.search(r"\[(?:2|10|16|17|20|21)\]",sentence)):
            errors.append("Specify the named pair and clinical endpoint. Cite the relevant clinical study in this sentence or omit the generalization.")
        for pattern, message in FACT_RULES:
            match = re.search(pattern, sentence, re.I)
            if not match:
                continue
            clause=sentence[max(0,match.start()-32):match.end()]
            if re.search(r"\b(?:not|never|neither|without|no evidence of|cannot|fails? to|doesn.t)\b.{0,27}\b(?:significant|inhibit\w*|adverse[- ]event rates?|dashed|inferred|screen source|permethrin|surviv\w*)\b",clause,re.I):
                continue
            if not _negated(sentence[:match.start()]):
                errors.append(message)
    return list(dict.fromkeys(errors))


def advice(text: str) -> list[str]:
    """Return non-blocking clarity advice, kept out of the release gate."""
    result: list[str] = claim_checks.citation_context_advice(text)
    sentences = _sentences(text)
    negatives = sum(bool(re.search(r"\b(?:not|cannot|does not|did not|do not)\b", s, re.I)) for s in sentences)
    if negatives >= 3:
        result.append("Consolidate repeated limitation sentences and lead with the observed estimate or result.")
    vague = sorted(set(re.findall(r"\b(?:signal|evidence space|visibility|bridge|footprint)\b", text, re.I)))
    if vague:
        result.append("Replace ambiguous terms with a named measurement or analysis: " + ", ".join(vague))
    if re.search(r"\b(?:positive set|positive (?:contrast-wide )?(?:BH )?discoveries|permethrin was not confirmed)\b",text,re.I):
        result.append("Name the measured endpoint, retained nodes or genes passing contrast-wide BH.")
    if re.search(r"navy.{0,30}(?:and|,)\s*(?:calculated|computed) (?:intersections|overlaps)",text,re.I) and not re.search("teal",text,re.I):
        result.append("The network uses navy for records, teal for computed overlaps and orange dashes for hypotheses.")
    for sentence in sentences:
        if "[26]" not in sentence and re.search(
                r"\b(?:28 (?:pairs )?(?:are |were )?unevaluable|20 of 48 eligible|same 12 (?:evaluable )?pairs)\b",sentence,re.I):
            result.append("Check [26] for the mapping denominator or fixed cohort. Inventory [23] and assay IDs [28] answer different questions.")
        if "[16]" in sentence and re.search(r"clinical records do not identify a named mixture",sentence,re.I):
            result.append("Specify the candidate pair. Study [16] identifies a different combination of deltamethrin and PBO.")
        if re.search(r"\bCTD denotes a chemical.gene annotation",sentence,re.I):
            result.append("Expand CTD as Comparative Toxicogenomics Database and name its record type separately.")
    return result


def context_errors(heading: str, texts: list[str]) -> list[str]:
    """Check placement errors that require the section heading as context."""
    if not re.search(r"\b(?:molecular|lead assay|common[- ]node)\b", heading, re.I):
        return []
    result = []
    for text in texts:
        if (re.search(r"\bChEMBL (?:activity )?5066653\b", text, re.I)
                and re.search(r"\bpyrethrins\b.{0,55}\b(?:CTD|CYP3A4|mRNA)\b", text, re.I)
                and not re.search(r"\b(?:surveillance|separate comparator|different pair)\b", text, re.I)):
            result.append("Move pyrethrins-specific CTD evidence to the PBO + pyrethrins surveillance section; it is not prallethrin evidence.")
    return list(dict.fromkeys(result))
