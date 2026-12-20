"""Read one self-contained Solar array per line. No synthesis or text edits."""
import json
import re

LENGTHS = {"TITLE": 2, "SHORT": 2, "OVERVIEW": 2, "H": 2, "P": 2, "FIG": 3, "TABLE": 3}


def _append(doc, row):
    if (not isinstance(row, list) or not row
            or not all(isinstance(x, str) and x.strip() for x in row)
            or LENGTHS.get(row[0]) != len(row)):
        raise ValueError("Expected a complete, typed array of strings")
    kind, text = row[:2]
    sections = doc["sections"]
    if kind in ("TITLE", "SHORT"):
        key = kind.lower()
        if key in doc or doc["overview"] or sections:
            raise ValueError("Duplicate or misplaced running title or title")
        doc[key] = text
    elif kind == "OVERVIEW":
        if sections:
            raise ValueError("Opening paragraph after a section")
        doc["overview"].append(text)
    elif kind == "H":
        if not doc["overview"] or (sections and not sections[-1]["blocks"]):
            raise ValueError("Missing opening paragraph or empty section")
        sections.append({"heading": text, "blocks": []})
    elif sections:
        sections[-1]["blocks"].append(row)
    else:
        raise ValueError("Expected an H record before section content")


def _read_line(line, number, final, recover, repairs):
    try:
        return json.loads(line)
    except json.JSONDecodeError as error:
        if not recover:
            raise
        if not final and line.rstrip().endswith(","):
            row = json.loads(line.rstrip()[:-1])
            action = "remove inter-record comma"
        elif final:
            if error.msg == "Extra data" and line[error.pos:].strip() in ("]", "}"):
                row = json.loads(line[:error.pos])
                action = "remove extra terminal closer"
            elif error.pos == len(line) and line.endswith('"'):
                row = json.loads(line + "]")
                action = "close last paragraph array"
            else:
                raise
            if not (isinstance(row, list) and len(row) == 2 and row[0] == "P"):
                raise
        else:
            raise
        if repairs is not None:
            repairs.append(dict(stage="structure", reason=f"{error.msg} on line {number}", action=action))
        return row


def parse(text, *, prefix=False, recover=False, repairs=None):
    """A damaged interior record never promotes an incomplete draft to complete."""
    doc = {"overview": [], "sections": []}
    text = text.strip()
    # Some clients wrap the sequence in a single legal array of arrays.
    wrapped = bool(re.match(r"\[\s*\[", text))
    if wrapped:
        try:
            rows = json.loads(text)
        except json.JSONDecodeError:
            if prefix:
                return {}
            raise
    else:
        rows = text.split("\n")
    summary_label = False
    for number, line in enumerate(rows, 1):
        if not wrapped and not line.strip():
            continue
        try:
            if wrapped:
                row = line
            else:
                row = _read_line(line, number, number == len(rows), recover, repairs)
            # Tolerate an explicit template heading only at the opening.
            # Keep every Solar paragraph and all subsequent section indices.
            if isinstance(row,list) and len(row)==2 and isinstance(row[1],str):
                if row[0]=="H":
                    summary_label = not doc["sections"] and row[1].strip().casefold()=="summary"
                    if summary_label:
                        continue
                if summary_label and row[0]=="P":
                    row=["OVERVIEW",row[1]]
            _append(doc, row)
        except ValueError as exc:
            if prefix:
                break
            if isinstance(exc, json.JSONDecodeError) and not wrapped:
                offset = sum(len(part)+1 for part in rows[:number-1])
                raise json.JSONDecodeError(exc.msg, text, offset+exc.pos) from exc
            raise ValueError(f"JSON Lines record {number}: {exc}") from exc
    if prefix:
        return doc if doc["overview"] or doc["sections"] else {}
    if not doc["sections"] or not doc["sections"][-1]["blocks"] or doc["sections"][-1]["blocks"][-1][0] != "P":
        raise ValueError("JSON Lines manuscript missing final paragraph")
    return doc
