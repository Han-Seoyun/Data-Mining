"""Typeset the project owner's disclosures separately from the Solar manuscript."""
import json
import re
from pathlib import Path
import solar

FILE = Path(__file__).resolve().parents[1]/"references/contract/generation_record.json"
STYLE = "Reproduction record"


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
    tools = [entry.split(" · ", 1) for entry in models]
    if any(len(pair) != 2 for pair in tools):
        raise ValueError("Missing project agent or model")
    history = [name + " (" + values + ")" for name, values in tools]
    return [
        "The author reported using " + ", ".join(history[:-1]) + ", and " + history[-1] +
        " for analysis and skill development. The reference environment was " +
        details["reference_environment"] + ". The report model was " +
        f"Upstage {cfg['author_model']} · {model} with reasoning {cfg['reasoning_effort'].upper()}. " +
        "The original request was “" + details["user_prompt"] + "” " +
        "(“" + details["prompt_translation"] + "”)"
    ]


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
    """Keep the disclosure separate from the scientific closing paragraph."""
    at = next((i for i,b in enumerate(lines) if b[0]=="H" and b[1].strip().casefold()=="references"),len(lines))
    return [*lines[:at], ("RECORD",entries(response_model)[0]), *lines[at:]]


def validate_document(doc):
    paragraphs = doc.paragraphs
    indices = [i for i,p in enumerate(paragraphs) if p.style.name==STYLE]
    validate(paragraphs[i].text for i in indices)
    refs = next((i for i,p in enumerate(paragraphs) if p.text.strip().casefold()=="references"),len(paragraphs))
    if indices != [refs-1]:
        raise ValueError("Generation record must follow the closing text and precede References")


def append_paragraph(doc,text):
    """One disclosure paragraph, with the exact Korean request and its translation."""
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
    fmt.space_before=Pt(3)
    fmt.space_after=Pt(6)
    fmt.line_spacing=Pt(15)
    fmt.keep_together=True
    fmt.keep_with_next=False
    fmt.widow_control=True
    run=p.add_run(text)
    run.bold=False
    run.font.size=Pt(11)
    run.font.name="Calibri"
    run.font.color.rgb=RGBColor.from_string("152A3F")
    props=run._r.get_or_add_rPr()
    size=OxmlElement("w:szCs")
    size.set(qn("w:val"),"22")
    props.append(size)
    props.find(qn("w:rFonts")).set(qn("w:eastAsia"),"Malgun Gothic")
    return p
