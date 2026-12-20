"""One DOCX display layout for verified manuscripts and recoverable fragments."""
import json
import math
import os
import re
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageFont
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

layout = json.loads((Path(__file__).resolve().parents[1] / "assets/layout.json").read_text(encoding="utf8"))

ink = "152A3F"
accent = "126B70"
muted = "415264"


def xml(parent, tag, **attrs):
    element = OxmlElement("w:" + tag)
    for key, value in attrs.items():
        element.set(qn("w:" + key), str(value))
    parent.append(element)
    return element


def style(paragraph, text, size=layout["body_pt"], bold=False, color=ink, before=layout["before_pt"], after=layout["after_pt"],
          line=layout["line_pt"], keep=False, font=layout["font"], paragraph_style="Normal"):
    paragraph.style = paragraph_style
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


@lru_cache(maxsize=2)
def cell_font(bold):
    filename = "calibrib.ttf" if bold else "calibri.ttf"
    windows = os.getenv("WINDIR") or os.getenv("SystemRoot")
    if windows:
        try:
            return ImageFont.truetype(str(Path(windows) / "Fonts" / filename), 44)
        except OSError:
            pass
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", 44)
    except OSError:
        return ImageFont.load_default(size=44)


def body_height(text):
    """Estimate wrapped 11 pt line height to choose Word keep flags only."""
    font = cell_font(False)
    width = (layout["width_mm"]-2*layout["side_mm"]) * 72/25.4 * 44/layout["body_pt"]
    # Reserve room for word wrapping. Very long text must remain free to paginate.
    lines = sum(max(1,math.ceil(font.getlength(line)/(width*0.94)))
                for line in text.splitlines())
    return lines * layout["line_pt"] + layout["after_pt"]


def compact_decision(blocks):
    """Keep a decision together when it fits comfortably in part of a page."""
    if not blocks or any(b[0]!="P" for b in blocks):
        return False
    printable = (layout["height_mm"]-2*layout["vertical_mm"]) * 72/25.4
    return sum(body_height(b[1]) for b in blocks) <= printable * 0.55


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
            pattern = r"(?:rank\s*)?([0-9]+)(?:/[0-9]+)?" if rank else r"([0-9]+)"
            match = re.match(pattern, token, re.I)
            if not match:
                continue
            group = row[rows[0].index("Sources")] if "Sources" in rows[0] else ""
            by_source.setdefault(group, {})[i] = int(match.group(1))
        for values in by_source.values():
            if len(set(values.values())) > 1:
                target = min(values.values()) if rank else max(values.values())
                result.update((i, col) for i, n in values.items()
                              if n > 0 and (name == "BH hits" or n == target))
    return result


def emphasize_primary_metric(paragraph, text):
    """Color the decisive number in a mixed result cell, preserving all text."""
    match = re.search(r"(?<![\w.])\d+(?:/\d+)?", text)
    if not match or match.span() == (0, len(text)):
        return
    original = paragraph.runs[0]
    paragraph._p.remove(original._r)
    for start, end, marked in ((0, match.start(), False),
                               (match.start(), match.end(), True),
                               (match.end(), len(text), False)):
        if start == end:
            continue
        run = paragraph.add_run(text[start:end])
        run.font.size = Pt(11)
        run.font.name = layout["font"]
        run.font.bold = marked
        run.font.color.rgb = RGBColor.from_string("B42318" if marked else ink)
        xml(run._r.get_or_add_rPr(), "szCs", val=22)


def nowrap_metric(value, width):
    """Keep a short numeric result together without changing its text."""
    text = str(value).strip()
    if len(text) > 48:
        return False
    metric = re.fullmatch(r"[-+−0-9.,% /]+(?:to [-+−0-9.]+)?", text)
    interval = re.search(
        r"(?:\bCI\b|\bq\s*=|\bp\s*=|\bOR\b|\bβ\s*=).*[-+−]?\d", text, re.I)
    if not (metric or interval):
        return False
    # Do not force an overlong cell past its measured column. The small
    # allowance covers Word's difference from Pillow's glyph metrics.
    measured = cell_font(False).getlength(text) * 25.4 / 288 + 5
    return measured <= width + 2


