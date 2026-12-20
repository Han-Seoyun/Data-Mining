"""Read-only review signals. Never rewrite Solar text or impose a length quota."""
from pathlib import Path
from collections import Counter
from docx import Document
import generation_record
from closing_sections import decision_index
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

def scope_advice(text):
    """Review only. Do not route these strings through flags() or a model retry."""
    checks = (
        (r"\bAOP(?:-Wiki)?\s+(?:supplies|contains|provides|lists|has)\s+442\s+event",
         "Check 7 event rows for pathway ID 442 in db_questions.csv."),
        (r"\brat dose[- ]additivity for permethrin\s+(?:plus|\+|and)\s+prallethrin\b",
         "Check Wolansky's 11-agent mixture. Prallethrin was absent."),
        (r"(?<!among )(?<!of )(?<!from )\b20 evaluable pairs are (?:shown|plotted|displayed)\b",
         "Check priority_ranks. Three examples are displayed from the larger ranking cohorts."),
        (r"\b(?:remain|are|were) primary because (?:their )?q[- ]values? (?:exceed|are above)",
         "Check the preselected pathway background. The q value describes the result."),
        (r"\b(?:28|twenty-eight) unevaluable pairs,? including (?:two|2) (?:measured )?zero",
         "Check the denominator. The two measured zeros are among the 20 evaluable pairs."),
        (r"\bpsychiatric causation remains? unresolved because [^.]{0,120}fractional responses",
         "Separate missing Bliss inputs from missing exposure data in disease comparisons."),
    )
    return [message for pattern, message in checks if re.search(pattern, text, re.I)]


def review_text(text):
    """Return actionable factual/terminology/style signals without rewriting text."""
    sentences=[s for s in re.split(r'(?<=[.!?])\s+(?=[A-Z])',text.strip()) if s]
    vague=sorted({match.lower() for match in VAGUE.findall(text)})
    negative=sum(bool(NEG.search(sentence)) for sentence in sentences)
    repeated=sorted(set(re.findall(r"\b([a-zA-Z]{3,})\s+\1\b",text,re.I)))
    return dict(factual_flags=flags(text),ambiguous_terms=vague,duplicate_words=repeated,
                multiple_negative_sentences=negative>1,
                negative_ending=bool(sentences and NEG.search(sentences[-1])))

def _stable_citation_map(doc, registry):
    """Recover visible-to-stable citation IDs from rendered references.

    The DOCX uses first-citation-order numbers for readers, while the science
    checks deliberately retain stable IDs. The registered source identifier
    embedded in every reference entry is the lossless bridge between them.
    """
    by_id={source["id"]: stable for stable,source in registry.items()}
    visible_to_stable={}
    for paragraph in doc.paragraphs:
        match=re.match(r"^\[(\d+)\]\s+(.+?)\s+·\s+",paragraph.text.strip())
        if not match:
            continue
        source_id=match[2].strip()
        stable=by_id.get(source_id)
        if stable is not None:
            visible_to_stable[int(match[1])]=stable
    return visible_to_stable

def _restore_stable_citations(text, visible_to_stable):
    """Translate display citations back to validation IDs without changing text."""
    return re.sub(
        r"\[(\d+)\]",
        lambda match:f"[{visible_to_stable.get(int(match[1]),int(match[1]))}]",
        text,
    )

