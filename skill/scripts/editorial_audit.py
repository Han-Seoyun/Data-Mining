"""Read-only review signals. Never rewrite Solar text or impose a length quota."""
from pathlib import Path
from collections import Counter
from docx import Document
import hashlib, json, re, sys

NEG = re.compile(r'\b(?:cannot|not|no|never|neither|nor|without|lack(?:s|ed|ing)?|absent|unable)\b',re.I)
FORMS = re.compile(r'\b(?:cannot|(?:does|do|did|is|are|was|were|has|have|can|could|would) not|only|merely)\b',re.I)
VAGUE = re.compile(r'\b(?:visibility|assembly|evidence space|product space|genic advantage|molecular.parallelism profile|outcome space|evidence.dependent hypotheses|curated genetic parallelism|human.relevance footprint|bridge|signal|coverage|curated)\b',re.I)
CHECKS = {
    'unresolved_placeholder': r'\[[A-Za-z_][A-Za-z0-9_:-]*\]',
    'wrong_exposure_scale': r'\b1\.50\b[^.!?]{0,50}(?:doubl|two[- ]?fold|2[- ]?fold)|(?:doubling|two[- ]?fold|2[- ]?fold)[^.!?]{0,55}\b1\.50\b',
    'candidate_count': r'\bfour other (?:candidate|finalist)',
    'inconsistent_abstract': r'\b22\s*(?:/|of)\s*59.{0,30}39\.3\s*%',
    'wrong_author': r'Wester.{0,45}(?:2009|20019907)|Horton.{0,40}18022748',
    'unmapped_reference': r'\[L\d+\]',
    'disease_ids_as_pairs': r'\b(?:two|2) of (?:five|5) (?:candidate )?pairs|(?:five|5) pairs reduced to',
    'wrong_unit': r'\b(?:seven|7) psychiatric.term (?:links|connections)|strict filter.{0,90}no direct psychiatric|(?:shared|direct) CTD (?:disease|psychiatric|mental)[^.]{0,40}(?:zero|none)|(?:zero|no) [^.]{0,30}(?:shared|direct) CTD (?:disease|psychiatric|mental)',
    'excluded_databases': r'(?:(?:removing|excluding|omitting) both|(?:without|after excluding).{0,50}(?:EPA.{0,15}PubChem|PubChem.{0,15}EPA))[^.]{0,100}REV3L',
    'model_or_inference': r'null interaction terms|single.marker.{0,50}interaction intervals|concurrent detection.{0,60}does not|intervals? (?:include|cross) zero.{0,120}(?:no interaction|does not (?:change|modify|interact))',
    'hospital_citation': r'(?:south india|tertiary.hospital|379 single pyrethroid)(?:(?!\[20\]).)*?\[16\]',
    'nr3c1_counts': r'12 to 9 after removing NR3C1',
    'hippocampus_denominator': r'only shared.seven gene testable in hippocampus',
    'ctd_gene_side': r'IL1B, AKT1, and CASP4 for pyrethrins|CYP2B6 reaches autism spectrum disorder (?:through both|in standalone CTD via two)',
    'nominal_genes': r'only nominal association among the shared seven is REV3L',
    'bed_net_arm': r'PBO is absent from the comparison',
    'detected_scale': r'(?:the |a )binary detection model|detected models use a binary detection indicator',
    'brain_region': r'GSE53987.{0,180}temporal cortex',
    'citation_context': r'(?:cohorts?|hospital.{0,30})\s*\[5\]',
    'untranslated': r'[가-힣]',
}

def flags(text):
    from science08 import sentences
    result=[]
    for sentence in sentences(text):
        for key,pattern in CHECKS.items():
            if not re.search(pattern,sentence,re.I):
                continue
            if key=="model_or_inference" and re.search(r"\b(?:not evidence of|cannot (?:establish|exclude)|does not (?:mean|imply|establish|prove))\b.{0,22}\bno interaction",sentence,re.I):
                continue
            if key=="wrong_exposure_scale" and re.search(r"tenfold.{0,60}(?:distinct from|rather than|not (?:a )?)",sentence,re.I):
                continue
            if key=="hospital_citation" and "[16]" in sentence and "[20]" in sentence:
                continue  # clause attribution is checked by evidence_gate
            result.append(key)
    return sorted(set(result))

