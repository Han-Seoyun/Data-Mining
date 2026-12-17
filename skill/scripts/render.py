import json
import math
import os
import re
import sys
from pathlib import Path

from PIL import Image, ImageFont
from functools import lru_cache
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_TAB_ALIGNMENT, WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from compose import charts, sha, tables
from manuscript import assemble, display_caption


job = Path(sys.argv[1]).resolve()
if "--complete" in sys.argv[2:]:
    from complete_run import preview_events
    lines = preview_events(job)
else:
    lines = assemble(job)
os.chdir(job)
chart_manifest = charts()
table_manifest = tables()

layout = json.loads((Path(__file__).resolve().parents[1] / "assets/layout.json").read_text(encoding="utf8"))
doc = Document()
doc.core_properties.author = "Upstage Solar Mini 4.5"
section = doc.sections[0]
section.page_width = Mm(layout["width_mm"])
section.page_height = Mm(layout["height_mm"])
section.left_margin = section.right_margin = Mm(layout["side_mm"])
section.top_margin = section.bottom_margin = Mm(layout["vertical_mm"])
section.header_distance = section.footer_distance = Mm(9)
section._sectPr.find(qn("w:cols")).set(qn("w:num"), "1")

ink = "152A3F"
accent = "126B70"
muted = "415264"
normal = doc.styles["Normal"]
normal.font.name = layout["font"]
normal.font.size = Pt(layout["body_pt"])
for style_name, size in [('Title',layout['title_pt']),('Heading 1',layout['heading_pt']),('Caption',layout['caption_pt'])]:
    doc.styles[style_name].font.size = Pt(size)


def xml(parent, tag, **attrs):
    element = OxmlElement("w:" + tag)
    for key, value in attrs.items():
        element.set(qn("w:" + key), str(value))
    parent.append(element)
    return element


def style(paragraph, text, size=layout["body_pt"], bold=False, color=ink, before=layout["before_pt"], after=layout["after_pt"],
          line=layout["line_pt"], keep=False, font=layout["font"], paragraph_style="Normal"):
    paragraph.style = doc.styles[paragraph_style]
    formatting = paragraph.paragraph_format
    formatting.space_before = Pt(before)
    formatting.space_after = Pt(after)
    formatting.line_spacing = Pt(line) if line else 1.0
    formatting.keep_with_next = keep
    formatting.keep_together = True
    formatting.widow_control = True
    run = paragraph.add_run(text)
    run.font.size = Pt(size)
    run.font.name = font
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)
    xml(run._r.get_or_add_rPr(), "szCs", val=size * 2)
    return paragraph


def rule(paragraph, side):
    xml(xml(paragraph._p.get_or_add_pPr(), "pBdr"), side,
        val="single", sz=6, space=4, color="78ACAC")


def para(*args, **kwargs):
    return style(doc.add_paragraph(), *args, **kwargs)


@lru_cache(maxsize=2)
def cell_font(bold):
    filename = "calibrib.ttf" if bold else "calibri.ttf"
    windows = os.getenv("WINDIR") or os.getenv("SystemRoot")
    if windows:
        try:
            return ImageFont.truetype(str(Path(windows) / "Fonts" / filename), 44)
        except OSError:
            pass
    return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", 44)


def column_widths(rows, total=171):
    # Measure 11 pt at 4x resolution, including horizontal cell padding.
    minimum, preferred = [], []
    for column in zip(*rows):
        lengths, tokens = [], []
        for i, value in enumerate(column):
            font = cell_font(i == 0)
            for line in str(value).splitlines() or [""]:
                lengths.append(font.getlength(line))
                # A DOI or URL is allowed to wrap.  Letting one unbroken token
                # claim most of the page made evidence tables unreadable.
                tokens.extend(min(font.getlength(t), font.getlength("M" * 24))
                              for t in line.split())
        scale = 25.4 / (72 * 4)
        minimum.append(max(12, max(tokens, default=0) * scale + 5))
        preferred.append(max(minimum[-1], min(max(lengths) * scale + 6, 85)))
    if sum(preferred) <= total:
        return preferred
    if sum(minimum) >= total:
        return [total * v / sum(minimum) for v in minimum]
    fraction = (total - sum(minimum)) / (sum(preferred) - sum(minimum))
    return [lo + fraction * (hi - lo) for lo, hi in zip(minimum, preferred)]


def highlighted_cells(rows):
    # Only prespecified comparisons. Never infer significance from a large estimate.
    result = set()
    for col, name in enumerate(rows[0]):
        if name not in ("Product records", "Shared CTD genes", "BH hits", "Nodes", "Rank", "Fixed rank"):
            continue
        rank = name in ("Rank", "Fixed rank")
        # Compare numerators within the same source scenario. A rank of 1/12
        # and a rank of 1/20 are each a first place in their own cohort.
        by_source = {}
        for i, row in enumerate(rows[1:], 1):
            token = str(row[col])
            if not re.fullmatch(r"[0-9]+(?:/[0-9]+)?" if rank else r"[0-9]+", token):
                continue
            group = row[rows[0].index("Sources")] if "Sources" in rows[0] else ""
            by_source.setdefault(group, {})[i] = int(token.split("/")[0])
        for values in by_source.values():
            if len(set(values.values())) > 1:
                target = min(values.values()) if rank else max(values.values())
                result.update((i, col) for i, n in values.items()
                              if n > 0 and (name == "BH hits" or n == target))
    return result


