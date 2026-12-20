"""Translate the verified Solar plan and content blocks into layout events."""
import json,re
from functools import lru_cache
from compose import (ROOT, charts as compose_charts, records, tables, verify, read,
                     source_registry, validate_citations)
from refine import collect
from closing_sections import arrange, event_decision


@lru_cache(maxsize=None)
def display_source_path(key):
    """Resolve one compact, repository-relative experiment locator per display."""
    rows=[row for row in records("experiment/display_sources.csv") if row["key"]==key]
    paths=[]
    for row in rows:
        for path in row["evidence_files"].split("; "):
            if path.startswith("experiment/") and path not in paths:
                paths.append(path)
    exact=f"experiment/tables/{key}.csv"
    if exact in paths and (ROOT/exact).is_file():
        return exact
    table=next((path for path in paths
                if path.startswith("experiment/tables/") and (ROOT/path).is_file()),None)
    if table:
        return table
    figure=next((path for path in paths
                 if path.startswith("experiment/figures/") and (ROOT/path).is_file()),None)
    if figure:
        return figure
    return None


def display_key(caption,kind=None):
    """Recover the registered display key from either current or legacy locators."""
    legacy=re.search(r"display_sources\.csv\s*[·:]\s*([A-Za-z0-9_-]+)",caption,re.I)
    if legacy:
        return legacy[1]
    match=re.search(r"\(Source:\s*(experiment/[^)]+)\)\s*$",caption,re.I)
    if not match:
        return None
    path=match[1].strip()
    # A figure and a table can legitimately cite the same result file.
    label=re.match(r"^(Figure|Table)\s+\d+\.",caption.strip(),re.I)
    if label:
        kind="FIG" if label[1].lower()=="figure" else "TABLE"
    keys={row["key"] for row in records("experiment/display_sources.csv")
          if (not kind or row["kind"]==kind) and display_source_path(row["key"])==path}
    return next(iter(keys)) if len(keys)==1 else None


def display_caption(caption,key):
    """Replace any author-supplied locator with one direct experiment file."""
    caption=re.sub(
        r"\s*(?:\(\s*experiment/display_sources\.csv(?:\s*[·:]\s*[^)]*)?\s*\)"
        r"|experiment/display_sources\.csv\s*[·:]\s*[A-Za-z0-9_-]+"
        r"|\(\s*Source:\s*experiment/[^)]*\))",
        "",caption,flags=re.I).rstrip()
    path=display_source_path(key)
    if path is None:
        # Synthetic layout tests may use temporary display keys. Production
        # displays are required to resolve through display_sources.csv.
        return caption+f"  (experiment/display_sources.csv · {key})"
    return caption+f"  (Source: {path})"


def connected_events(events):
    """Only collapse whitespace between demonstrably related single-sentence blocks.

    Leave author's paragraphs and block addresses intact for validation and repair.
    The same layout events drive both DOCX rendering and character verification.
    """
    from science08 import sentences
    result=[]
    previous=None
    for event in events:
        if (event[0]!="P" or not re.search(r"[.!?]\s*$",event[1])
                or len(sentences(event[1]))!=1):
            result.append(event)
            previous=None
            continue
        text=event[1]
        # Analysis-specific citations, excluding the generic DB inventory [24].
        ids=set(re.findall(r"\[(23|2[6-9]|3[0-4])\]",text))
        related=previous is not None and bool(ids & previous)
        # Keep a direct follow-up about the same assay with the observation.
        if previous and "28" in previous and re.match(r"The (?:row|assay) ",text) and not ids:
            related=True
        # Avoid constructing tall unbreakable paragraphs. Never split or trim a block.
        if related and len(result[-1][1])+len(text)<590:
            result[-1]=("P",result[-1][1]+" "+text)
        else:
            result.append(event)
        previous=ids
    return result

