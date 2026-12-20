"""Last-resort DOCX delivery. Only verified Solar text can enter the manuscript."""
from datetime import datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import re
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED


def manuscript_prefix(raw):
    """Close open containers after the last complete value. Never finish a string."""
    text = re.sub(r"^\s*\x60{3}(?:json)?\s*", "", raw.lstrip("\ufeff"), flags=re.I)
    stack = []
    last = None
    for token in re.finditer(r'"(?:[^"\\]|\\.)*"|[{}\[\]]|"', text):
        value = token[0]
        if value == '"':  # unterminated string
            break
        if value in ("{", "["):
            stack.append("}" if value == "{" else "]")
            continue
        if value in ("}", "]"):
            if not stack or stack.pop() != value:
                break
        elif stack and stack[-1] == "}" and text[:token.start()].rstrip().endswith(("{", ",")):
            continue
        last = token.end(), "".join(reversed(stack))
        if not stack:
            break
    if last is None:
        return {}
    end, suffix = last
    doc = json.loads(text[:end] + suffix)
    return doc if isinstance(doc, dict) else {}


def recovered_blocks(job):
    import complete_run
    import compose

    best = []
    for number in (1, 2, 3):
        folder = job / f"complete-{number}"
        if not (folder / "audit.json").is_file():
            continue
        try:
            prompt, prior = complete_run.repair_for(folder)
            if prior:
                # A patch only has meaning after its exact addresses have verified.
                plan, sections = complete_run.load(folder)
                doc = dict(plan, sections=[dict(info, blocks=items) for info, items in
                                           zip(plan["sections"], sections, strict=True)])
            else:
                raw = compose.verified_raw(folder, "complete", prompt, allow_truncated=True)
                doc = manuscript_prefix(raw)
            blocks = list(read_blocks(doc))
            # A later verified patch supersedes an equally complete earlier draft.
            if blocks and recovery_score(blocks) >= recovery_score(best):
                best = blocks
        except (ValueError, RuntimeError, TypeError, KeyError, OSError, IndexError):
            continue
    return best


def recovery_score(blocks):
    """Prefer a complete closing argument, then core displays and retained prose."""
    import evidence_gate
    import partial
    closing = []
    displays = set()
    for block in blocks:
        if block[0] == "H":
            closing = []
        elif block[0] == "P":
            closing.append(block)
        elif block[0] in ("TABLE", "FIG"):
            displays.add(block[1])
    try:
        evidence_gate.validate_decision(closing)
        decision = True
    except ValueError:
        decision = False
    return decision, len(displays & partial.REQUIRED.keys()), len(blocks)


def read_blocks(doc):
    import compose

    def valid(text):
        return compose.english(text) and not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", text)

    if doc:
        yield ["TITLE", compose.REPORT_TITLE]
    overview = doc.get("overview", [])
    for text in overview if isinstance(overview, list) else [overview]:
        if valid(text):
            yield ["P", text]
    sections = doc.get("sections")
    if not isinstance(sections, list):
        return
    charts, tables = compose.charts(), compose.tables()
    seen = set()
    for section in sections:
        if not isinstance(section, dict) or not isinstance(section.get("blocks"), list):
            continue
        heading = section.get("heading")
        for block in section["blocks"]:
            if not isinstance(block, list) or not block or not all(map(valid, block)):
                continue
            if len(block) == 3 and block[0] in ("FIG", "TABLE"):
                kind, key, _ = block
                if key in seen or (key not in charts and key not in tables):
                    continue
                kind = "TABLE" if key in tables else "FIG"
                block = [kind, key, block[2]]
                if kind == "FIG" and not compose.offered_chart(key):
                    continue
                seen.add(key)
            elif len(block) != 2 or block[0] != "P":
                continue
            if valid(heading):
                yield ["H", heading]
                heading = None
            yield block


