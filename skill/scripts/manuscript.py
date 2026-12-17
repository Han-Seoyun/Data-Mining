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
    return lines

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
