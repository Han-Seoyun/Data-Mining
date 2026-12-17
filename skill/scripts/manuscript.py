"""Translate the verified Solar plan and content blocks into layout events."""
import json,re
from compose import charts as compose_charts,tables,verify,read,source_registry,validate_citations
from refine import collect


def display_caption(caption,key):
    """Replace any author-supplied locator with one canonical renderer locator."""
    caption=re.sub(
        r"\s*(?:\(\s*experiment/display_sources\.csv(?:\s*[·:]\s*[^)]*)?\s*\)"
        r"|experiment/display_sources\.csv\s*[·:]\s*[A-Za-z0-9_-]+)",
        "",caption,flags=re.I).rstrip()
    return caption+f"  (experiment/display_sources.csv · {key})"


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

def blocks(plan,sections,*,preview=False):
    lines=[('TITLE',plan['title']),('SHORT',plan['short'])]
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
    sources=source_registry()
    for line in lines:
        if preview:continue
        if any(re.search('[가-힣]',s) for s in line):raise ValueError('Untranslated display or text')
        if re.search(r'\[L\d+\]',line[-1],re.I):raise ValueError('Internal literature key is not a source citation')
        validate_citations(line[-1])
    used={int(n) for line in lines for n in re.findall(r'\[(\d+)\]',line[-1])}
    if not used and not preview:raise ValueError('Missing source citations')
    lines.append(('H','References'))
    for number in sorted(used):
        if preview and number not in sources:continue
        source=sources[number]
        lines.append(('REF',f"[{number}]  {source['id']}   ·   {source['label']}"))
    return connected_events(lines)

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
    from evidence_gate import review_manuscript
    review_manuscript(job,plan,sections)
    output=blocks(plan,sections)
    (job/'provenance.json').write_text(json.dumps(logs,indent=2),encoding='utf8')
    return output
