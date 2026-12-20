"""Week 14 comparison of decisions, scoped to the relevant statements.

These are local evidence cues, not a semantic-equivalence score. Only the two
existing priorities and the scope of human joint effects are release criteria.
"""
import re

from closing_sections import plan_decision
from science08 import sentences


def _pair(a, b):
    join = r"\s*(?:(?:combined|paired|together|in combination)\s+with|plus|with|and|[+&/–—-])\s*"
    return re.compile(rf"\b(?:{a}{join}{b}|{b}{join}{a})\b", re.I)


LEAD = _pair("pbo", "prallethrin")
WATCH = _pair("pbo", "pyrethrins?")
ALTERNATIVE = _pair("permethrin", "prallethrin")
NEXT_PAIR = re.compile(r"(?:,|\band)\s+(?=" +
                    LEAD.pattern + "|" + WATCH.pattern + "|" + ALTERNATIVE.pattern + ")", re.I)
RANK = r"\b(?:lead(?:s|er|ing)?|led|first|top|highest|ranks? (?:1|first)|ranked (?:1|first))\b"
MOLECULAR = RANK + r"|molecular|mechanis|network|common[- ]node|follow[- ]?up|further (?:study|testing)|nominat|prioriti[sz]|select"
SURVEILLANCE = r"surveill|monitor|sentinel|watch|track|vigilance|case finding|exposure follow[- ]?up"


def normalize(text):
    text = re.sub(r"\bpiperonyl[- ]butoxide\b(?:\s*\(PBO\))?", "PBO", text, flags=re.I)
    return re.sub(r"\bnot only\s+", "", text, flags=re.I)


def _has(text, pattern):
    return bool(re.search(pattern, text, re.I))


def _joint_exclusion(s):
    return (_has(s, r"\bEPA\b") and _has(s, r"\bPubChem\b")
            and _has(s, r"remov|exclu|drop|omit|without|withdr|delet|withheld|withholding")
            and not _has(s, r"\b(?:either|alone|separately|individually|one at a time)\b"))


def _unresolved(s):
    if not _has(s, r"synerg|joint effect|(?:joint|combined|mixture|interactive|co.exposure) "
                   r"(?:human |health |toxic )?(?:response|risk|toxicity|effect|interaction)|"
                   r"(?:effects?|toxicity|risks?) of (?:the |this |either )?(?:mixture|combination|co.exposure)|"
                   r"interaction (?:type|in humans)|human interaction|bliss"):
        return False
    if _has(s, r"\b(?:not|no longer|never) (?:un\w+|an? open|inconclusive)"):
        return False
    return _has(s, r"un(?:resolved|proven|certain|tested|determined|confirmed|known|clear|established|verified|classified|assigned|measured)"
                   r"|hypothes|open (?:research )?question|inconclusive|cannot|not yet|yet to be|remains? to be|insufficient evidence"
                   r"|no (?:direct |joint |human )?(?:evidence|test|measurement|proof|inference|matched)"
                   r"|not .{0,30}(?:establish|demonstrat|prov|measur|confirm|test|show|infer|assess|observ|estim|classif)"
                   r"|remain.{0,24}(?:test|establish|confirm|investigat)|(?:need|require|await|warrant).{0,45}(?:test|study|research|investigat|confirm|validat)")


def signals(text):
    """Do not let an unrelated name, caveat or reflection fill a missing role."""
    lines = sentences(normalize(text))
    clauses = []
    for s in lines:
        for part in re.split(r";|\b(?:whereas|while|but)\b", s, flags=re.I):
            if LEAD.search(part) and WATCH.search(part):
                clauses.extend(NEXT_PAIR.split(part))
            else:
                clauses.append(part)

    def supports(part, pair, purpose):
        part = re.split(r",\s+not\b", part, maxsplit=1, flags=re.I)[0]
        if pair is LEAD and _has(part, SURVEILLANCE) and not _has(
                part, r"molecular|mechanis|network|common[- ]node"):
            return False
        return (bool(pair.search(part)) and _has(part, purpose) and
                not _has(part, r"\b(?:reject\w*|deprioriti\w*|no longer|(?:not|never) "
                               r"(?:(?:the|our|a|be|as|for) )?(?:select|rank|priorit|lead|first|molecular|surveill|monitor))"))

    return {
        "molecular": any(supports(c, LEAD, MOLECULAR) for c in clauses),
        "surveillance": any(supports(c, WATCH, SURVEILLANCE) for c in clauses),
        "joint_scope": any(_unresolved(s) for s in lines),
        "common_nodes": any(_has(s,r"(?:common|shared)[- ](?:node|gene|Entrez)|\d+ nodes") for s in lines),
        "joint_exclusion": any(
            supports(s, ALTERNATIVE, RANK + r"|countercandidate|counterexample|favor|overtak|replac")
            and (_joint_exclusion(s) or (i and _joint_exclusion(lines[i-1])))
            for i,s in enumerate(lines)),
        "conditional_metabolism": any(_has(s,r"CYP3A4") and _has(s,r"clearance|metabol|exposure")
                                      and _has(s,r"\bif\b|could|may|might|hypothes|conditional") for s in lines),
        "neural_inference": any(_has(s,r"sodium[- ]channel|neural|neuronal|AOP 442") and
                                _has(s,r"hypothes|analog|class.level|could|infer|possible|plausib|warrant") for s in lines),
    }


def comparison(plan, sections):
    idx = plan_decision(plan, sections)
    closing = sections[idx] if idx is not None else []
    start = signals("\n".join(plan.get("overview", [])))
    opening = {k:start[k] for k in ("molecular","surveillance")}
    end = signals("\n".join(b[1] for b in closing if b[0] == "P"))
    missing = ["opening."+k for k,v in opening.items() if not v]
    missing.extend(k for k,v in end.items() if not v)
    return {"opening":opening, "closing":end, "check_in_context":missing,
            "note":"Local cues only. Review the direction and supporting evidence, not exact wording."}


def reversed_ranking(clause):
    """Flag explicit transpositions, not discussion of a sensitivity test."""
    s = normalize(clause)
    if _has(s, r"\b(?:not|never|neither|no longer|if|could|might|whether|versus|from|before|prior to|until)\b"):
        return False
    first = r"\s+(?:(?:still|also|again|now|the|is|was|remains?|ranks?|ranked|placed)\s+)*(?:first|leads?|led|tops?|ranked 1)\b"
    if _joint_exclusion(s) and not ALTERNATIVE.search(s):
        return bool(re.search(LEAD.pattern + first,s,re.I))
    if _has(s, r"\b(?:full|all[- ]source|overall)\b") and not _has(
            s, r"reduced|without|exclu|remov|omit|drop|withdraw|sensitivity|assay|filter"):
        return bool(re.search(ALTERNATIVE.pattern + first,s,re.I))
    return False
