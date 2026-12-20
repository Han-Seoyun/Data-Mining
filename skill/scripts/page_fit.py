"""Use Word line measurements to allocate space to figures, without editing text."""
from docx.shared import Mm, Pt
from docx.table import Table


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
            if first.Information(3) != after.Information(3):
                return []
            fmt = block.cell(0, 0).paragraphs[0].paragraph_format
            padding = rows * (fmt.space_before.pt + fmt.space_after.pt)
            height = after.Information(6) - first.Information(6)
            if height <= padding:
                return []
            sizes.append(round((height - padding) / 15))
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


def fit_displays(doc, counts):
    """Fit within the original margins. Word still makes the final page breaks."""
    if not counts:
        return False
    blocks = list(doc.iter_inner_content())
    if len(counts) >= len(blocks) or getattr(blocks[len(counts)], "text", "").strip().casefold() != "references":
        return False
    shapes = iter(doc.inline_shapes)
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
            shape = next(shapes)
            h, width = shape.height.pt, shape.width.mm
            # Bound reductions, especially for dense networks and survey intervals.
            minimum = min(width, max(128, width * (0.96 if h > 330 else 0.92)))
            down = h * (1 - minimum / width)
            up = max(0, h * (170 / width - 1))
            sizing.append((shape, down, up))
            height += h + 3
            shrink += down
            grow += up
            in_comparison = True
            continue
        height += lines * fmt.line_spacing.pt + fmt.space_after.pt
        if block.style.name.startswith("Heading"):
            height += max(0, fmt.space_before.pt - 6)
            in_comparison = False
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
    pages = plan_pages(groups, capacity - 9, penalties)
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