def render_recovery(job, blocks, notice):
    import compose
    from manuscript import display_caption
    from docx import Document
    from docx.shared import Mm, Pt
    from docx.image.image import Image

    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin = section.right_margin = Mm(19.5)
    section.top_margin = section.bottom_margin = Mm(18.7)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Calibri", Pt(11)
    normal.paragraph_format.space_before = Pt(3)
    normal.paragraph_format.space_after = Pt(6)
    import generation_record
    generation_record.apply_page_furniture(section)
    doc.add_paragraph().add_run(notice).bold=True
    charts = compose.charts()
    tables = compose.tables() if blocks else {}
    has_manuscript=bool(blocks)
    if not blocks:
        # Only registered, digest-checked source images, never a generated conclusion.
        blocks = [["FIG", key, charts[key]["title"]] for key in
                  ("priority_ranks", "priority_network", "priority_human") if key in charts]
    counts = {"FIG": 0, "TABLE": 0}
    cited = set()
    for block in blocks:
        kind, text = block[0], block[-1]
        if kind in counts:
            key = block[1]
            if kind == "FIG":
                meta = charts[key]
                path = job / "charts" / (key + ".png") if job else None
                if not path or not path.is_file():
                    path = compose.ROOT / meta.get("source", "")
                try:
                    data = path.read_bytes()
                    if sha256(data).hexdigest() != meta["sha256"]:
                        continue
                    image = Image.from_blob(data)
                    width = min(171, 112 * image.px_width / image.px_height)
                    picture = doc.add_paragraph()
                    picture.alignment = 1
                    picture.paragraph_format.keep_with_next = True
                    picture.add_run().add_picture(BytesIO(data), width=Mm(width))
                except Exception:
                    continue  # A single unreadable image cannot discard the text.
            else:
                rows = tables[key]
                table = doc.add_table(rows=0, cols=len(rows[0]))
                table.style = "Table Grid"
                for i, row in enumerate(rows):
                    for cell, value in zip(table.add_row().cells, row):
                        p = cell.paragraphs[0]
                        p.add_run(str(value)).bold = i == 0
                        p.paragraph_format.keep_with_next = i == len(rows) - 1
            counts[kind] += 1
            label = "Figure" if kind == "FIG" else "Table"
            caption = doc.add_paragraph(style="Caption")
            caption.alignment = 1
            caption.paragraph_format.keep_together = True
            visible, marker, path = display_caption(text, key).rpartition("  (Source: ")
            caption.add_run(f"{label} {counts[kind]}. {visible if marker else path}").font.size = Pt(10)
            if marker:
                caption.add_run(marker + path).font.size = Pt(8)
        else:
            p = doc.add_paragraph()
            run = p.add_run(text)
            if kind in ("TITLE", "H"):
                run.bold = True
                run.font.size = Pt(22 if kind == "TITLE" else 16)
                p.paragraph_format.keep_with_next = True
            else:
                p.paragraph_format.line_spacing = Pt(15)
        cited.update(compose.cited_numbers(text))
    if has_manuscript:
        source = None
        if job:
            import complete_run
            source = next((folder for number in (3, 2, 1)
                           if (folder:=job/f"complete-{number}").is_dir()
                           and complete_run.verified_audit(folder)), None)
        for value in generation_record.entries(generation_record.model_for(source)):
            generation_record.append_paragraph(doc,value)
    sources = compose.source_registry()
    if cited & sources.keys():
        doc.add_paragraph().add_run("References").bold = True
        for number in sorted(cited & sources.keys()):
            source = sources[number]
            doc.add_paragraph(f"[{number}] {source['id']} · {compose.reference_label(number,source)}")
    output = BytesIO()
    doc.save(output)
    return output.getvalue()


def plain_document(lines):
    """Minimal Word package even when python-docx could not be bootstrapped."""
    output = BytesIO()
    body = "".join(f'<w:p><w:r><w:rPr><w:sz w:val="22"/></w:rPr><w:t>{escape(text)}</w:t></w:r></w:p>'
                   for text in lines)
    # Keep the minimum package writable if even the layout assets are missing.
    ref=override=rels=""
    assets=Path(__file__).resolve().parents[1]/"assets"
    with ZipFile(output, "w", ZIP_DEFLATED) as package:
        for kind in ("header","footer"):
            try:
                payload=(assets/f"student-{kind}.xml").read_bytes()
            except OSError:
                continue
            rid="rId"+kind.title()
            package.writestr(f"word/{kind}1.xml",payload)
            ref+=f'<w:{kind}Reference w:type="default" r:id="{rid}"/>'
            override+=(f'<Override PartName="/word/{kind}1.xml" ContentType="application/vnd.openxmlformats-'
                       f'officedocument.wordprocessingml.{kind}+xml"/>')
            rels+=(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                   f'relationships/{kind}" Target="{kind}1.xml"/>')
        if rels:
            package.writestr("word/_rels/document.xml.rels",
                f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rels}</Relationships>')
        package.writestr("[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'{override}'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        package.writestr("_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        package.writestr("word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<w:body>{body}<w:sectPr>{ref}<w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="1060" w:right="1106" w:bottom="1060" w:left="1106" w:header="510" w:footer="510" w:gutter="0"/>'
            '</w:sectPr></w:body></w:document>')
    return output.getvalue()


def deliver(job, destination, stage):
    blocks = []
    if job:
        try:
            blocks = recovered_blocks(job)
        except Exception as exc:
            print("Manuscript recovery:", type(exc).__name__)
    status = "Partial" if blocks else "Error"
    notice = (f"{status.upper()} · {stage} · Review required. "
              + ("Conclusions and citations require verification." if blocks else
                 "No verified Solar manuscript was recovered."))
    try:
        data = render_recovery(job, blocks, notice)
    except Exception as exc:
        print("Basic DOCX recovery:", type(exc).__name__)
        data = plain_document([notice] + [block[-1] for block in blocks if block[0] in ("TITLE","H","P")])
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / f"Reproduction_{datetime.now():%Y-%m-%d_%H-%M-%S_%f}_{status}.docx"
    with target.open("xb") as out:
        out.write(data)
    if target.read_bytes() != data:
        raise ValueError("Recovery delivery digest mismatch")
    if job:
        try:
            state_path = job / "completion.json"
            state = json.loads(state_path.read_text(encoding="utf8")) if state_path.is_file() else {}
            state.update(status=status.lower(), delivery=target.name, stage=stage,
                         delivery_sha256=sha256(data).hexdigest())
            import complete_run
            complete_run.record(job, **state)
        except Exception as exc:
            print("Recovery metadata unavailable:", type(exc).__name__)
    print(status.upper(), target, flush=True)
    return 2
