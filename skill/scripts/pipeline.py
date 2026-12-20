"""Three-folder run. Never read an earlier DOCX. Keep model sessions outside source folders."""
import argparse, importlib.metadata, importlib.util, json, os, platform, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
from compose import AUTHOR_MODEL, ROOT, here, charts, packet, verify, ensure_authored, read, records, sha


def run(script,*args):
    subprocess.run([sys.executable,'-B','-X','utf8',str(script),*map(str,args)],cwd=ROOT,check=True)

def preflight(mode):
    import solar
    solar.contract()
    layout=json.loads(read(ROOT/'skill/assets/layout.json'))
    if (layout["body_pt"],layout["reference_pt"],layout["max_pages"]) != (11,11,20):
        raise ValueError("Course layout requires 11 pt body and 20 pages maximum")
    if sys.version_info[:2]!=(3,12):raise RuntimeError('Python 3.12 is required for the frozen workflow')
    required=['matplotlib','numpy','pandas','PIL','networkx','scipy','requests']
    if mode in ('write','replay'):required+=['docx']
    missing=[name for name in required if importlib.util.find_spec(name) is None]
    if missing:raise RuntimeError('Missing Python modules: '+', '.join(missing))
    result=dict(platform=platform.platform(),python=platform.python_version(),mode=mode,
                cwd=str(ROOT),packages={},opencode=None,word_registered=None,calibri=None,
                runtime_config=dict(project_config_disabled=True,api_key_present=bool(os.environ.get('UPSTAGE_API_KEY'))))
    for package in ('matplotlib','numpy','pandas','Pillow','python-docx','pywin32','PyMuPDF','networkx','scipy','requests'):
        try:result['packages'][package]=importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:result['packages'][package]=None
    result["author_contract"]=solar.contract()
    if mode=="write" and solar.api_available():
        result["transport"]="upstage-chat"
    elif mode=="write":
        result["transport"]="opencode"
        cli=shutil.which('opencode.cmd') or shutil.which('opencode')
        if not cli:raise RuntimeError('Upstage authentication or authenticated OpenCode required')
        version=subprocess.run([cli,'--version'],capture_output=True,text=True,check=True,timeout=30)
        result['opencode']=dict(path=cli,version=(version.stdout or version.stderr).strip(),
                                model=AUTHOR_MODEL,standalone=True,
                                command=[cli,'run','--standalone','-m',AUTHOR_MODEL,'--format','json'])
    if mode in ('write','replay'):
        if platform.system()!='Windows':return result
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,r'Word.Application\CLSID') as key:
                result['word_registered']=winreg.QueryValueEx(key,None)[0]
        except OSError:result['word_registered']=False
        windows = os.getenv("WINDIR") or os.getenv("SystemRoot")
        result['calibri'] = bool(windows) and any((Path(windows) / "Fonts").glob("calibri*.ttf"))

    return result

def check_data():
    rows=records('experiment/tables/expanded_pairs.csv')
    pair,=[r for r in rows if (r['chemical_a'],r['chemical_b'])==('Piperonyl butoxide','Pyrethrins')]
    if (len(rows),sum(r['status']=='baseline' for r in rows),sum(r['status']=='added' for r in rows),
        sum(r['status']=='added' and int(r['shared_genes'])>0 for r in rows))!=(48,7,13,11):
        raise ValueError('Review screening denominators')
    if [int(pair[k]) for k in ('shared_genes','common_without_PubChem','common_without_EPA','common_without_PubChem_EPA')]!=[7,6,4,1]:
        raise ValueError('Review database sensitivity')
    if int(pair['shared_mental_count'])!=12 or len(set(pair['same_gene_mental'].split('|')))!=9:
        raise ValueError('Review shared terms versus terms reached through the same gene')
    genes=records('experiment/tables/joint_links.csv')
    survivors={r['gene'] for r in genes if r['shared']=='True' and all(
        set(r[key].split('|'))-{'EPA','PubChem',''} for key in ('pbo','pyrethrins'))}
    if survivors!={'CYP3A4'}:raise ValueError('Review identity after source exclusion')
    focal,=[r for r in records('experiment/tables/audit_pair_diseases.csv')
            if (r['chemical_a'],r['chemical_b'])==('Piperonyl butoxide','Pyrethrins')]
    if [float(focal[k]) for k in ('broad_shared_count','strict_shared_count')]!=[5,2]:
        raise ValueError('Review shared disease ID counts')
    markers=records('experiment/tables/joint_markers.csv')
    if [int(r['n']) for r in markers if r['term']=='3-PBA x TCPy' and float(r['low'])<0<float(r['high'])]!=[1640,1448]:
        raise ValueError('Review interaction estimates')