def caption_view(text):
    """Keep a standalone Solar title visible and preserve its full description in Word."""
    # Only a single trailing cluster may apply to the whole display. Never move
    # a study citation from one sentence to a different claim.
    match = re.fullmatch(
        r"(?P<title>[^.?!\[\]\n]+)(?P<stop>[.?])\s+"
        r"(?P<detail>[^\[\]\n]+?)\s+(?P<refs>\[\d+\](?:\s*\[\d+\])*)\."
        r"(?P<source>  \(Source: experiment/[^)]+\))", text)
    if not match:
        return text, None
    title, detail = match["title"], match["detail"]
    if not 2 <= len(title.split()) <= 14 or len(detail.split()) < 7:
        return text, None
    # Do not detach a result from its qualification, unit, or abbreviation.
    if (re.search(r"\b(?:e\.g|i\.e|al|vs|Dr|Fig|[A-Z])$", title)
            or re.search(r"[<>=%]|\b(?:is|are|was|were|found|showed|differed|increased|decreased)\b",
                         title, re.I)
            or re.match(r"(?:but|however|except|unless|although|only|yet|whereas|instead)\b",
                        detail, re.I)):
        return text, None
    question = "?" if match["stop"] == "?" else ""
    return (f"{title}{question} {match['refs']}.{match['source']}",
            text[:match.start("source")])


def add_caption(doc, label, number, text, *, compact_layout=False):
    short, description = caption_view(text)
    if description:
        if label == "Figure" and len(doc.inline_shapes):
            doc.inline_shapes[-1]._inline.docPr.set("descr", description)
            text = short
        elif label == "Table" and doc.tables:
            xml(doc.tables[-1]._tbl.tblPr, "tblDescription", val=description)
            text = short
    locator=re.search(
        r"\s+(\((?:Source:\s*experiment/[^)]+|experiment/display_sources\.csv\s*·\s*[A-Za-z0-9_-]+)\))\s*$",
        text,re.I)
    visible=text[:locator.start()].rstrip() if locator else text
    caption_after = 4 if compact_layout else 6
    p = style(doc.add_paragraph(), f"{label} {number}. {visible}", layout["caption_pt"], False, accent, 2 if compact_layout else 3,
             caption_after, 12, True,
             paragraph_style="Caption")
    if locator:
        # Keep the source prefix with its path. A Word line break inside the
        # existing paragraph leaves the verified text and locator unchanged.
        available = (layout["width_mm"] - 2*layout["side_mm"]) * 72 / 25.4
        title_pt = cell_font(False).getlength(p.text) * layout["caption_pt"] / 44
        locator_pt = cell_font(True).getlength("  " + locator[1]) * 8 / 44
        if title_pt < available and title_pt + locator_pt > available - 3:
            p.runs[0].add_break()
        run=p.add_run("  "+locator[1])
        run.font.size=Pt(8)
        run.font.name=layout["font"]
        run.font.color.rgb=RGBColor.from_string(muted)
        xml(run._r.get_or_add_rPr(),"szCs",val=16)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER


def add_table(doc, caption, rows, number, *, compact_layout=False):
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
    if list(rows[0][:3]) == ["Pair", "Matched AIDs", "Retained AIDs"]:
        # Word wraps each AID heading at the space. Transfer only the unused
        # width above the actual header words and numeric cell widths.
        for index in (1, 2):
            words = [cell_font(True).getlength(word) for word in rows[0][index].split()]
            values = [cell_font(False).getlength(str(r[index])) for r in rows[1:]]
            needed = max(words + values) * 25.4 / 288 + 5
            spare = max(0, widths[index] - needed)
            widths[index] -= spare
            widths[0] += spare
    if list(rows[0]) in (["Study", "Exposure contrast", "Outcome", "Estimate or count"],
                         ["Source", "Comparison", "Outcome", "Result"]):
        # Leave room for the entire confidence interval and the longer outcome names.
        widths = [32, 44, 46, 49]
    if list(rows[0]) == ["Pair", "Nodes", "Rank", "Seven-study match", "Decision evidence"]:
        # Keep the decision fields readable at 11 pt. The two metrics remain
        # compact while the comparison and evidence columns carry prose.
        widths = [38, 18, 19, 39, 57]
    # Estimate height from the measured cell text, not just the row count.
    # Long prose tables can flow to the next page under their repeated header.
    height = sum(9 + 15 * max(
        sum(max(1, math.ceil(cell_font(i == 0).getlength(line) * 25.4 /
                             (288 * max(1, width - 5)))) for line in str(val).split("\n"))
        for width,val in zip(widths,values)) for i,values in enumerate(rows))
    # Moderately tall tables often fit together if extra cell padding is
    # reduced. Body paragraphs retain their fixed 3/6 pt spacing throughout.
    comparison = (rows[0][0] in {"Pitfall", "Study"} or
                  {"Genes","Terms","Nodes","Rank"} <= set(rows[0]))
    tight_cells = 315 < height <= 420
    # Preserve the table grid and breathing room when fitting neighbouring figures.
    before, after = ((0,0) if compact_layout else (1,1)) if comparison else (2,2) if tight_cells else (3,6)
    if compact_layout and not comparison:
        before, after = 1, 1
    # Keep a short source index intact. Longer tables still flow by whole rows.
    clinical_series = (list(rows[0]) in (["Source", "Comparison", "Outcome", "Result"],
                                        ["Study", "Exposure contrast", "Outcome", "Estimate or count"])
                       and len(rows) >= 8)
    if compact_layout and clinical_series:
        # Independent clinical reports can continue under a repeated header.
        # Keep at least two observations on each side of each page boundary.
        before, after = 2, 2
    if list(rows[0]) == ["Pair", "Nodes", "Rank", "Seven-study match", "Decision evidence"]:
        # A full paragraph's 3/6 pt gaps per row formerly pushed the entire
        # next evidence map onto another page. Keep the 11 pt cell text.
        before, after = (1, 1) if compact_layout else (2, 2)
    elif len(rows) >= 8 and not compact_layout and not comparison:
        before, after = 2, 2
    keep_table = height <= 420 and not (compact_layout and clinical_series)
    for column, width in zip(table.columns, widths):
        column.width = Mm(width)
    for row_index, values in enumerate(rows):
        row = table.add_row()
        xml(row._tr.get_or_add_trPr(), "cantSplit")
        if row_index == 0:
            xml(row._tr.get_or_add_trPr(), "tblHeader")
        for index, (cell, value) in enumerate(zip(row.cells, values)):
            cell.width = Mm(widths[index])
            if row_index and nowrap_metric(value, widths[index]):
                xml(cell._tc.get_or_add_tcPr(), "noWrap")
            fill = ink if row_index == 0 else ("E6F2F1" if row_index % 2 else "F2F6F8")
            xml(cell._tc.get_or_add_tcPr(), "shd", fill=fill)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            marked = (row_index, index) in highlights
            color = "FFFFFF" if not row_index else ("B42318" if marked else ink)
            p = style(cell.paragraphs[0], str(value), 11, not row_index or marked,
                      color, before, after, 15,
                      row_index < (3 if clinical_series else 2) or row_index >= len(rows)-2 or
                      keep_table)
            # Let Word break *before* a confidence interval, never at its range dash.
            # An explicit word-processing break keeps the original w:t spans intact.
            if (not marked and row_index and rows[0][index] in ("Estimate or count", "Result")
                    and re.search(r" \([−-]?\d+\.\d+–[−-]?\d+\.\d+\)$", str(value))):
                pos=value.rindex("(")
                p.runs[0].text=value[:pos]+"\n"+value[pos:]
            if marked:
                emphasize_primary_metric(p, str(value))
            if not row_index:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif re.fullmatch(r"[-+−0-9.,% /]+(?:to [-+−0-9.]+)?", str(value)):
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_caption(doc, "Table", number, caption, compact_layout=compact_layout)


def figure_width(path, maximum_width=171, maximum_height=112):
    with Image.open(path) as image:
        width, height = image.size
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid image dimensions: {path}")
    return min(maximum_width, maximum_height * width / height)


def figure_height_limit(key, *, compact_layout=False):
    """Return a stable height cap without changing the figure aspect ratio."""
    normal = {"priority_interactions":156, "priority_network":142, "priority_geo":140, "priority_assays":115,
              "priority_sensitivity":76, "priority_human":163}
    compact = {
        "priority_interactions":152,
        "priority_network":132,
        "priority_geo":140,
        "priority_coverage":96,
        "priority_assays":90,
        "priority_sensitivity":76,
        "priority_human":158,
    }
    return (compact if compact_layout else normal).get(key, 104 if compact_layout else 112)


# Widths in mm, keyed to the source graphic. Dense interval panels retain full width.
FIT_WIDTH = {
    "priority_coverage": 148, "network48": 142, "audit5_comparison": 128,
    "priority_interactions": 170, "priority_ranks": 150, "priority_network": 150, "priority_assays": 150,
    "priority_sensitivity": 149, "audit5_bridge": 131, "audit5_mental": 135,
    "priority_geo": 170, "priority_human": 170, "priority_survey": 165,
}


def add_picture(doc, source, key, *, compact_layout=False, tight_spacing=False):
    """Keep an inline display on a single line and bind it to its caption."""
    limit = figure_height_limit(key, compact_layout=compact_layout)
    maximum = FIT_WIDTH.get(key, 170) if compact_layout else 170
    width = figure_width(source, maximum_width=maximum, maximum_height=limit)
    if hasattr(source, "seek"):
        source.seek(0)
    tight = compact_layout or tight_spacing
    picture = style(doc.add_paragraph(), "", 11, False, ink, 3 if tight else 6,
                    2 if tight else 3, 0, True)
    picture.alignment = WD_ALIGN_PARAGRAPH.CENTER
    picture.add_run().add_picture(source, width=Mm(width))