def add_caption(label, number, text):
    p = para(f"{label} {number}. {text}", layout["caption_pt"], False, accent, 3, 7, 12, True,
             paragraph_style="Caption")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER


def add_table(caption, rows, number):
    if not rows:
        raise ValueError("A TABLE must be followed by at least one ROW")
    columns = len(rows[0])
    if not columns or any(len(row) != columns for row in rows):
        raise ValueError("Every ROW in a table must have the same number of columns")
    highlights = highlighted_cells(rows)
    table = doc.add_table(rows=0, cols=columns)
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    widths = column_widths(rows)
    # Estimate height from the measured cell text, not just the row count.
    # Long prose tables can flow to the next page under their repeated header.
    height = sum(9 + 15 * max(
        sum(max(1, math.ceil(cell_font(i == 0).getlength(line) * 25.4 /
                             (288 * max(1, width - 5)))) for line in str(val).split("\n"))
        for width,val in zip(widths,values)) for i,values in enumerate(rows))
    # Moderately tall tables often fit together if extra cell padding is
    # reduced. Body paragraphs retain their fixed 3/6 pt spacing throughout.
    tight_cells = 315 < height <= 420
    compact = height <= 420
    for column, width in zip(table.columns, widths):
        column.width = Mm(width)
    for row_index, values in enumerate(rows):
        row = table.add_row()
        xml(row._tr.get_or_add_trPr(), "cantSplit")
        if row_index == 0:
            xml(row._tr.get_or_add_trPr(), "tblHeader")
        for index, (cell, value) in enumerate(zip(row.cells, values)):
            cell.width = Mm(widths[index])
            fill = ink if row_index == 0 else ("E6F2F1" if row_index % 2 else "F2F6F8")
            xml(cell._tc.get_or_add_tcPr(), "shd", fill=fill)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            marked = (row_index, index) in highlights
            color = "FFFFFF" if not row_index else ("B42318" if marked else ink)
            p = style(cell.paragraphs[0], str(value), 11, not row_index or marked,
                      color, 2 if tight_cells else 3, 2 if tight_cells else 6, 15,
                      compact or row_index < 2 or row_index >= len(rows)-2)
            if not row_index:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif re.fullmatch(r"[-+−0-9.,% /]+(?:to [-+−0-9.]+)?", str(value)):
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_caption("Table", number, caption)


def figure_width(path, maximum_width=171, maximum_height=112):
    with Image.open(path) as image:
        width, height = image.size
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid image dimensions: {path}")
    return min(maximum_width, maximum_height * width / height)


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
        if any(re.search(r"[\uac00-\ud7a3]", value) for value in event):
            raise ValueError("Untranslated Korean text is not allowed in the English report")
        if event[0] == "TABLE":
            finish_table()
            match = re.search(r"experiment/display_sources\.csv\s*[·:]\s*([A-Za-z0-9_-]+)", event[1])
            active_caption = event[1]
            declared_key = match.group(1) if match else None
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


def flush_table():
    global pending_table
    if pending_table is not None:
        add_table(pending_table[0], pending_table[1], pending_table[2])
        pending_table = None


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
        header = style(section.header.paragraphs[0], text, 9, True, accent, 0, 0, 11)
        rule(header, "bottom")
        footer = style(section.footer.paragraphs[0], text, 9, False, muted, 0, 0, 11)
        rule(footer, "top")
        footer.paragraph_format.tab_stops.add_tab_stop(Mm(170), WD_TAB_ALIGNMENT.RIGHT)
        footer.add_run("\t")
        xml(footer._p, "fldSimple", instr="PAGE")
    elif kind == "P":
        # Avoid a heading stranded with only a short opening line at page end.
        lead = (position > 0 and lines[position-1][0] == "H" and len(text)<180
                and position+1 < len(lines) and lines[position+1][0] == "P")
        p = para(text, color=accent if section_count == 0 else ink, keep=lead)
        # Long body paragraphs may flow with widow/orphan protection. Keep
        # the start of the interpretation attached to the preceding caption.
        if len(text)>225:
            p.paragraph_format.keep_together = False
    elif kind == "H":
        section_count += 1
        if text.strip().lower() == "references":
            para(text, layout["reference_pt"], True, ink, 8, 6, layout["line_pt"], True)
        else:
            para(text, layout["heading_pt"], True, ink, 8 if section_count == 1 else 3, 10, 20, True,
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
        picture = para("", 11, False, ink, 6, 4, 0, True)
        picture.alignment = 1
        picture.add_run().add_picture(str(path), width=Mm(figure_width(path)))
        add_caption("Figure", figure_count, text)
    elif kind == "REF":
        paragraph = para(text, layout["reference_pt"], False, "16596D", 3, 5, layout["line_pt"])
        url = reference_url(text)
        if url:
            from docx.opc.constants import RELATIONSHIP_TYPE as RT
            link = xml(paragraph._p, "hyperlink")
            link.set(qn("r:id"), paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True))
            link.append(paragraph.runs[0]._r)
    else:
        raise ValueError(parts)

flush_table()
target = Path("pending.docx")
if target.exists():
    raise FileExistsError(target)
doc.save(target)
Path("render.json").write_text(json.dumps({
    "sha256": sha(target),
    "figures": figure_count,
    "tables": table_count,
    "sections": section_count,
}, indent=2), encoding="utf8")
