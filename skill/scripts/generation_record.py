"""Typeset the project owner's disclosures separately from the Solar manuscript."""
import json
from pathlib import Path
import solar

FILE = Path(__file__).resolve().parents[1]/"references/contract/generation_record.json"
STYLE = "Reproduction record"
TITLE = "Analysis and skill development (user-provided history)"
PROMPT = "Report request (original Korean)"
WRITER = "Report generation (reference environment)"


def entries():
    details = json.loads(FILE.read_text(encoding="utf-8-sig"))
    cfg = solar.contract()
    models = details["research_and_skill_history"]
    if len(models)!=4 or not all(isinstance(r,str) and r.strip() for r in models):
        raise ValueError("Missing project agent history")
    return [TITLE, *models, WRITER, details["reference_environment"],
            f"Upstage {cfg['author_model']} · {cfg['model_id']} · reasoning {cfg['reasoning_effort'].upper()}",
            PROMPT, details["user_prompt"]]


def allowed(event):
    return len(event)==2 and event[0]=="RECORD" and event[1] in entries()


def validate(values):
    if list(values)!=entries():
        raise ValueError("Incomplete, modified or duplicated generation record")


def include(lines):
    """Attach the log after the correction table and its interpretation, once."""
    start = next((i for i,b in enumerate(lines) if b[0]=="TABLE" and
                  "experiment/tables/analysis_corrections.csv" in b[1]),None)
    if start is None:
        # A review copy may be missing a mandatory display.
        at = next((i for i,b in enumerate(lines) if b==("H","References")),len(lines))
    else:
        at=start+1
        while at<len(lines) and lines[at][0] in ("ROW","P"):
            at+=1
    return [*lines[:at], *(("RECORD",value) for value in entries()), *lines[at:]]


def append_paragraph(doc,text):
    """Only preset labels and the owner's exact quote use this style."""
    from docx.enum.style import WD_STYLE_TYPE
    from docx.shared import Pt, RGBColor
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    fields=entries()
    if text not in fields:
        raise ValueError("Unregistered generation record")
    if STYLE not in doc.styles:
        doc.styles.add_style(STYLE,WD_STYLE_TYPE.PARAGRAPH).base_style=doc.styles["Normal"]
    p=doc.add_paragraph(style=STYLE)
    fmt=p.paragraph_format
    heading=text in (TITLE,WRITER,PROMPT)
    fmt.space_before=Pt(5 if heading else 0)
    fmt.space_after=Pt(5 if text==fields[-1] else 0)
    fmt.line_spacing=Pt(15)
    fmt.keep_together=True
    fmt.keep_with_next=text not in (fields[4],fields[-1])
    run=p.add_run(text)
    run.bold=heading
    run.font.size=Pt(11)
    run.font.name="Calibri"
    run.font.color.rgb=RGBColor.from_string("126B70" if heading else "152A3F")
    props=run._r.get_or_add_rPr()
    size=OxmlElement("w:szCs")
    size.set(qn("w:val"),"22")
    props.append(size)
    if text==fields[-1]:
        props.find(qn("w:rFonts")).set(qn("w:eastAsia"),"Malgun Gothic")
    return p