def content_review(job,plan):
    from editorial_audit import review_text
    from refine import collect
    report={}
    seen={}
    sections=[]
    for index in range(1,len(plan['sections'])+1):
        name=f'section-{index}'
        blocks,_=collect(job,name,plan)
        sections.append(blocks)
        issues=[]
        for position,block in enumerate(blocks):
            if block[0] in ('P','FIG','TABLE'):
                text=block[1] if block[0]=='P' else block[2]
                review=review_text(text)
                if review['factual_flags'] or review['ambiguous_terms'] or review['multiple_negative_sentences']:
                    issues.append(dict(block=position,**review))
            if block[0] in ('FIG','TABLE'):
                key=(block[0],block[1])
                if key in seen:issues.append(dict(block=position,duplicate_display=block[1],first_section=seen[key]))
                else:seen[key]=name
        report[name]=issues
    from release_review import targets
    required=targets(plan,sections,sectioned=True)
    for addr, feedback in required.items():
        position=re.fullmatch(r"s(\d+)\.b\d+",addr)
        target=f"section-{int(position[1])+1}" if position else name
        report[target].append(dict(core_corrections={addr:feedback}))
    return report

def recover_content(job,plan,max_passes=1,max_attempts=2):
    """Optional section workflow: do not spend calls on detailed audit notes."""
    from refine import revise
    review=content_review(job,plan)
    for _ in range(max_passes):
        targets={name: [i["core_corrections"] for i in issues if i.get("core_corrections")]
                 for name,issues in review.items()}
        if not any(targets.values()):
            break
        for name,issues in targets.items():
            if not issues:
                continue
            feedback=("Resolve only these core issues and preserve other text, citations and displays. "
                      +json.dumps(issues,ensure_ascii=False))
            revise(job,name,plan,feedback,max_attempts=max_attempts)
        review=content_review(job,plan)
    (job/"content-review.json").write_text(json.dumps(review,ensure_ascii=False,indent=2),encoding="utf8")
    if any(issue.get("core_corrections") for issues in review.values() for issue in issues):
        raise ValueError("Unresolved factual or display issue in core review")
    return review

def check_frozen_sources():
    for manifest in ('experiment/provenance/freeze5.json','experiment/tables/analysis_manifest.csv'):
        expected=(json.loads(read(ROOT/manifest)) if manifest.endswith('.json') else
                  {r['relative_path']:r['sha256'] for r in records(manifest)})
        changed=[p for p,digest in expected.items() if sha(ROOT/p)!=digest]
        if changed:
            raise ValueError('Frozen inputs changed: '+str(changed))


