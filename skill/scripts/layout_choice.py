"""Compare at most two Word layouts of identical verified Solar events."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from compose import ROOT, here, read, sha


def penalty(pagination):
    """Prefer coherent comparisons, then avoid extra pages and excess bottom gaps."""
    count = len(pagination["pages"])
    if not 1 <= count <= 20:
        return (1, 0, 0, 0, 0)
    advice = pagination.get("layout_advice", [])
    breaks = sum(a["kind"] in {"linked_displays_split", "closing_decision_split",
                               "interpretation_on_next_page", "no_following_prose", "table_continues"} for a in advice)
    tail = any(a["kind"] == "sparse_reference_tail" for a in advice)
    gaps = sum(max(0, row["bottom_whitespace_mm"] - 45)
               for row in pagination.get("page_metrics", [])[:-1])
    # A continuation is less disruptive than a detached caption or an empty
    # half-page. Use it to break ties, never to demand a new manuscript.
    continues = sum(a["kind"] == "interpretation_continues" for a in advice)
    return (0, breaks, count, int(tail), round(gaps + 5 * continues, 1))


def _compare(job, folder, inspect, check):
    import complete_run
    import evidence_gate
    subprocess.run([sys.executable, "-B", "-X", "utf8", str(here/"render.py"),
                    str(job), "--complete", "--layout-output", str(folder)],
                   cwd=ROOT, env={**os.environ, "DM_LAYOUT_COMPACT":"1"},
                   check=True, timeout=75, capture_output=True)
    # No new model calls. Exact text, table rows, captions and image digests must survive.
    (folder/"evidence-review.json").write_bytes((job/"evidence-review.json").read_bytes())
    evidence_gate.verify_render(folder, complete_run.preview_events(job))
    inspect(folder)
    check(folder, folder/"pending.docx")
    return json.loads(read(folder/"pagination.json"))


def _adopt(job, folder):
    """Swap only layout products. Roll back a partial swap on e.g. a locked file."""
    products = {"render.json", "page-inspection.json", "pagination.json", "editorial-review.json",
                "evidence-review.json", "pending.docx", "pages.png"}
    products.update(p.name for root in (job, folder) for p in root.glob("page[0-9]*.png"))
    # The pre-inspection draft remains byte-identical and independently recoverable.
    meta = json.loads(read(folder/"render.json"))
    if meta["sha256"] != sha(folder/"pending.docx"):
        raise ValueError("Alternative layout changed after inspection")
    meta["standard_sha256"] = sha(job/"pending.docx")
    (folder/"render.json").write_text(json.dumps(meta, indent=2),encoding="utf8")
    backup = folder/"original"
    backup.mkdir()
    moved, installed = [], []
    try:
        for name in sorted(products):
            if (job/name).exists():
                (job/name).replace(backup/name)
                moved.append(name)
            if (folder/name).exists():
                (folder/name).replace(job/name)
                installed.append(name)
    except OSError:
        for name in reversed(installed):
            (job/name).replace(folder/name)
        for name in reversed(moved):
            (backup/name).replace(job/name)
        raise


def inspect_with_fallback(job, inspect, check):
    overflow = None
    try:
        inspect(job)
    except RuntimeError as exc:
        if "exceeds the 20-page maximum" not in str(exc):
            raise
        overflow = exc
    original = json.loads(read(job/"pagination.json"))
    if not overflow and not original.get("layout_advice"):
        return
    if original.get("sha256") != sha(job/"pending.docx"):
        raise ValueError("Page measurements do not match the inspected document")
    # Limit the optional optimization to one local pass, even on an inspection retry.
    marker = job/"layout-choice.json"
    if marker.exists():
        if overflow:
            raise overflow
        return
    selected = False
    try:
        result = {"selected":"standard", "standard":penalty(original)}
        marker.write_text(json.dumps(result), encoding="utf8")
        with TemporaryDirectory(dir=job, prefix="layout-") as tmp:
            folder = Path(tmp)
            alt = _compare(job, folder, inspect, check)
            result["compact"] = penalty(alt)
            if (result["compact"] < result["standard"] and
                    len(alt["pages"]) <= len(original["pages"])):
                _adopt(job, folder)
                selected = True
                result["selected"] = "compact"
        marker.write_text(json.dumps(result), encoding="utf8")
    except (OSError, ValueError, TypeError, RuntimeError, KeyError, subprocess.SubprocessError) as exc:
        print("Optional layout comparison unavailable:", type(exc).__name__)
    if overflow and not selected:
        raise overflow
