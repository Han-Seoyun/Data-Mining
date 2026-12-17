"""One author contract, independent of the agent that launches the workflow."""
import hashlib
import json
import os
from pathlib import Path
import re

MODEL = "solar-mini-4-5"
EFFORT = "max"
CONTEXT = 512 * 1024
AUTHOR = f"upstage/{MODEL}#{EFFORT}"
ENDPOINT = "https://api.upstage.ai/v1/chat/completions"

def accepts_model(value):
    return bool(isinstance(value,str) and re.fullmatch(MODEL+r"(?:-\d{6})?",value))

def contract():
    path = Path(__file__).resolve().parents[1]/"references/contract/project.json"
    details = json.loads(path.read_text(encoding="utf-8-sig"))
    required = {"model_id":MODEL,"reasoning_effort":EFFORT,"context_window":CONTEXT,
                "max_pages":20,"body_pt":11,"author_model":"Solar Mini 4.5"}
    if any(details.get(k)!=v for k,v in required.items()):
        raise ValueError("Inconsistent author or course contract")
    runtime=json.loads((path.parents[1]/"guidance.json").read_text(encoding="utf8"))["runtime"]
    if (runtime.get("model"),runtime.get("reasoning_effort"),runtime.get("fallback_model"))!=(
            f"upstage/{MODEL}",EFFORT,None) or "512K" not in runtime.get("context",""):
        raise ValueError("Writing prompt conflicts with the author contract")
    return required

def api_available():
    return bool(os.environ.get("UPSTAGE_API_KEY","").strip())

def request(folder,prompt,*,post=None):
    """Do not override the provider's native context or impose a generation quota."""
    import requests
    contract()
    if not api_available():
        raise RuntimeError("Upstage authentication unavailable")
    folder.mkdir(parents=True,exist_ok=False)
    (folder/"prompt.txt").write_bytes(prompt.encode())
    payload=dict(model=MODEL,reasoning_effort=EFFORT,
                 messages=[dict(role="user",content=prompt)])
    try:
        response=(post or requests.post)(ENDPOINT,json=payload,timeout=(20,600),
            allow_redirects=False,headers={"Authorization":"Bearer "+os.environ["UPSTAGE_API_KEY"].strip()})
    except requests.RequestException as exc:
        raise RuntimeError("Upstage transport failure: "+type(exc).__name__) from None
    if response.status_code!=200:
        raise RuntimeError(f"Upstage HTTP {response.status_code}")
    result=response.json()
    if not isinstance(result,dict) or not isinstance(result.get("choices"),list) or len(result["choices"])!=1:
        raise ValueError("Missing Upstage response choices")
    sid=result.get("id")
    if not isinstance(sid,str) or not sid.strip() or not accepts_model(result.get("model")):
        raise ValueError("Upstage model or request identifier mismatch")
    choice=result["choices"][0]
    if not isinstance(choice,dict) or not isinstance(choice.get("message"),dict):
        raise ValueError("Malformed Solar choice")
    if choice["message"].get("role","assistant")!="assistant":
        raise ValueError("Unexpected Solar response role")
    text=choice["message"].get("content")
    finish=choice.get("finish_reason")
    if finish not in ("stop","length") or not isinstance(text,str) or not text.strip() or choice["message"].get("tool_calls"):
        raise ValueError("Incomplete or non-text Solar response")
    # Save only the assistant's final text. Exclude thoughts, credentials and HTTP headers.
    event=dict(type="text",sessionID=sid,part=dict(text=text),model=result["model"],
               requested_model=MODEL,reasoning_effort=EFFORT,finish_reason=finish)
    (folder/"response.jsonl").write_bytes((json.dumps(event,ensure_ascii=False)+"\n").encode())
    (folder/"answer.txt").write_bytes(text.encode())
    audit=dict(provider="upstage",model=result["model"],variant=EFFORT,
               outcome="succeeded" if finish=="stop" else "truncated",
               transport="upstage-chat",session=sid,context_window=CONTEXT,
               usage=result.get("usage",{}),
               hash={f:hashlib.sha256((folder/f).read_bytes()).hexdigest()
                     for f in ("prompt.txt","response.jsonl","answer.txt")})
    (folder/"audit.json").write_text(json.dumps(audit,indent=2),encoding="utf8")
    if finish=="length":
        raise ValueError("Truncated Solar response saved for partial recovery")
