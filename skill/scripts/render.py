import json
import os
import re
import sys
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Mm, Pt

from display_layout import (add_caption, add_picture, add_table, body_height,
                            compact_decision, ink, layout, style, xml)

from compose import charts, sha, tables
from manuscript import assemble, display_caption, display_key
import generation_record
from closing_sections import event_decision, is_improvements
from reference_numbering import renumber_events


job = Path(sys.argv[1]).resolve()
if "--complete" in sys.argv[2:]:
    from complete_run import preview_events
    lines = preview_events(job)
else:
    lines = assemble(job)
os.chdir(job)
chart_manifest = charts()
table_manifest = tables()

# Start full reports with compact exhibit spacing even when Word cannot run.
# A second pass can use Word line counts and different starting widths.
COMPACT_LAYOUT = os.environ.get("DM_LAYOUT_COMPACT", "").strip() == "1"
TIGHT_SPACING = COMPACT_LAYOUT or "--complete" in sys.argv[2:]
doc = Document()
doc.core_properties.author = "Upstage Solar Mini 4.5"
section = doc.sections[0]
section.page_width = Mm(layout["width_mm"])
section.page_height = Mm(layout["height_mm"])
section.left_margin = section.right_margin = Mm(layout["side_mm"])
section.top_margin = section.bottom_margin = Mm(layout["vertical_mm"])
section._sectPr.find(qn("w:cols")).set(qn("w:num"), "1")

normal = doc.styles["Normal"]
normal.font.name = layout["font"]
normal.font.size = Pt(layout["body_pt"])
for style_name, size in [('Title',layout['title_pt']),('Heading 1',layout['heading_pt']),('Caption',layout['caption_pt'])]:
    doc.styles[style_name].font.size = Pt(size)


def para(*args, **kwargs):
    return style(doc.add_paragraph(), *args, **kwargs)


def reference_url(text):
    patterns = [
        (r"PMID (\d+)", lambda match: "https://pubmed.ncbi.nlm.nih.gov/" + match[1] + "/"),
        (r"GSE\d+", lambda match: "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=" + match[0]),
        (r"PMC\d+", lambda match: "https://pmc.ncbi.nlm.nih.gov/articles/" + match[0] + "/"),
        (r"UPHOPM_H|DPQ_H", lambda match: "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2013/DataFiles/" + match[0] + ".htm"),
    ]
    for pattern, build in patterns:
        match = re.search(pattern, text)
        if match:
            return build(match)
    if "NCT03617926" in text:
        return "https://clinicaltrials.gov/study/NCT03617926"
    if "EFSA 2017 4788" in text:
        return "https://doi.org/10.2903/j.efsa.2017.4788"
    if "NPIC" in text:
        return "https://npic.orst.edu/factsheets/pbogen.html"
    if "MMWR" in text:
        return "https://www.cdc.gov/mmwr/preview/mmwrhtml/mm4922a3.htm"
    return None


figure_count = 0
figure_keys = []
table_count = 0
section_count = 0
pending_table = None


def validate_events(events):
    """Normalize registered tables and reject content outside the display contract."""
    table_keys = set(table_manifest)
    normalized = []
    active_caption = None
    declared_key = None
    active_rows = []
    emitted_tables = set()

    def finish_table():
        if active_caption is None:
            return
        matches=[key for key,rows in table_manifest.items() if active_rows==rows]
        key=declared_key if declared_key in matches else (matches[0] if len(matches)==1 else None)
        if key is None:
            if declared_key in table_keys:
                raise ValueError(f"Rendered rows differ from registered table: {declared_key}")
            raise ValueError("TABLE must match exactly one registered display")
        if key in emitted_tables:
            return
        emitted_tables.add(key)
        normalized.append(("TABLE",display_caption(active_caption, key)))
        normalized.extend(("ROW",*row) for row in active_rows)

    for event in events:
        if not event or not all(isinstance(value, str) for value in event):
            raise ValueError("Invalid render event")
        if event[0]=="RECORD":
            if not generation_record.allowed(event):
                raise ValueError("Unexpected generation metadata")
        elif any(re.search(r"[\uac00-\ud7a3]", value) for value in event):
            raise ValueError("Untranslated Korean text is not allowed in the English report")
        if event[0] == "TABLE":
            finish_table()
            active_caption = event[1]
            declared_key = display_key(event[1],"TABLE")
            active_rows = []
        elif event[0] == "ROW":
            if active_caption is None:
                raise ValueError("ROW must follow a registered TABLE")
            active_rows.append(list(event[1:]))
        else:
            finish_table()
            active_caption = None
            declared_key = None
            active_rows = []
            normalized.append(tuple(event))
    finish_table()
    return normalized


lines=validate_events(lines)
lines, reference_map = renumber_events(lines)


def flush_table():
    global pending_table
    if pending_table is not None:
        add_table(doc, *pending_table, compact_layout=TIGHT_SPACING)
        pending_table = None


# A short closing decision reads as one unit. Leave longer sections free to flow.
last_heading=event_decision(lines)
if last_heading is None:
    last_heading=len(lines)
