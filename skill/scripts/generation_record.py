"""Typeset the project owner's disclosures separately from the Solar manuscript."""
import json
import re
from pathlib import Path
import solar

FILE = Path(__file__).resolve().parents[1]/"references/contract/generation_record.json"
STYLE = "Reproduction record"
TITLE = "Analysis and skill development (user-provided history)"
PROMPT = "Report request (original Korean)"
WRITER = "Report generation (reference environment)"


def apply_page_furniture(section, short=None):
    """Use the Solar running title at left and the local ID at right on every page."""
    from docx.oxml import parse_xml
    from docx.shared import Mm
    assets=Path(__file__).resolve().parents[1]/"assets"
    section.header_distance=section.footer_distance=Mm(9)
    for kind,part in (("header",section.header),("footer",section.footer)):
        template=parse_xml((assets/f"student-{kind}.xml").read_bytes())[0]
        if kind=="header" and short:
            template.xpath("./w:r/w:t")[0].text=short
        paragraph=part.paragraphs[0]._p
        paragraph.getparent().replace(paragraph,template)


def model_for(folder):
    """Read only the provider ID of an already authenticated response, never the API request."""
    if folder is None:
        return None
    try:
        data=json.loads((Path(folder)/"audit.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    if (isinstance(data,dict) and data.get("provider")=="upstage" and
            data.get("transport")=="upstage-chat" and data.get("variant")==solar.EFFORT
            and solar.accepts_model(data.get("model"))):
        return data["model"]
    return None


def entries(response_model=None):
    details = json.loads(FILE.read_text(encoding="utf-8-sig"))
    cfg = solar.contract()
    models = details["research_and_skill_history"]
    if len(models)!=4 or not all(isinstance(r,str) and r.strip() for r in models):
        raise ValueError("Missing project agent history")
    model=cfg["model_id"]
    if response_model and solar.accepts_model(response_model) and response_model!=model:
        model+=" (response "+response_model+")"
    return [TITLE, *models, WRITER, details["reference_environment"],
            f"Upstage {cfg['author_model']} · {model} · reasoning {cfg['reasoning_effort'].upper()}",
            PROMPT, details["user_prompt"], "English translation: "+details["prompt_translation"]]


def _reported(text):
    match=re.search(r"\(response (solar-mini-4-5-\d{6})\)",text)
    return match[1] if match else None


def allowed(event):
    return (len(event)==2 and event[0]=="RECORD" and isinstance(event[1],str)
            and event[1] in entries(_reported(event[1])))


def validate(values):
    values=list(values)
    if values!=entries(next((_reported(v) for v in values if _reported(v)),None)):
        raise ValueError("Incomplete, modified or duplicated generation record")


def include(lines,response_model=None):
    """Attach the log after the correction table and its interpretation, once."""
    start = next((i for i,b in enumerate(lines) if b[0]=="TABLE" and
                  (b[1]=="analysis_corrections" or "experiment/tables/analysis_corrections.csv" in b[1])),None)
    if start is None:
        # A review copy may be missing a mandatory display.
        at = next((i for i,b in enumerate(lines) if b==("H","References")),len(lines))
    else:
        at=start+1
        while at<len(lines) and lines[at][0] in ("ROW","P"):
            at+=1
    return [*lines[:at], *(("RECORD",value) for value in entries(response_model)), *lines[at:]]


def append_paragraph(doc,text):
    """Only preset labels and the owner's exact quote use this style."""
    from docx.enum.style import WD_STYLE_TYPE
    from docx.shared import Pt, RGBColor
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    fields=entries(_reported(text))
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
    if text==fields[-2]:
        props.find(qn("w:rFonts")).set(qn("w:eastAsia"),"Malgun Gothic")
    return p
