"""Save a complete Solar manuscript before editorial validation. No fallback author."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
import compose
import evidence_gate
import manuscript
import partial


def json_value(raw, *, recover=False):
    text=raw.strip().lstrip("\ufeff")
    match=re.fullmatch(r"`{3}(?:json)?\s*(.*?)\s*`{3}",text,re.I|re.S)
    text=match[1] if match else text
    try:
        return json.loads(text,object_pairs_hook=partial.unique_fields)
    except json.JSONDecodeError as exc:
        # A complete final block must close the block, blocks, section and sections.
        # Repair a single misplaced container boundary only. Never edit a string,
        # infer content, accept a truncated response or remove an unparsed field.
        tail = re.search(r'(?<=")((?:\s*[\]}]){3,5})(\s*,\s*"references"\s*:\s*"References"\s*}\s*)\Z',text)
        if not recover or not tail or not tail.start() <= exc.pos <= text.rfind('"References"'):
            raise
        end = re.sub(r"\s","",tail[1])
        expected = "]]}]"
        longer,shorter=sorted([end,expected],key=len,reverse=True)
        if not any(longer[:i]+longer[i+1:]==shorter for i in range(len(longer))):
            raise
        fixed=text[:tail.start()]+expected+tail[2]
        return json.loads(fixed,object_pairs_hook=partial.unique_fields)


def decode(raw,*,recover=False):
    doc=json_value(raw,recover=recover)
    if not isinstance(doc,dict) or not compose.english(doc.get("title")):
        raise ValueError("Expected an English title")
    doc={k:doc[k] for k in ("title","short","overview","sections") if k in doc}
    doc["references"]="References"
    if not compose.english(doc.get("short")):
        doc["short"]=doc["title"]
    if len(doc["short"])>72 or "\n" in doc["short"] or re.search(r"\[\d+\]",doc["short"]):
        title=" ".join(doc["title"].split())
        doc["short"]=title if len(title)<=72 else (title[:70].rsplit(" ",1)[0]+"…")
    if compose.english(doc.get("overview")):
        doc["overview"]=[doc["overview"]]
    if not isinstance(doc.get("overview"),list) or not doc["overview"] or not all(map(compose.english,doc["overview"])):
        raise ValueError("Expected overview paragraphs")
    if not isinstance(doc.get("sections"),list) or not doc["sections"]:
        raise ValueError("Missing complete sections")
    available={"FIG":{k for k in compose.charts() if compose.offered_chart(k)},
               "TABLE":set(compose.tables())}
    sections,headings,omitted=[],[],[]
    seen=set()
    for i,section in enumerate(doc["sections"]):
        if not isinstance(section,dict) or not compose.english(section.get("heading")):
            raise ValueError("Missing heading")
        items=section.get("blocks")
        if not isinstance(items,list) or not items:
            raise ValueError("Missing blocks")
        safe=[]
        for b in items:
            if not isinstance(b,list) or not b or not all(map(compose.english,b)):
                raise ValueError("Invalid block")
            kind=b[0].strip().upper()
            if kind=="P" and len(b)==2:
                safe.append(["P",b[1]])
                continue
            if len(b)!=3 or kind not in available:
                raise ValueError("Invalid block type")
            key=b[1].strip()
            if recover and key not in available[kind]:
                other = "TABLE" if kind == "FIG" else "FIG"
                if key in available[other]:
                    kind = other
            if key not in available[kind] or (kind,key) in seen:
                if not recover:
                    raise ValueError("Unknown display key or duplicate")
                omitted.append(dict(section=i,kind=kind,key=key))
                continue
            seen.add((kind,key))
            caption=re.sub(r"^(?:Figure|Table|Fig\.)\s*\d+\s*[.:–-]\s*", "",b[2],flags=re.I)
            safe.append([kind,key,caption])
        if not safe:
            raise ValueError("No usable content in section")
        headings.append(dict(heading=section["heading"],focus=section["heading"]))
        sections.append(safe)
    plan=dict(doc,sections=headings)
    if omitted:
        plan["omitted"]=omitted
    return plan,sections


def repair_for(folder):
    base=compose.packet("complete")
    if folder.name=="complete-1":
        return base,None
    if folder.name!="complete-2":
        raise ValueError("Unknown complete manuscript slot")
    first=folder.parent/"complete-1"
    if not (first/"audit.json").exists():
        return base,None
    try:
        raw=compose.verified_raw(first,"complete",base)
    except ValueError as exc:
        # A changed prompt or hash means the evidence/task boundary changed.
        # Do not spend a second authoring call against a mismatched run.
        if str(exc).startswith(("Source or task changed", "Changed input or output")):
            raise
        return base+"\n\nRECOVERY: The prior local response could not be verified. Return a complete fresh JSON manuscript from the supplied evidence only.",None
    except (RuntimeError,OSError,KeyError,TypeError,json.JSONDecodeError):
        # Never derive a patch from an incomplete or altered response. A fresh
        # full manuscript is the bounded recovery and is verified independently.
        return base+"\n\nRECOVERY: The prior local response could not be verified. Return a complete fresh JSON manuscript from the supplied evidence only.",None
    # Historical second calls may already have used the strict-parser recovery.
    # Match the entire old request before replay. Never reinterpret its output as a patch.
    saved=folder/"prompt.txt"
    if saved.is_file():
        try:
            json_value(raw)
        except json.JSONDecodeError as error:
            previous=base+"\nNo parseable manuscript. Return complete valid JSON, registered keys only. Format error: "+str(error)[:180]
            if compose.read(saved)==previous:
                return previous,None
    try:
        plan,sections=decode(raw,recover=True)
    except (ValueError,TypeError,KeyError) as exc:
        return base+"\nNo parseable manuscript. Return complete valid JSON, registered keys only. Format error: "+str(exc)[:180],None
    spec=partial.targets(plan,sections)
    if not spec:
        # A page overflow is the only presentation failure needing Solar editing.
        pages=first/"pagination.json"
        if pages.is_file() and len(json.loads(compose.read(pages))["pages"])>20:
            prose=[(f"o{i}",v) for i,v in enumerate(plan["overview"])]
            prose.extend((f"s{i}.b{j}",b[1]) for i,items in enumerate(sections)
                         for j,b in enumerate(items) if b[0]=="P")
            for k,v in sorted(prose,key=lambda x:len(x[1]),reverse=True)[:max(1,len(prose)//3)]:
                spec[k]=["Condense repeated observations to meet the 20-page maximum. Preserve evidence."]
        else:
            raise ValueError("No targeted Solar correction needed")
    return compose.packet("patch")+"\n"+partial.prompt(plan,sections,spec),(plan,sections,spec)


def prompt_for(folder):
    return repair_for(folder)[0]


def verified_audit(folder):
    """Return metadata only for a response whose prompt and output still verify."""
    try:
        prompt=prompt_for(folder)
        compose.verified_raw(folder,"complete",prompt)
        meta=json.loads(compose.read(folder/"audit.json"))
        return meta if isinstance(meta.get("session"),str) and meta["session"] else None
    except (ValueError,RuntimeError,OSError,KeyError,TypeError,json.JSONDecodeError):
        return None


def load(folder):
    prompt,prior=repair_for(folder)
    raw=compose.verified_raw(folder,"complete",prompt)
    if prior is None:
        return decode(raw,recover=True)
    patch=partial.decode_patch(raw,*prior)
    plan,sections=partial.merge(*prior,patch)
    merged=dict(plan,sections=[dict(heading=s["heading"],blocks=items)
                                 for s,items in zip(plan["sections"],sections,strict=True)])
    return decode(json.dumps(merged,ensure_ascii=False))


def preview_events(folder):
    return manuscript.blocks(*load(folder),preview=True)


def validate(folder,plan,sections):
    # Collect independent findings for the single Solar repair instead of stopping at the first.
    findings=[f"{key}: {msg}" for key,msg in partial.display_errors(sections).items()]
    if plan.get("omitted"):
        findings.append("Display exclusion requires author confirmation: "+str(plan["omitted"]))
    used={b[1] for items in sections for b in items if b[0]!="P"}
    missing_displays=sorted(set(partial.REQUIRED)-used)
    if missing_displays:
        findings.append("Missing required displays: "+str(missing_displays))
    for label,obj in [("plan",plan),*((f"section-{i}",v) for i,v in enumerate(sections,1))]:
        try:
            compose.parse(json.dumps(obj),label)
        except ValueError as exc:
            findings.append(f"{label}: {exc}")
    try:
        lines=manuscript.blocks(plan,sections)
    except ValueError as exc:
        findings.append(str(exc))
    try:
        evidence_gate.validate_decision(sections[-1])
    except ValueError as exc:
        findings.append(str(exc))
    missing=evidence_gate.missing_anchors(plan,sections)
    if missing:
        findings.append("Missing required evidence: "+str(missing))
    try:
        evidence_gate.review_manuscript(None if findings else folder,plan,sections)
    except ValueError as exc:
        if str(exc) not in findings and not (findings and str(exc).startswith("Evidence mismatch:")):
            findings.append(str(exc))
    if findings:
        raise ValueError("\n".join(dict.fromkeys(findings)))
    return lines


def record(job,**data):
    path = job/"completion.json"
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    temp.replace(path)


def retain(path,target):
    if target.exists():
        if compose.sha(path)!=compose.sha(target):
            raise FileExistsError("Preserve existing output: "+str(target))
    else:
        temp=target.with_suffix(".copying")
        shutil.copyfile(path,temp)
        temp.rename(target)


def render(folder):
    subprocess.run([sys.executable,"-B","-X","utf8",str(compose.here/"render.py"),str(folder),"--complete"],
                   cwd=compose.ROOT,check=True,timeout=90)


def retryable_provider(exc,folder=None):
    """Retry only failures that can plausibly clear without changing evidence."""
    if isinstance(exc,subprocess.TimeoutExpired):
        return True
    if isinstance(exc,ValueError):
        # A completed but malformed/invalid response gets one fresh Solar call.
        return True
    if not isinstance(exc,(RuntimeError,subprocess.CalledProcessError)):
        return False
    message=str(exc)
    error_log=None if folder is None else folder/"errors.log"
    if error_log is not None and error_log.is_file():
        try:
            message+=" "+error_log.read_text(encoding="utf8",errors="replace")[-4000:]
        except OSError:
            pass
    message=message.lower()
    if re.search(r"http (?:400|401|402|403|404|422)\b",message) or any(marker in message for marker in (
        "api key", "authentication", "authenticated opencode required", "invalid model",
        "model not found", "permission denied", "billing", "quota exhausted")):
        return False
    return bool(re.search(r"http (?:408|409|425|429|5\d\d)\b",message) or any(marker in message for marker in (
        "transport failure", "timed out", "timeout", "temporar", "connection", "rate limit")))


def retry_local(operation,stage,recoveries):
    """Repeat a local operation once, without another authoring call."""
    try:
        return operation()
    except (ValueError,RuntimeError,OSError,subprocess.SubprocessError) as exc:
        message=str(exc).lower()
        if stage=="inspection" and any(marker in message for marker in (
                "word unavailable", "word and calibri required", "calibri required",
                "word automation logon session unavailable")):
            raise
        recoveries.append(dict(stage=stage,reason=str(exc)[:1500],action="one local retry"))
        return operation()


def run_complete(job,mode,attempts,*,invoke=None,render_fn=render,inspect_fn=None):
    """One draft and at most one targeted correction or structural recovery. A replay only consumes recorded inputs."""
    from pipeline import inspect_and_publish
    inspect_fn=inspect_fn or inspect_and_publish
    invoke=invoke or compose._invoke
    if mode not in ("write","replay"):
        raise ValueError("Complete runs require write or replay")
    if (job/"report.docx").exists():
        raise FileExistsError("Preserve approved output")
    problems=[]
    recoveries=[]
    drafts=[]
    hashes={}
    for n in range(1,(2 if mode=="replay" else min(attempts,2))+1):
        folder=job/f"complete-{n}"
        if mode=="replay" and not folder.is_dir():
            continue
        stage="provider"
        try:
            if not folder.exists():
                invoke(folder,"complete",prompt_for(folder))
            stage="structure"
            plan,sections=load(folder)
            current_audit=json.loads(compose.read(folder/"audit.json"))
            previous_audit=verified_audit(job/"complete-1") if n==2 else None
            if previous_audit and previous_audit["session"]==current_audit.get("session"):
                raise ValueError("Reused session")
            charts=folder/"charts"
            charts.mkdir(exist_ok=True)
            for items in sections:
                for b in items:
                    if b[0]=="FIG":
                        name=b[1]+".png"
                        retain(job/"charts"/name,charts/name)
            audits=[meta for i in range(1,n+1)
                    if (meta:=verified_audit(job/f"complete-{i}")) is not None]
            (folder/"provenance.json").write_text(json.dumps({"complete":audits,
                "display_exclusions":plan.get("omitted",[])},indent=2),encoding="utf8")
            stage="render"
            pending=folder/"pending.docx"
            if not pending.exists() and not (folder/"report.docx").exists():
                retry_local(lambda:render_fn(folder),"render",recoveries)
            if not pending.exists():
                retain(folder/"report.docx",pending)
            digest=compose.sha(pending)
            if json.loads(compose.read(folder/"render.json"))["sha256"]!=digest:
                raise ValueError("Changed rendering")
            draft=job/f"review-only-{n}.docx"
            retain(pending,draft)
            drafts.append(draft.name)
            hashes[draft.name]=digest
            record(job,status="review_only",drafts=drafts,draft_hashes=hashes,
                   problems=problems,recoveries=recoveries)
            stage="evidence"
            lines=validate(folder,plan,sections)
            stage="integrity"
            evidence_gate.verify_render(folder,lines)
            stage="inspection"
            if not (folder/"report.docx").exists():
                retry_local(lambda:inspect_fn(folder),"inspection",recoveries)
            else:
                from pipeline import check_clearance
                check_clearance(folder,pending)
            retain(folder/"report.docx",job/"report.docx")
            record(job,status="passed",output="report.docx",sha256=digest,attempt=n,
                   drafts=drafts,draft_hashes=hashes,problems=problems,recoveries=recoveries)
            print("Verified output:",job/"report.docx")
            return
        except (ValueError,RuntimeError,OSError,KeyError,TypeError,subprocess.SubprocessError) as exc:
            problems.append(dict(attempt=n,stage=stage,reason=str(exc)[:1500]))
            record(job,status="review_only" if drafts else "incomplete",drafts=drafts,
                   draft_hashes=hashes,problems=problems,recoveries=recoveries)
            if mode=="write" and stage=="provider" and not retryable_provider(exc,folder):
                break
            if mode=="write" and stage in {"render","integrity","inspection"} and "exceeds the 20-page maximum" not in str(exc):
                break
    raise RuntimeError("No approved output. See completion.json. Review-only documents: "+str(drafts)+" Last issue: "+str(problems[-1:])[:400])