def visual_advice(body, headings, captions):
    """Locate possible read-backs using paragraph positions, without changing release status."""
    from science08 import sentences
    # Exclude bibliographic markers and alphanumeric IDs. Retain measured zeros
    # in a series and distinguish signed estimates from their magnitudes.
    number = re.compile(r"(?<![\w.])[-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:/\d+)?(?!\w)")
    identifier = re.compile(r"\b(?:(?:CID|AID|AEID|KE|AOP|PMID|Entrez(?: Gene)?|activity)\s+"
                            r"(?:ID\s+)?|R-HSA-)\d+\b",re.I)
    numeric_lists, repeats, previous, dense = {}, [], {}, {}
    boundaries = {int(pos):title for pos,title in headings.items()}
    boundaries.update({pos:key for key,pos in captions.items()})
    opening = next(iter(headings.values()), "").strip().casefold()=="summary"
    location = "opening"
    marks = iter(sorted(boundaries.items()))
    marker = next(marks,None)
    for pos, _, text in body:
        while marker and marker[0] < pos:
            location = marker[1]
            marker = next(marks,None)
        # A sequence of short sentences can still read the entire chart back.
        # These counts inform the human review only. No retry or deletion.
        if location in captions:
            clean = identifier.sub("", re.sub(r"\[\d+\]", "", text))
            clean = re.sub(r"\b(?:3-PBA|PHQ-9|log2|95%|log₂)\b", "", clean, flags=re.I)
            words, values = len(clean.split()), len(number.findall(clean))
            if values >= 8 or (words > 90 and values >= 4):
                dense.setdefault(location, []).append(dict(paragraph=pos, words=words, values=values))
        for sentence in sentences(text):
            plain = identifier.sub("",re.sub(r"\[\d+\]", "", sentence))
            values = [v.replace(",","").replace("−","-") for v in number.findall(plain)]
            if len(values)>=4:
                locations = numeric_lists.setdefault(location,[])
                if pos not in locations:
                    locations.append(pos)
            shared = set(values) - {"0.05","95"}
            if len(shared)<3:
                continue
            for source in re.findall(r"\[(\d+)\]", sentence):
                for earlier, old in previous.get(source,[]):
                    if earlier!=pos and len(shared & old)>=3 and [earlier,pos] not in repeats:
                        repeats.append([earlier,pos])
                previous.setdefault(source,[]).append((pos,shared))
    return dict(summary_heading=opening,numeric_lists=numeric_lists,dense_interpretations=dense,
                repeated_result_locations=repeats)


