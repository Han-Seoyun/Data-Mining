"""Optional, complete Solar MAX section revisions; no mandatory pass list."""
from pathlib import Path
import json,sys,re
from compose import author,packet,read,verify

def revision_prompt(original,previous,feedback):
    return '\n\n'.join([original,'Previous section for review:',json.dumps(previous,ensure_ascii=False),
        'Use the same editorial checks for revisions. Remove repeated claims, not substantive counterevidence. Reassess this feedback against the supplied evidence and return the full revised block array. Keep the same flexible format. Never add filler or invent evidence.',feedback])

def collect(job,name,plan):
    original=packet(name,plan)
    value=verify(job/name,name,original)
    logs=[json.loads(read(job/name/'audit.json'))]
    folders=[p for p in (job/'revisions'/name).glob('*') if p.is_dir() and p.name.isdigit()]
    for folder in sorted(folders,key=lambda p:int(p.name)):
        prompt=revision_prompt(original,value,read(folder/'feedback.txt'))
        value=verify(folder,name,prompt)
        logs.append(json.loads(read(folder/'audit.json')))
    return value,logs

def revise(job,name,plan,feedback,max_attempts=2,invoke=None):
    value,logs=collect(job,name,plan)
    out=job/'revisions'/name
    out.mkdir(parents=True,exist_ok=True)
    n=str(len(logs))
    prompt=revision_prompt(packet(name,plan),value,feedback)
    author(out,n,prompt,max_attempts=max_attempts,invoke=invoke)
    (out/n/'feedback.txt').write_bytes(feedback.encode())
    return verify(out/n,name,prompt)

if __name__=='__main__':
    job=Path(sys.argv[1]).resolve()
    name=sys.argv[2]
    if not re.fullmatch(r'section-[1-9]\d*',name):raise ValueError('Expected section-N')
    if (job/'report.docx').exists():raise FileExistsError('Use a separate work copy without the prior DOCX')
    plan=verify(job/'plan','plan')
    feedback=read(Path(sys.argv[3]))
    revise(job,name,plan,feedback)