def check_author_inputs():
    """Exercise both prompt builders in check mode. No credentials and no model call."""
    from compose import author_instructions, caption_contract, REQUIRED_CAPTIONS, tables, offered_chart
    from evidence_gate import FINAL
    table_keys=set(tables())
    figure_keys={key for key in charts() if offered_chart(key)}
    display_types=[]
    for key in REQUIRED_CAPTIONS:
        if (key in table_keys) == (key in figure_keys):
            raise ValueError("Missing or ambiguous display: "+key)
        display_types.append(("TABLE " if key in table_keys else "FIG ")+key+" ")
    import solar
    import generation_record
    from compose import REPORT_TITLE
    generation_record.entries()
    shared=(author_instructions(),caption_contract(),solar.MODEL,FINAL,*display_types,
            "FIG priority_interactions ", "experiment/tables/priority_interactions.csv",
            "data/neuro_comparison/study_extract.csv", "data/neuro_comparison/bayley_table2.json",
            "INTERACTION AND SOURCE CHECK", "experiment/tables/priority_bliss_screen.csv",
            "agent and model record", REPORT_TITLE, "disease_unique_entrez", "one_side_missing",
            "Experimental Challenges and Improvements", "experiment/tables/priority_network_edges.csv",
            "edge_id", "source_identifier", "target_identifier", "line_style", "species", "condition",
            "reasoning_effort="+solar.EFFORT,"512K","Locked checks from CSV:")
    sizes={}
    for mode in ("complete","patch"):
        text=packet(mode)
        if text.count(shared[0]) != 1 or not all(item in text for item in shared):
            raise ValueError("Missing author contract or evidence in "+mode)
        if ("Write the complete English report now" in text)!=(mode=="complete") or (
                "CORRECTION MODE." in text)!=(mode=="patch"):
            raise ValueError("Conflicting output instructions in "+mode)
        if str(ROOT) in text or "report/runs/" in text:
            raise ValueError("Local or historical path in author packet")
        sizes[mode]=len(text.encode("utf8"))
    return sizes


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['write','replay','check'])
    parser.add_argument('job',type=Path)
    parser.add_argument('--max-attempts',type=int,default=2,help='Maximum Solar attempts for each plan, section, or revision.')
    parser.add_argument('--sectioned',action='store_true',help='Opt into the separate plan and section workflow.')
    parser.add_argument('--word',action='store_true',help='Compatibility option. Word inspection is mandatory for write and replay.')
    args=parser.parse_args()
    if args.max_attempts<1:parser.error('--max-attempts must be positive')
    import scratch
    scratch.configure()
    job=args.job.resolve()
    if job.is_relative_to(ROOT):
        parser.error('Use a separate work directory')
    job.mkdir(parents=True,exist_ok=True)
    if args.mode!='check' and (job/'report.docx').exists():
        raise FileExistsError('Keep the previous output. Use a fresh job.')

    recorded=any((job/f'complete-{n}').exists() for n in (1,2,3))
    environment=preflight('replay' if recorded and args.mode=='write' else args.mode)
    environment['mode']=args.mode
    environment['max_attempts']=args.max_attempts
    (job/'environment.json').write_text(json.dumps(environment,ensure_ascii=False,indent=2),encoding='utf8')
    check_data()
    from grounding import build_facts, unit_checks
    (job/'locked-facts.json').write_text(json.dumps({**build_facts(), **unit_checks()},indent=2),encoding='utf8')
    figures=ROOT/'skill/scripts'
    rebuild=ROOT/'skill/scripts/analysis/rebuild5.py'
    from week14 import inventory
    from compose import tables
    import tempfile
    run(ROOT/'skill/scripts/analysis/week14_nodes.py','--check')
    inventory(charts(),tables())
    from priority import check as check_priority
    from compose import offered_chart
    check_priority(replay=args.mode=='check')
    if args.mode=='check':
        with tempfile.TemporaryDirectory() as temp:
            run(ROOT/'skill/scripts/analysis/week14_network.py','--out',temp)
            for relative in ('figures/week14_network.png','tables/week14_edges.csv'):
                if sha(Path(temp)/relative)!=sha(ROOT/'experiment'/relative):
                    raise ValueError('Week 14 replay mismatch: '+relative)
        run(rebuild,'--check')
        with (job/'verification.log').open('wb') as log:
            subprocess.run([sys.executable,'-B','-X','utf8',str(figures/'verify_figures.py')],stdout=log,check=True,cwd=ROOT)
        result=json.loads('{'+read(job/'verification.log').rsplit('\n{\n',1)[1])
        if result['errors']:raise ValueError(result['errors'])
        (job/'verification.json').write_text(json.dumps(result,indent=2),encoding='utf8')
        if not (job/'charts').exists():
            run(figures/'report_charts.py',job/'charts')
    else:
        # Only immutable, previously verified PNGs are offered in writing mode.
        # Full regeneration and platform-specific rendering comparisons belong to check.
        check_frozen_sources()
        (job/'charts').mkdir(exist_ok=True)
    for name,meta in charts().items():
        if args.mode!='check' and not offered_chart(name):
            continue
        path=job/'charts'/(name+'.png')
        if 'source' in meta and not path.exists():
            shutil.copyfile(ROOT/meta['source'],path)
        if sha(path)!=meta['sha256']:raise ValueError(name)
    if args.mode=='check':
        # Also exercise the actual writing path without sending any requests.
        check_frozen_sources()
        print("Offline author contract and evidence packet checked.",check_author_inputs(),"bytes")
        return
    if args.mode == "write" and not recorded:
        check_author_inputs()
    if recorded or (args.mode=='write' and not args.sectioned and not (job/'plan').exists()):
        from complete_run import run_complete
        return run_complete(job,args.mode,args.max_attempts)
    if args.mode=='write':
        if (job/'sources').exists():raise ValueError('Use a fresh path for a new plan')
        plan=ensure_authored(job,'plan',max_attempts=args.max_attempts)
        def write_section(index):
            name=f'section-{index}'
            prompt=packet(name,plan)
            ensure_authored(job,name,prompt,max_attempts=args.max_attempts)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(write_section,range(1,len(plan['sections'])+1)))
        recover_content(job,plan,max_attempts=args.max_attempts)
    pending=job/'pending.docx'
    if pending.exists():
        import uuid
        pending.rename(job/f'blocked-{uuid.uuid4().hex}.docx')
    run(here/'render.py',job)
    if (job/'plan').is_dir():
        from manuscript import assemble
        from evidence_gate import verify_render
        verify_render(job,assemble(job))
    inspect_and_publish(job,historical=not (job/'plan').is_dir())