end=next((i for i in range(last_heading+1,len(lines)) if lines[i][0] in ("H","RECORD")),len(lines))
closing=lines[last_heading+1:end]
short_close=compact_decision(closing)

for position,parts in enumerate(lines):
    kind = parts[0]
    text = parts[-1]
    if kind == "ROW":
        if pending_table is None:
            raise ValueError("ROW must follow TABLE")
        pending_table[1].append(parts[1:])
        continue
    flush_table()
    if kind == "TITLE":
        doc.core_properties.title = text
        para(text, layout["title_pt"], True, ink, 0, 8, 26, True, paragraph_style="Title")
    elif kind == "SHORT":
        generation_record.apply_page_furniture(section, text)
    elif kind == "P":
        # Avoid a heading stranded with only a short opening line at page end.
        lead = (position > 0 and lines[position-1][0] == "H" and len(text)<180
                and position+1 < len(lines) and lines[position+1][0] == "P")
        decision_line = short_close and last_heading < position < end
        p = para(text, color=ink, keep=lead or (decision_line and position+1 < end))
        # Long body paragraphs may flow with widow/orphan protection. Keep
        # the start of the interpretation attached to the preceding caption.
        reflection = (position > 0 and lines[position-1][0] == "H"
                      and is_improvements(lines[position-1][1]) and len(text)<1050)
        # Keep a compact takeaway with its visual. Let longer explanations
        # flow with widow protection, preserving every authored sentence.
        follows_visual = position > 0 and lines[position-1][0] in ("FIG","ROW","END")
        compact_takeaway = follows_visual and body_height(text) <= 4*layout["line_pt"] + layout["after_pt"]
        if len(text)>225 and not (decision_line or reflection or compact_takeaway):
            p.paragraph_format.keep_together = False
    elif kind == "H":
        section_count += 1
        if text.strip().lower() == "references":
            para(text, layout["reference_pt"], True, ink, 8, 6, layout["line_pt"], True)
        else:
            para(text, layout["heading_pt"], True, ink, 8 if section_count == 1 else 3, 5 if TIGHT_SPACING else 10, 20, True,
                 paragraph_style="Heading 1")
    elif kind == "TABLE":
        table_count += 1
        pending_table = [text, [], table_count]
    elif kind == "END":
        pass
    elif kind == "FIG":
        figure_count += 1
        key = parts[1]
        if key not in chart_manifest:
            raise ValueError(f"Unknown chart key: {key}")
        path = Path("charts") / (key + ".png")
        if not path.exists() or sha(path) != chart_manifest[key]["sha256"]:
            raise ValueError(f"Chart verification failed: {key}")
        add_picture(doc, str(path), key, compact_layout=COMPACT_LAYOUT, tight_spacing=TIGHT_SPACING)
        figure_keys.append(key)
        add_caption(doc, "Figure", figure_count, text, compact_layout=TIGHT_SPACING)
    elif kind == "RECORD":
        generation_record.append_paragraph(doc,text)
    elif kind == "REF":
        paragraph = para(text, layout["reference_pt"], False, "16596D", 0, 0 if TIGHT_SPACING else 2, layout["line_pt"])
        # Keep the bracketed reference number visible when an entry wraps.
        paragraph.paragraph_format.left_indent = Mm(6.5)
        paragraph.paragraph_format.first_line_indent = Mm(-6.5)
        paragraph.paragraph_format.keep_together = True
        url = reference_url(text)
        if url:
            from docx.opc.constants import RELATIONSHIP_TYPE as RT
            link = xml(paragraph._p, "hyperlink")
            link.set(qn("r:id"), paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True))
            link.append(paragraph.runs[0]._r)
    else:
        raise ValueError(parts)

flush_table()
# A second layout may share verified inputs, never the first layout's output files.
output = Path.cwd()
if "--layout-output" in sys.argv[2:]:
    output = Path(sys.argv[sys.argv.index("--layout-output")+1]).resolve()
    if output.parent != job or not output.is_dir():
        raise ValueError("Layout workspace must be a child of this job")
counts = None
if COMPACT_LAYOUT and (job/"pagination.json").is_file():
    measures = json.loads((job/"pagination.json").read_text(encoding="utf8"))
    counts = measures.get("body_lines") or None
fitted = False
if figure_keys:
    from page_fit import fit_displays, restore_comparison_spacing
    try:
        if COMPACT_LAYOUT and counts:
            restore_comparison_spacing(doc, measures)
        fitted = fit_displays(doc, counts, figure_keys)
    except (TypeError, AttributeError, KeyError, IndexError, ValueError, OSError) as exc:
        print("Optional exhibit sizing skipped:", type(exc).__name__)
target = output / "pending.docx"
if target.exists():
    raise FileExistsError(target)
doc.save(target)
(output / "render.json").write_text(json.dumps({
    "sha256": sha(target),
    "figures": figure_count,
    "tables": table_count,
    "sections": section_count,
    "layout_mode": "compact" if COMPACT_LAYOUT else "standard",
    "measured_fit": fitted and counts is not None,
    "initial_fit": fitted and counts is None,
    "reference_map": {str(stable): visible for stable, visible in reference_map.items()},
}, indent=2), encoding="utf8")