# Only use explicit boundaries between analyses, at complete sentences. These
# are layout opportunities, never an instruction to split every P or limit length.
TOPIC_BREAK = re.compile(
    r"(?<=\.) (?=((?:The )?NHANES\b|ClinPGx\b|In the bed-net study\b|"
    r"The RID record\b|In the South India\b|In the Korean\b|Prenatal PBO\b|"
    r"The primary pathway analysis\b|Removing the highest-impact hub\b|"
    r"For the same 12 fixed pairs\b|The seven-gene and legacy 12-gene analyses\b))")


def topic_paragraphs(events):
    """Preserve every word, claim address and citation. Do not split the decision."""
    closing = event_decision(events)
    if closing is None:
        return events
    result=[]
    for i,event in enumerate(events):
        if event[0]!="P" or i>=closing or len(event[1])<900:
            result.append(event)
            continue
        text=event[1]
        start=0
        for boundary in TOPIC_BREAK.finditer(text):
            if text.startswith(boundary[1],start):
                continue
            if boundary.start()-start>=260 and len(text)-boundary.end()>=230:
                result.append(("P",text[start:boundary.start()]))
                start=boundary.end()
        result.append(("P",text[start:]))
    return result


def blocks(plan,sections,*,preview=False,response_model=None):
    from compose import REPORT_TITLE, reference_label
    lines=[('TITLE',REPORT_TITLE),('SHORT',plan['short'])]
    lines.extend(('P',text) for text in plan['overview'])
    emitted=set()
    data=tables()
    figures=compose_charts()
    for spec,items in zip(plan['sections'],sections,strict=True):
        lines.append(('H',spec['heading']))
        for item in items:
            kind=item[0]
            if kind=='P':
                lines.append(tuple(item))
                continue
            _,key,caption=item
            if key in data:
                kind='TABLE'
            elif key in figures:
                kind='FIG'
            elif preview:
                continue
            else:
                raise ValueError('Unknown display: '+key)
            # Static file locator only. Never rewrite the author's interpretation or citations.
            caption=display_caption(caption,key)
            if (kind,key) in emitted:
                # Keep the first registered instance and all surrounding prose.
                continue
            emitted.add((kind,key))
            if kind=='TABLE':
                lines.append(('TABLE',caption))
                lines.extend(('ROW',*row) for row in data[key])
            else:
                lines.append(('FIG',key,caption))
    lines=arrange(lines)
    sources=source_registry()
    def cited_text(line):
        return ' '.join(line[1:]) if line[0]=='ROW' else line[-1]
    for line in lines:
        if preview:continue
        if any(re.search('[가-힣]',s) for s in line):raise ValueError('Untranslated display or text')
        if re.search(r'\[L\d+\]',cited_text(line),re.I):raise ValueError('Internal literature key is not a source citation')
        validate_citations(cited_text(line))
    used={int(n) for line in lines for n in re.findall(r'\[(\d+)\]',cited_text(line))}
    if not used and not preview:raise ValueError('Missing source citations')
    lines.append(('H','References'))
    for number in sorted(used):
        if preview and number not in sources:continue
        source=sources[number]
        lines.append(('REF',f"[{number}]  {source['id']}   ·   {reference_label(number,source)}"))
    import generation_record
    return generation_record.include(topic_paragraphs(connected_events(lines)),response_model)

def assemble(job):
    if not (job/'plan').is_dir():
        import legacy
        return legacy.assemble(job)
    plan=verify(job/'plan','plan')
    logs={'plan':[json.loads(read(job/'plan/audit.json'))]}
    sections=[]
    for index in range(1,len(plan['sections'])+1):
        name=f'section-{index}'
        content,logs[name]=collect(job,name,plan)
        sections.append(content)
    sessions=[entry['session'] for group in logs.values() for entry in group]
    if len(sessions)!=len(set(sessions)):raise ValueError('Reused Solar session')
    from release_review import review
    review(job,plan,sections,sectioned=True)
    import generation_record
    output=blocks(plan,sections,preview=True,response_model=generation_record.model_for(job/"plan"))
    (job/'provenance.json').write_text(json.dumps(logs,indent=2),encoding='utf8')
    return output
