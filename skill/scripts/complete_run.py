"""Save a complete Solar manuscript before editorial validation. No fallback author."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
import compose
import evidence_gate
import generation_record
import manuscript
import manuscript_records
import partial


def _overview_boundary(text, pos):
    """Recover only a sequence of singleton string arrays in a top-level overview."""
    # The parser stopped at an anonymous array after a completed overview.
    if text[pos:pos+1]!="[":
        return None
    prefix=text[:pos].rstrip()
    if not prefix.endswith(","):
        return None
    try:
        head=json.loads(prefix[:-1]+"}", object_pairs_hook=partial.unique_fields)
        first=head.get("overview")
        if next(reversed(head), None)!="overview" or not isinstance(first,list) or len(first)!=1:
            return None
        if not compose.english(first[0]) or set(head)-{"title","short","overview"}:
            return None
        decoder=json.JSONDecoder()
        while text[pos:pos+1]=="[":
            item, end=decoder.raw_decode(text,pos)
            if not isinstance(item,list) or len(item)!=1 or not compose.english(item[0]):
                return None
            first.extend(item)
            sep=re.compile(r"\s*,\s*").match(text,end)
            if not sep:
                return None
            pos=sep.end()
        if not text.startswith('"sections"',pos):
            return None
        # Require the entire suffix to parse, with no duplicate keys or extra fields.
        data=json_value(json.dumps(head)[:-1]+","+text[pos:],recover=True,allow_overview=False)
        if set(data)-{"title","short","overview","sections","references"}:
            return None
        return data
    except (ValueError, TypeError, AttributeError):
        return None


def _closed_root(text):
    """Accept a single missing final } only after an otherwise complete manuscript."""
    if not text.startswith("{") or not text.endswith(("]", '"References"')):
        return None
    return _finished_object(text + "}")


def _finished_object(text):
    try:
        obj = json.loads(text, object_pairs_hook=partial.unique_fields)
    except ValueError:
        return None
    required = {"title", "short", "overview", "sections"}
    if (not isinstance(obj, dict) or not required <= obj.keys() <= required | {"references"}
            or next(reversed(obj)) not in ("sections", "references")
            or obj.get("references", "References") != "References"):
        return None
    sections = obj["sections"]
    if not isinstance(sections, list) or not sections or not isinstance(sections[-1], dict):
        return None
    blocks = sections[-1].get("blocks")
    if (not isinstance(blocks, list) or not blocks or not isinstance(blocks[-1], list)
            or len(blocks[-1]) != 2 or blocks[-1][0] != "P" or not compose.english(blocks[-1][1])):
        return None
    return obj


def json_value(raw, *, recover=False, allow_overview=True, repairs=None):
    text=raw.strip().lstrip("\ufeff")
    match=re.fullmatch(r"`{3}(?:jsonl?|ndjson)?\s*(.*?)\s*`{3}",text,re.I|re.S)
    text=match[1] if match else text
    if text.startswith("["):
        return manuscript_records.parse(text, recover=recover, repairs=repairs)
    try:
        return json.loads(text,object_pairs_hook=partial.unique_fields)
    except json.JSONDecodeError as exc:
        if recover and exc.pos == len(text):
            repaired = _closed_root(text)
            if repaired is not None:
                if repairs is not None:
                    repairs.append(dict(stage="structure", reason=str(exc), action="close missing root object"))
                return repaired
        # A single extra closer after the final quoted value can be removed
        # only if the resulting *entire* document parses and ends in prose.
        if (recover and text.startswith("{") and exc.pos < len(text)
                and re.fullmatch(r"[\]}][\s\]}]*", text[exc.pos:])):
            repaired = _finished_object(text[:exc.pos] + text[exc.pos+1:])
            if repaired is not None:
                if repairs is not None:
                    repairs.append(dict(stage="structure", reason=str(exc), action="remove extra terminal closer"))
                return repaired
        if recover and allow_overview:
            repaired=_overview_boundary(text,exc.pos)
            if repaired is not None:
                return repaired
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


def decode(raw,*,recover=False,repairs=None):
    doc=json_value(raw,recover=recover,repairs=repairs)
    if not isinstance(doc,dict):
        raise ValueError("Expected a manuscript object")
    if not compose.english(doc.get("title")):
        doc["title"]=compose.REPORT_TITLE
    doc={k:doc[k] for k in ("title","short","overview","sections") if k in doc}
    doc["references"]="References"
    if not compose.english(doc.get("short")):
        doc["short"]=doc["title"]
    if len(doc["short"])>72 or "\n" in doc["short"] or re.search(r"\[\d+\]",doc["short"]):
        title=" ".join(doc["title"].split())
        doc["short"]=title if len(title)<=72 else (title[:70].rsplit(" ",1)[0]+"…")
    doc["title"]=compose.REPORT_TITLE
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
    if folder.name=="complete-3":
        if not third_patch_readable(folder.parent):
            raise ValueError("Third author call is reserved for one targeted repair after malformed JSON")
        previous=folder.parent/"complete-2"
        prompt=prompt_for(previous)
        raw=compose.verified_raw(previous,"complete",prompt)
        plan,sections=decode(raw,recover=True)
        spec=partial.targets(plan,sections)
        if not spec:
            raise ValueError("No targeted Solar correction needed")
        return compose.packet("patch")+"\n"+partial.prompt(plan,sections,spec),(plan,sections,spec)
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
        return base+"\n\nRECOVERY: The prior local response could not be verified. Return a fresh full manuscript as JSON Lines from the supplied evidence only.",None
    except (RuntimeError,OSError,KeyError,TypeError,json.JSONDecodeError):
        # Never derive a patch from an incomplete or altered response. A fresh
        # full manuscript is the bounded recovery and is verified independently.
        return base+"\n\nRECOVERY: The prior local response could not be verified. Return a fresh full manuscript as JSON Lines from the supplied evidence only.",None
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
        detail = str(exc)[:180]
        if isinstance(exc, json.JSONDecodeError):
            detail = f"{exc.msg} at line {exc.lineno}, column {exc.colno}"
        return (base + "\nRECOVERY: " + detail +
                ". Return a fresh complete JSON Lines manuscript. Start with the TITLE record. "
                "Close each line independently with one square bracket. Escape quotes within strings. "
                "Use registered keys only. No enclosing document or separators between lines. "
                "Stop immediately after the final P record under Experimental Challenges and Improvements following Conclusion."), None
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


def malformed_json_problem(problem):
    """Recognize parser diagnostics only, without treating content errors as JSON damage."""
    if problem.get("attempt")!=1 or problem.get("stage")!="structure":
        return False
    reason=str(problem.get("reason", ""))
    if reason.startswith("JSON Lines "):
        return True
    return bool(re.search(
        r"(?:Expecting (?:value|property name|(?:'[:,]'|[:,]) delimiter)|Unterminated string|"
        r"Extra data|Invalid \\escape|Invalid control character).*(?:line \d+ column \d+|char \d+)",
        reason,re.I|re.S))


def third_patch_allowed(job):
    """Allow one patch only when malformed first JSON consumed the recovery call."""
    state=job/"completion.json"
    if not state.is_file() or not (job/"complete-2").is_dir():
        return False
    try:
        data=json.loads(compose.read(state))
    except (ValueError,TypeError,KeyError,json.JSONDecodeError,OSError):
        return False
    problems=data.get("problems",[])
    return (len(problems)==2 and malformed_json_problem(problems[0]) and
            problems[1].get("attempt")==2 and problems[1].get("stage")=="evidence" and
            data.get("drafts")==["review-only-2.docx"] and
            (job/"review-only-2.docx").is_file())


def third_patch_readable(job):
    """Re-open an existing third response after completion state has advanced."""
    if third_patch_allowed(job):
        return True
    folder=job/"complete-3"
    state=job/"completion.json"
    if not state.is_file() or not all((folder/name).is_file() for name in
                                      ("prompt.txt","answer.txt","audit.json")):
        return False
    try:
        problems=json.loads(compose.read(state)).get("problems",[])
    except (ValueError,TypeError,KeyError,json.JSONDecodeError,OSError):
        return False
    return (len(problems)>=2 and malformed_json_problem(problems[0]) and
            problems[1].get("attempt")==2 and problems[1].get("stage")=="evidence")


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


def load(folder, *, repairs=None):
    prompt,prior=repair_for(folder)
    raw=compose.verified_raw(folder,"complete",prompt)
    if prior is None:
        return decode(raw,recover=True,repairs=repairs)
    patch=partial.decode_patch(raw,*prior)
    plan,sections=partial.merge(*prior,patch)
    merged=dict(plan,sections=[dict(heading=s["heading"],blocks=items)
                                 for s,items in zip(plan["sections"],sections,strict=True)])
    return decode(json.dumps(merged,ensure_ascii=False))


def preview_events(folder):
    return manuscript.blocks(*load(folder),preview=True,
                             response_model=generation_record.model_for(folder))


def validate(folder,plan,sections):
    # decode() already validated the structure. Apply the same policy to
    # publication and patch selection; never run the strict authoring rubric here.
    from release_review import review
    review(folder,plan,sections)
    return manuscript.blocks(plan,sections,preview=True,
                             response_model=generation_record.model_for(folder))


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
    """One draft and one repair, plus one patch only after malformed first JSON."""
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
    ordinary=2 if mode=="replay" else min(attempts,2)
    slots=list(range(1,ordinary+1))
    if ordinary==2:
        slots.append(3)
    for n in slots:
        folder=job/f"complete-{n}"
        if mode=="replay" and not folder.is_dir():
            continue
        if n==3 and not ((folder.is_dir() and third_patch_readable(job)) or
                         third_patch_allowed(job)):
            continue
        stage="provider"
        try:
            if not folder.exists():
                invoke(folder,"complete",prompt_for(folder))
            stage="structure"
            plan,sections=load(folder,repairs=recoveries)
            current_audit=json.loads(compose.read(folder/"audit.json"))
            previous_audit=verified_audit(job/f"complete-{n-1}") if n>1 else None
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
            render_meta=json.loads(compose.read(folder/"render.json"))
            if render_meta["sha256"]!=digest:
                raise ValueError("Changed rendering")
            draft=job/f"review-only-{n}.docx"
            if not draft.is_file() or compose.sha(draft)!=render_meta.get("standard_sha256"):
                retain(pending,draft)
            drafts.append(draft.name)
            hashes[draft.name]=compose.sha(draft)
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
            final_digest=compose.sha(job/"report.docx")
            record(job,status="passed",output="report.docx",sha256=final_digest,attempt=n,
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