def review_text(text):
    """Return actionable factual/terminology/style signals without rewriting text."""
    sentences=[s for s in re.split(r'(?<=[.!?])\s+(?=[A-Z])',text.strip()) if s]
    vague=sorted({match.lower() for match in VAGUE.findall(text)})
    negative=sum(bool(NEG.search(sentence)) for sentence in sentences)
    return dict(factual_flags=flags(text),ambiguous_terms=vague,
                multiple_negative_sentences=negative>1,
                negative_ending=bool(sentences and NEG.search(sentences[-1])))

def audit(path):
    from evidence_gate import block_errors, advice
    from science08 import sentences as split_sentences
    from compose import COMPANION_CAPTIONS
    doc=Document(path)
    body=[]
    issues=[]
    captions={}
    headings={}
    section='opening'
    display_keys=[]
    short_runs=[]
    for i,p in enumerate(doc.paragraphs):
        text=p.text.strip()
        if not text:continue
        if text.casefold().rstrip(':') in ('references','bibliography'):
            break
        if p.style.name.startswith('Heading'):
            section=str(i)
            headings[section]=text
        if p.style.name=='Caption':
            captions[str(i)]=len(text.split())
            display_keys.extend(re.findall(r"display_sources\.csv\s*·\s*([\w-]+)",text))
        hits=flags(text)+block_errors(text)
        if hits:issues.append([i,hits])
        if p.style.name=='Normal' and p.runs and p.runs[0].font.size and p.runs[0].font.size.pt==11:
            body.append((i,section,text))
            if len(split_sentences(text))==1:
                if not short_runs or short_runs[-1][-1]!=i-1:
                    short_runs.append([])
                short_runs[-1].append(i)
    for n,table in enumerate(doc.tables,1):
        for row in table.rows:
            for cell in row.cells:
                # Registered tables are cited by their caption.  Cell-local source
                # checks would reject correct tables merely because a citation is
                # placed in the adjacent caption.
                if flags(cell.text):issues.append(['Table '+str(n),flags(cell.text)])
    words=Counter()
    ends=[]
    repeated=[]
    style=[]
    for i,section,t in body:
        words[section]+=len(t.split())
        sentences=split_sentences(t)
        if NEG.search(sentences[-1]):ends.append(i)
        if sum(bool(NEG.search(s)) for s in sentences)>1:repeated.append(i)
        review=review_text(t)
        review['science_advice']=advice(t)
        if review['ambiguous_terms'] or review['multiple_negative_sentences'] or review['science_advice']:
            style.append([i,review])
    text=' '.join(t for _,_,t in body)
    counts=lambda expr:dict(Counter(x.lower() for x in expr.findall(text)))
    product=[t for _,_,t in body if re.search(r"0\.0273\b",t)]
    interpretation=any(re.search(
        r"(?:includ|cross|span|cover)\w*\s+(?:zero|0\b)|uncertain (?:direction|sign)|(?:direction|sign) (?:remains|is) uncertain",
        t,re.I) for t in product)
    flow=dict(single_sentence_paragraphs=sum(map(len,short_runs)),
              consecutive_single_sentence_runs=[r for r in short_runs if len(r)>=3],
              displayed=display_keys,companion_figures_absent=sorted(set(COMPANION_CAPTIONS)-set(display_keys)),
              check_product_interval_interpretation=bool(product) and not interpretation)
    return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),body_words=sum(words.values()),
        paragraphs=len(body),words_by_heading_index=dict(words),headings=headings,caption_words=captions,
        negative_markers=counts(NEG),forms=counts(FORMS),terms_to_clarify=counts(VAGUE),
        possible_negative_endings=ends,multiple_negative_sentences=repeated,review_locations=issues,
        style_locations=style,paragraph_and_display_advice=flow,release_blockers=issues,
        note='Zero-based paragraph indices. Markers are review prompts, not errors or automatic deletion rules.')

if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1])),indent=2,ensure_ascii=False))
