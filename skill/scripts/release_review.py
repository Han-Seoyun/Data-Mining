"""Small approval surface for independent reports. Detailed diagnostics are advisory."""
import json
import re
from pathlib import Path

import claim_checks
import interaction_rules
from closing_sections import plan_decision
import compose
import evidence_gate as gate
import science08


def _has(text, pattern):
    return re.search(pattern, text, re.I) is not None


def decision_targets(plan, sections):
    """Look for the two roles across the closing discussion, without citation syntax."""
    prose = [(i, j, b[1]) for i, items in enumerate(sections)
             for j, b in enumerate(items) if b[0] == "P"]
    if not prose:
        return {"fact.decision": ["Provide the two follow-up priorities and the scope of the evidence."]}
    closing = plan_decision(plan, sections)
    if not any(i == closing for i, _, _ in prose):
        return {"fact.decision": ["Supply the scientific decision under Conclusion before the improvements section."]}
    paragraphs = [(f"s{i}.b{j}", text) for i,j,text in prose if i == closing]
    text = " ".join(t for _,t in paragraphs)
    issues = {}

    def request(topic, message):
        key = next((key for key,t in reversed(paragraphs) if _has(t,topic)),paragraphs[-1][0])
        issues.setdefault(key,[]).append(message)

    # Do not enforce a prescribed order, sentence boundary, exact ranking phrase,
    # a separate limitation paragraph, or the location of a counterexample.
    pbo = _has(text,r"\bpbo\b|piperonyl[- ]butoxide")
    if not (pbo and _has(text,r"\bprallethrin\b") and
            _has(text,r"prioriti|lead|first|top|select|rank|follow[- ]?up|molecular|network|mechanis|nominat|further (?:study|testing)")):
        request(r"(?:\bpbo\b|piperonyl butoxide).{0,24}\bprallethrin\b","Identify PBO + prallethrin as the molecular follow-up priority [26].")
    if not (pbo and _has(text,r"\bpyrethrins?\b") and
            _has(text,r"surveill|monitor|sentinel|watch|track|vigilance|case finding|exposure follow[- ]?up")):
        request(r"\bpyrethrins?\b","Identify PBO + pyrethrins as the surveillance priority [23] [2].")
    if not _has(text,r"un(?:resolved|proven|certain|tested|determined|confirmed|known|clear|established|verified)|"
                     r"hypothes|open question|inconclusive|cannot|not yet|yet to be|remains? to be|no (?:direct |joint |human )?(?:evidence|test|measurement|proof|inference)|"
                     r"not .{0,30}(?:establish|demonstrat|prov|measur|confirm|test|show|infer|assess|observ)|"
                     r"remain.{0,24}(?:test|establish|confirm|investigat)|(?:need|require|await|warrant).{0,45}(?:test|study|research|investigat|confirm|validat)"):
        request(r"synerg|human (?:joint|combined|mixture)|joint effect",
                "Keep human mixture synergy unresolved. The analysis prioritizes follow-up.")
    return issues


