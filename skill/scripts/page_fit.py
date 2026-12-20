"""Fit displays before Word starts and refine from Word line measurements when available."""
from functools import lru_cache

from docx.shared import Mm, Pt
from docx.table import Table
from display_layout import cell_font


@lru_cache(maxsize=8192)
def _width(word, bold):
    return cell_font(bold).getlength(word) / 44


def _lines(paragraph, width):
    """Simulate Calibri wrapping in points. Preserve explicit line breaks in captions/cells."""
    occupied, count = 0, 1
    for run in paragraph.runs:
        bold = bool(run.bold)
        pt = run.font.size.pt if run.font.size else 11
        for index, part in enumerate(run.text.split("\n")):
            if index:
                occupied = 0
                count += 1
            for word in part.split():
                length = _width(word, bold) * pt
                space = _width(" ", bold) * pt if occupied else 0
                if occupied and occupied + space + length > width:
                    occupied, space = 0, 0
                    count += 1
                occupied += space + length
    return count


def table_lines(table):
    return sum(max(_lines(cell.paragraphs[0], max(10, cell.width.pt - 11))
                   for cell in row.cells) for row in table.rows)


def estimate_blocks(document):
    """A planning estimate only. Never pass it off as a rendered Word page count."""
    section = document.sections[0]
    width = section.page_width.pt - section.left_margin.pt - section.right_margin.pt
    sizes = []
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            sizes.append(table_lines(block))
        elif block.text.strip().casefold() == "references":
            return sizes
        else:
            sizes.append(_lines(block, width * .99))
    return []


def restore_comparison_spacing(document, measures):
    """Use normal cell padding for prose-heavy decisions when Word found room."""
    gaps = {row["page"]: row["bottom_whitespace_mm"] for row in measures.get("page_metrics", [])}
    tables = list(document.tables)
    for item in measures.get("visual_flow", []):
        if item.get("key") != "candidate_decisions" or not item.get("interpretation_same_page"):
            continue
        if item["page"] != item["start_page"] or gaps.get(item["page"], 0) <= 50:
            continue
        for table in tables:
            if [c.text for c in table.rows[0].cells] != [
                    "Pair", "Nodes", "Rank", "Seven-study match", "Decision evidence"]:
                continue
            if len(table.rows) * 7 > (gaps[item["page"]] - 15) * 72 / 25.4:
                continue
            for row in table.rows:
                for cell in row.cells:
                    fmt = cell.paragraphs[0].paragraph_format
                    fmt.space_before, fmt.space_after = Pt(3), Pt(6)
            return True
    return False


def measure_blocks(document, word):
    """Capture anonymous line counts up to References. No manuscript text is logged."""
    paragraphs = word.Paragraphs
    pos = 1
    sizes = []
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            # The Word story includes an additional end-of-row marker per row.
            rows = len(block.rows)
            first = paragraphs.Item(pos).Range
            pos += rows * (len(block.columns) + 1)
            after = paragraphs.Item(pos).Range
            fmt = block.cell(0, 0).paragraphs[0].paragraph_format
            padding = rows * (fmt.space_before.pt + fmt.space_after.pt)
            height = after.Information(6) - first.Information(6)
            # A multi-page table has no single vertical coordinate difference.
            # Retain the remaining Word measurements and estimate just this grid.
            if first.Information(3) != after.Information(3) or height <= padding:
                sizes.append(table_lines(block))
            else:
                sizes.append(max(rows, round((height - padding) / 15)))
        else:
            if block.text.strip().casefold() == "references":
                break
            lines = paragraphs.Item(pos).Range.ComputeStatistics(1)  # wdStatisticLines
            if lines < 1:
                return []
            sizes.append(lines)
            pos += 1
    return sizes


def plan_pages(units, capacity, penalties):
    """Find low-gap breaks for ordered (height, shrinkable, expandable) groups in points."""
    best = {0: (0, [])}
    for start in range(len(units)):
        if start not in best:
            continue
        height = shrink = grow = 0
        for end in range(start + 1, len(units) + 1):
            h, down, up = units[end - 1]
            height += h
            shrink += down
            grow += up
            if height - shrink > capacity:
                break
            # Leave room for the references to follow the last body paragraph.
            target = capacity - height
            change = min(target, grow if end < len(units) else 0)
            gap = target - change if end < len(units) else 0
            score = (best[start][0] + 180 + penalties.get(end, 0)
                     + (gap / 12) ** 2 + max(0, -change) / 8)
            if end not in best or score < best[end][0]:
                best[end] = score, best[start][1] + [(start, end, change)]
    return best.get(len(units), (0, []))[1]