def inspect_and_publish(job,historical=False):
    from layout_choice import inspect_with_fallback
    if historical or not job.name.startswith("complete-"):
        _inspect_pages(job)
    else:
        inspect_with_fallback(job, _inspect_pages, check_clearance)
    if historical:
        print('Historical replay only. No release permitted.')
        return
    publish(job)
    print('Review all pages, values, references and conclusions before submission.')

def optimize_review(job):
    """Fit the selected full review draft once, without changing its scientific status."""
    import complete_run
    import evidence_gate
    from layout_choice import inspect_with_fallback
    if json.loads(read(job/'evidence-review.json')).get('status') != 'needs_correction':
        return
    evidence_gate.verify_render(job, complete_run.preview_events(job))
    inspect_with_fallback(job, _inspect_pages, check_layout)
    check_layout(job, job/'pending.docx')


def check_clearance(job,pending):
    if json.loads(read(job/'evidence-review.json')).get('status') != 'passed_rules':
        raise ValueError('Missing evidence clearance')
    check_layout(job,pending)


def check_layout(job,pending):
    evidence=json.loads(read(job/'evidence-review.json'))
    pages=json.loads(read(job/'pagination.json'))
    review=json.loads(read(job/'editorial-review.json'))
    digest=sha(pending)
    if evidence.get('render_sha256')!=digest or review['release_blockers']:
        raise ValueError('Missing evidence clearance')
    if not 1<=len(pages['pages'])<=20:
        raise ValueError('Page count outside allowed range')
    if any(record['sha256']!=digest for record in (pages,review,json.loads(read(job/'render.json')))):
        raise ValueError('Unverified DOCX content')
def publish(job):
    pending=job/'pending.docx'
    check_clearance(job,pending)
    if (job/'report.docx').exists():raise FileExistsError('Previous output exists')
    pending.rename(job/'report.docx')



def _inspect_pages(job):
    from editorial_audit import audit
    pending=job/'pending.docx'
    result=audit(pending)
    (job/'editorial-review.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    if result['release_blockers']:raise ValueError('Editorial release blockers: '+json.dumps(result['release_blockers'],ensure_ascii=False))
    print('Read editorial-review.json before release. Style warnings:',len(result['style_locations']))
    status=preflight('replay')
    if not status['word_registered'] or not status['calibri']:
        raise RuntimeError('Word and Calibri required for release. Preserve the review draft.')
    inspected=subprocess.run([sys.executable,'-B','-X','utf8',str(here/'inspect_pages.py'),pending.name],
                             cwd=job,capture_output=True,text=True,encoding='utf8',timeout=120)
    if inspected.returncode:
        status=job/'page-inspection.json'
        detail=inspected.stderr[-1000:]
        if status.is_file():
            page_state=json.loads(read(status))
            if page_state.get('sha256')==sha(pending) and page_state.get('word_layout')=='unavailable':
                detail=read(status)
        raise RuntimeError('Word page inspection failed: '+detail[-1200:])


if __name__=='__main__':main()