def contradictions(text):
    """Conservative findings only. Never promote a missing citation or wording hint."""
    messages=[]
    for line in science08.sentences(text):
        messages.extend(interaction_rules.contradictions(line))
        normalized=re.sub(r"\bpiperonyl[- ]butoxide\b","PBO",line,flags=re.I)
        normalized=re.sub(r"\bplus\b","+",normalized,flags=re.I)
        # Never associate a number with a different pair across a direct contrast.
        for clause in re.split(r";|\b(?:whereas|while|but)\b|(?:,|\band)\s+(?=PBO\s*(?:\+|with|and))",normalized,flags=re.I):
            for finding in gate.block_errors(clause):
                if isinstance(finding,claim_checks.Critical):
                    messages.append(str(finding))
            if _has(clause,r"\b(?:not|never|neither|unproven|unconfirmed|unresolved|cannot)\b"):
                continue
            if _has(clause,r"\b(?:human|clinical) (?:synerg\w*|(?:joint|mixture|combined) effects?) "
                           r"(?:(?:is|are|was|were|has been|have been) )?(?:clearly )?(?:established|confirmed|proven|demonstrated)\b"):
                messages.append("Human synergy remains unresolved. Remove the claim of confirmed human effects.")
            # A rounded estimate is legitimate. Only compare a specifically
            # identified survey model, at the precision the author reported.
            if _has(clause,r"\b(?:NHANES|3-PBA|TCPy|product model|detected model)\b"):
                # A modifier beta (sex, age, education) and a main effect are
                # distinct from the two-biomarker product coefficient.
                estimate=re.search(
                    r"(?:interaction (?:coefficient|estimate)|product (?:term|coefficient)|"
                    r"(?:3-PBA\s*[×x*]\s*TCPy|TCPy\s*[×x*]\s*3-PBA)(?=\s+(?:β|beta)))"
                    r"\s*(?:(?:was|is|of|=|β|beta)\s*){0,3}([+−-]?\d+\.\d+)",clause,re.I)
                modifier = _has(clause, r"\b(?:modifier|heterogeneity|three[- ]way|female|male|education|per decade|age group)\b")
                if estimate and not modifier:
                    value=estimate[1].replace("−","-")
                    expected=0.05933793 if _has(clause,r"\b(?:detected|sensitivity|1,?448)\b") else 0.02726827
                    tolerance=0.5*10**(-len(value.partition(".")[2]))+0.00031
                    if abs(float(value)-expected)>tolerance:
                        messages.append(gate.CHECK_MESSAGES[3])
            lead=r"\bpbo\s*(?:\+|and|with|[-–/])\s*prallethrin\b"
            watch=r"\bpbo\s*(?:\+|and|with|[-–/])\s*pyrethrins\b"
            if _has(clause,lead) and not _has(clause,r"\b(?:pyrethrins|permethrin)\b"):
                if _has(clause,lead+r".{0,32}\b(?:the |our )?(?:primary |first |sole )?surveillance (?:priority|lead|choice)\b"):
                    messages.append("PBO + pyrethrins is the surveillance priority [23] [2].")
                if (_has(clause,r"\b(?:full|all[- ]source|expanded|overall)\b") and
                    not _has(clause,r"without|exclud|omit|remov|filter|assay|reduc|versus|declin|from |compar") and
                    _has(clause,r"\b(?:(?!65\b)\d+ (?:common |shared |total )?nodes|(?!46\b)\d+ shared (?:Entrez )?genes)\b")):
                    messages.append("Full screen for PBO + prallethrin: 46 shared genes and 19 terms, 65 nodes [26].")
            if (_has(clause,watch) and not _has(clause,r"\bprallethrin\b") and
                _has(clause,watch+r".{0,35}\b(?:molecular (?:priority|lead)|(?:leads?|led|tops?) the (?:full |expanded )?(?:molecular|common-node|network) (?:analysis|screen|ranking))\b")):
                messages.append("The full molecular follow-up priority is PBO + prallethrin [26].")
    return list(dict.fromkeys(messages))


def targets(plan, sections, *, sectioned=False):
    """The same addresses drive both approval and the optional Solar patch."""
    from partial import fields, REQUIRED
    from pair_context import issues as pair_issues
    result=decision_targets(plan,sections)
    for address, message in pair_issues(sections):
        result.setdefault(address,[]).append(message)
    for address,text in fields(plan,sections):
        for message in contradictions(text):
            result.setdefault(address,[]).append(message)
    present={(b[0],b[1]) for items in sections for b in items if b[0] in ("FIG","TABLE")}
    # Older section-by-section jobs used the registered sensitivity table
    # instead of the current paired ranking and human panels.
    legacy=sectioned and ("TABLE","node_sensitivity") in present and ("FIG","priority_ranks") not in present
    for key,kind in REQUIRED.items():
        if legacy and key in ("priority_ranks","priority_human"):
            continue
        if (kind,key) not in present:
            citations=" ".join(f"[{n}]" for n in compose.REQUIRED_CAPTIONS[key])
            result["add."+key]=[f"{kind} {key} with caption citing {citations} and an interpretation."]
    return result


def review(folder,plan,sections,*,sectioned=False):
    """Record detailed advice without allowing it to expand the patch or veto output."""
    from partial import diagnostics
    from week14 import selected_links
    required=targets(plan,sections,sectioned=sectioned)
    if folder is not None:
        selected_links(folder,sections)
        try:
            extra=diagnostics(plan,sections)
            notes={k:[m for m in msgs if m not in required.get(k,())] for k,msgs in extra.items()}
            notes={k:v for k,v in notes.items() if v}
        except (ValueError,TypeError,KeyError,IndexError,OSError,RuntimeError) as exc:
            notes={"diagnostics":[type(exc).__name__]}
        proof=dict(profile="core",status="needs_correction" if required else "passed_rules",
                   checks=["decision","critical_claims","required_displays"],
                   corrections=required,advice=notes)
        (Path(folder)/"evidence-review.json").write_text(json.dumps(proof,indent=2),encoding="utf8")
    if required:
        def label(addr):
            m=re.fullmatch(r"s(\d+)\.b\d+",addr)
            return f"section-{int(m[1])+1} {addr}" if m else addr
        raise ValueError("Core review: "+json.dumps({label(k):v for k,v in required.items()},ensure_ascii=False))