def fit_displays(doc, counts, keys=None):
    """Fit within the original margins. Word still makes the final page breaks."""
    estimated = counts is None
    if estimated:
        counts = estimate_blocks(doc)
    if not counts or any(type(n) is not int or n < 1 for n in counts):
        return False
    if keys is not None and len(keys) != len(doc.inline_shapes):
        return False
    blocks = list(doc.iter_inner_content())
    if len(counts) >= len(blocks) or getattr(blocks[len(counts)], "text", "").strip().casefold() != "references":
        return False
    shapes = iter(zip(doc.inline_shapes, keys or [""] * len(doc.inline_shapes)))
    groups, adjustments, penalties = [], [], {}
    height = shrink = grow = 0
    sizing = []
    in_comparison = False
    for block, lines in zip(blocks, counts):
        if isinstance(block, Table):
            fmt = block.cell(0, 0).paragraphs[0].paragraph_format
            padding = fmt.space_before.pt + fmt.space_after.pt
            height += lines * 15 + len(block.rows) * padding + 3
            if in_comparison:
                penalties[len(groups)] = 85
            in_comparison = False
            continue
        fmt = block.paragraph_format
        if block._p.xpath(".//w:drawing"):
            shape, key = next(shapes)
            h, width = shape.height.pt, shape.width.mm
            # Allow a narrow band per display, not an arbitrary percentage of
            # a previously shrunken picture. Preserve fine print in dense panels.
            minimum = min(width, {
                "priority_coverage": 144, "network48": 139, "audit5_comparison": 128,
                "priority_ranks": 145, "priority_network": 152, "priority_assays": 145,
                "priority_interactions": 155, "priority_sensitivity": 143,
                "audit5_bridge": 131, "audit5_mental": 135, "priority_geo": 164,
                "priority_human": 164, "priority_survey": 156,
            }.get(key, max(128, width*.94)))
            down = h * (1 - minimum / width)
            up = max(0, h * (170 / width - 1))
            sizing.append((shape, down, up))
            height += h + fmt.space_after.pt + 1
            shrink += down
            grow += up
            in_comparison = True
            continue
        height += lines * fmt.line_spacing.pt + fmt.space_after.pt
        if block.style.name.startswith("Heading"):
            height += max(0, fmt.space_before.pt - 6)
            in_comparison = False
        elif block.style.name == "Title":
            height += 5  # Word's title rule and spacing.
        if fmt.keep_with_next:
            continue
        # Where Word can actually wrap a paragraph, allow only a short
        # continuation. Reserve at least two lines on either side of the break.
        if fmt.keep_together is False and lines >= 4:
            carry = (lines - 2) * fmt.line_spacing.pt + fmt.space_after.pt
            groups.append((height - carry, shrink, grow))
            adjustments.append(sizing)
            penalties[len(groups)] = 110
            height, shrink, grow, sizing = carry, 0, 0, []
            for _ in range(lines - 4):
                groups.append((fmt.line_spacing.pt, 0, 0))
                adjustments.append([])
                penalties[len(groups)] = 110
                height -= fmt.line_spacing.pt
        groups.append((height, shrink, grow))
        adjustments.append(sizing)
        height = shrink = grow = 0
        sizing = []
    section = doc.sections[0]
    capacity = section.page_height.pt - section.top_margin.pt - section.bottom_margin.pt
    pages = plan_pages(groups, capacity - (17 if estimated else 10), penalties)
    for start, end, amount in pages:
        available = sum(group[1 if amount < 0 else 2] for group in groups[start:end])
        if not available or not amount:
            continue
        for entries in adjustments[start:end]:
            for shape, down, up in entries:
                delta = amount * (down if amount < 0 else up) / available
                scale = 1 + delta / shape.height.pt
                shape.width, shape.height = Mm(shape.width.mm * scale), Pt(shape.height.pt + delta)
    return bool(pages)