def audit(path):
    from evidence_gate import block_errors, advice
    from science08 import sentences as split_sentences
    from compose import COMPANION_CAPTIONS, COMPARISON_CAPTIONS
    from manuscript import display_key
    doc=Document(path)
    from compose import source_registry
    visible_to_stable=_stable_citation_map(doc,source_registry())
    body=[]
    issues=[]
    captions={}
    label_words={}
    headings={}
    section='opening'
    display_keys=[]
    caption_identifiers=[]
    caption_positions={}
    short_runs=[]
    for i,p in enumerate(doc.paragraphs):
        text=p.text.strip()
        if not text:continue
        if p.style.name==generation_record.STYLE and generation_record.allowed(("RECORD",text)):
            continue
        if text.casefold().rstrip(':') in ('references','bibliography'):
            break
        if p.style.name.startswith('Heading'):
            section=str(i)
            headings[section]=text
        if p.style.name=='Caption':
            captions[str(i)]=len(text.split())
            visible=text.partition("(Source: experiment/")[0].partition("(experiment/display_sources.csv")[0]
            label=re.sub(r"^(?:Figure|Table)\s+\d+\.\s*|\[\d+\]", "", visible).strip()
            label_words[str(i)]=len(label.rstrip(".").split())
            if re.search(r"\b(?:FIG|TABLE)\s+[a-z][a-z0-9_]*_|\b(?:priority|analysis|clinical|assay|db)_\w+",visible):
                caption_identifiers.append(i)
            key=display_key(text)
            if key:
                caption_positions[key]=i
                display_keys.append(key)
        validation_text=_restore_stable_citations(text,visible_to_stable)
        hits=flags(validation_text)+block_errors(validation_text)+scope_advice(validation_text)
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
                validation_text=_restore_stable_citations(cell.text,visible_to_stable)
                if flags(validation_text):issues.append(['Table '+str(n),flags(validation_text)])
    words=Counter()
    ends=[]
    repeated=[]
    style=[]
    for i,section,t in body:
        words[section]+=len(t.split())
        sentences=split_sentences(t)
        if NEG.search(sentences[-1]):ends.append(i)
        if sum(bool(NEG.search(s)) for s in sentences)>1:repeated.append(i)
        validation_text=_restore_stable_citations(t,visible_to_stable)
        review=review_text(validation_text)
        review['science_advice']=advice(validation_text)
        if review['duplicate_words'] or review['ambiguous_terms'] or review['multiple_negative_sentences'] or review['science_advice']:
            style.append([i,review])
    text=' '.join(t for _,_,t in body)
    counts=lambda expr:dict(Counter(x.lower() for x in expr.findall(text)))
    product=[t for _,_,t in body if re.search(r"0\.0273\b",t)]
    interpretation=any(re.search(
        r"(?:includ|cross|span|cover)\w*\s+(?:zero|0\b)|uncertain (?:direction|sign)|(?:direction|sign) (?:remains|is) uncertain",
        t,re.I) for t in product)
    decision = decision_index(list(headings.values()))
    decision_id = list(headings)[decision] if decision is not None else None
    closing = [i for i, sec, _ in body if sec == decision_id]
    repeated_close = {}
    long_sentences, stacked_questions = [], []
    for i, sec, paragraph in body:
        sentences = split_sentences(paragraph)
        if any(len(sentence.split()) > 30 for sentence in sentences):
            long_sentences.append(i)
        if len(re.findall(r'\bwhy\b', paragraph, re.I)) > 1:
            stacked_questions.append(i)
        if i in closing:
            for sentence in sentences:
                normalized = re.sub(r'\[\d+\]|\W+', '', sentence.casefold())
                if len(normalized) > 25:
                    repeated_close.setdefault(normalized, []).append(i)
    # Flag a possible transcription of display rows, not a scientific error.
    # Count distinct matched effect estimates in the paragraphs next to the table.
    numeric_echo=[]
    for key,patterns in {
            "clinical_context":(r"\b1\.50\b",r"\b2\.42\b",r"\b2\.55\b",r"\b503\b",r"\b94\b",r"\b35\b"),
            "assay_comparison":(r"\b31 genes\b",r"\b14 terms\b",r"\b21 genes\b",r"\b8 terms\b",r"\b45 nodes\b",r"\b29 nodes\b")
    }.items():
        start=caption_positions.get(key)
        if start is None:continue
        stop=min((i for i in [*caption_positions.values(), *map(int,headings)] if i>start),default=start+7)
        excerpt=" ".join(t for i,_,t in body if start<i<stop)
        excerpt=re.sub(r"\[\d+\]","",excerpt)
        if sum(bool(re.search(p,excerpt,re.I)) for p in patterns)>=4:
            numeric_echo.append(key)
    # Style advice is local only. A long caption must never drop sources or cause a model retry.
    prose={i:t for i,_,t in body}
    takeaways={key:len(re.sub(r"\[\d+\]", "", prose[i+1]).split())
               for key,i in caption_positions.items() if i+1 in prose}
    flow=dict(caption_phrase_words=label_words,
              long_caption_labels=[i for i,n in label_words.items() if n>8],
              long_takeaways=[key for key,n in takeaways.items() if n>55],
              internal_keys_in_captions=caption_identifiers,possible_table_repetition=numeric_echo,
              comparison_tables_absent=sorted(set(COMPARISON_CAPTIONS)-set(display_keys)),
              repeated_closing_sentences=[ids for ids in repeated_close.values() if len(ids)>1],
              longer_sentences=long_sentences,stacked_questions=stacked_questions,
              single_sentence_paragraphs=sum(map(len,short_runs)),
              consecutive_single_sentence_runs=[r for r in short_runs if len(r)>=3],
              displayed=display_keys,companion_figures_absent=sorted(set(COMPANION_CAPTIONS)-set(display_keys)),
              check_product_interval_interpretation=bool(product) and not interpretation)
    flow.update(visual_advice(body, headings, caption_positions))
    return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),body_words=sum(words.values()),
        paragraphs=len(body),words_by_heading_index=dict(words),headings=headings,caption_words=captions,
        negative_markers=counts(NEG),forms=counts(FORMS),terms_to_clarify=counts(VAGUE),
        possible_negative_endings=ends,multiple_negative_sentences=repeated,review_locations=issues,
        style_locations=style,paragraph_and_display_advice=flow,advisory_findings=issues,release_blockers=[],
        note='Zero-based paragraph indices. Markers are review prompts, not errors or automatic deletion rules.')

if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1])),indent=2,ensure_ascii=False))
