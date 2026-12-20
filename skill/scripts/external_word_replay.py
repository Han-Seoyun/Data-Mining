"""Replay one Solar draft outside the OMX sandbox when only Word logon failed.

This helper never authors or corrects text.  It accepts only a completed Solar
job whose single blocking problem is the known Word desktop-session boundary,
runs the local replay path once, and atomically replaces the newly delivered
review copy after the replay has produced a digest-verified approved document.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
import re


WORD_LOGON_FAILURE = "Word automation logon session unavailable"
REVIEW_NAME = re.compile(
    r"^Reproduction_[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{2}-[0-9]{2}-[0-9]{2}_[0-9]{6}"
    r"_Solar_Mini_4[.]5_MAX(?:_CheckConclusion)?_Review[.]docx$"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_state(job: Path) -> dict:
    return json.loads((job / "completion.json").read_text(encoding="utf8"))


def eligible(job: Path, delivered: Path) -> bool:
    """Require the exact recoverable state and bind it to the delivered copy."""
    if not job.is_dir() or not delivered.is_file() or delivered.suffix.lower() != ".docx":
        return False
    try:
        state = read_state(job)
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return False
    if not isinstance(state, dict) or not isinstance(state.get("draft_hashes"), dict):
        return False
    problems = state.get("problems")
    if state.get("status") != "review_only" or not isinstance(problems, list) or not problems:
        return False
    if any(not isinstance(item, dict) for item in problems):
        return False
    problem = problems[-1]
    attempt = problem.get("attempt")
    if type(attempt) is not int or attempt not in (1, 2, 3):
        return False
    same_attempt = [item for item in problems if item.get("attempt") == attempt]
    if len(same_attempt) != 1 or any(
            not isinstance(item.get("attempt"), int) or item["attempt"] > attempt
            for item in problems):
        return False
    if problem.get("stage") != "inspection":
        return False
    reason = str(problem.get("reason", ""))
    prefix = "Word page inspection failed:"
    if not reason.startswith(prefix):
        return False
    try:
        page_state = json.loads(reason[len(prefix):].strip())
    except (TypeError, ValueError, json.JSONDecodeError):
        return False
    if (not isinstance(page_state, dict) or page_state.get("word_layout") != "unavailable" or
            page_state.get("reason") != WORD_LOGON_FAILURE):
        return False
    if (job / "report.docx").exists():
        return False
    draft_name = f"review-only-{attempt}.docx"
    draft_digest = state.get("draft_hashes", {}).get(draft_name)
    if not isinstance(draft_digest, str) or page_state.get("sha256") != draft_digest:
        return False
    accepted = {draft_digest}
    if (state.get("review_source") == draft_name and state.get("review_layout") == "compact"
            and isinstance(state.get("review_delivery_sha256"), str)):
        accepted.add(state["review_delivery_sha256"])
    return sha256(delivered) in accepted


def approved_output(job: Path) -> Path:
    state = read_state(job)
    output_name = state.get("output") if isinstance(state, dict) else None
    if output_name != "report.docx":
        raise ValueError("Unsafe replay output name")
    output = job / output_name
    expected = state.get("sha256")
    if state.get("status") != "passed" or output.name != "report.docx" or not output.is_file():
        raise ValueError("Replay did not produce an approved report")
    if not isinstance(expected, str) or sha256(output) != expected:
        raise ValueError("Replay report digest mismatch")
    return output


def replace_delivery(delivered: Path, approved: Path) -> Path:
    """Keep one output and restore the explicit Review file on any failure."""
    report_dir = delivered.parent
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S_%f")
    target = report_dir / f"Reproduction_{stamp}_Solar_Mini_4.5_MAX.docx"
    temporary = report_dir / f".{uuid.uuid4().hex}.approved.tmp"
    backup = report_dir / f".{uuid.uuid4().hex}.review-backup"
    if target.exists():
        raise FileExistsError("Approved delivery target already exists")
    try:
        with approved.open("rb") as source, temporary.open("xb") as destination:
            shutil.copyfileobj(source, destination)
        if sha256(temporary) != sha256(approved):
            raise ValueError("Approved-copy digest mismatch")
        # Keep the explicit Review name recoverable until the approved copy is
        # safely placed.  Any exception restores that original path and content.
        delivered.replace(backup)
        os.replace(temporary, target)
        if sha256(target) != sha256(approved):
            raise ValueError("Final delivery digest mismatch")
        backup.unlink()
        return target
    except Exception:
        target.unlink(missing_ok=True)
        if backup.exists():
            os.replace(backup, delivered)
        raise
    finally:
        temporary.unlink(missing_ok=True)


def recover(job: Path, delivered: Path, pipeline: Path, run=subprocess.run) -> Path:
    job = job.resolve()
    delivered = delivered.resolve()
    pipeline = pipeline.resolve()
    root = pipeline.parents[2] if len(pipeline.parents) > 2 else None
    expected_pipeline = None if root is None else (root / "skill" / "scripts" / "pipeline.py").resolve()
    if (expected_pipeline is None or pipeline != expected_pipeline or
            delivered.parent != (root / "report").resolve() or
            not REVIEW_NAME.fullmatch(delivered.name) or
            not job.name.startswith("solar-reproduction-")):
        raise ValueError("Unsafe external Word replay path")
    if not eligible(job, delivered):
        raise ValueError("Job is not eligible for external Word replay")
    if not pipeline.is_file() or pipeline.name != "pipeline.py":
        raise FileNotFoundError("Pipeline entry point missing")
    environment = dict(os.environ)
    environment.pop("UPSTAGE_API_KEY", None)
    original_digest = sha256(delivered)
    result = run(
        [sys.executable, "-B", "-X", "utf8", str(pipeline), "replay", str(job)],
        cwd=pipeline.parents[2],
        env=environment,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(f"External Word replay exited {result.returncode}")
    if sha256(delivered) != original_digest:
        raise ValueError("The review copy changed during inspection")
    return replace_delivery(delivered, approved_output(job))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", required=True, type=Path)
    parser.add_argument("--delivered", required=True, type=Path)
    parser.add_argument("--pipeline", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        print("Desktop Word replay delivered:", recover(args.job, args.delivered, args.pipeline))
        return 0
    except (OSError, ValueError, TypeError, RuntimeError, json.JSONDecodeError,
            subprocess.SubprocessError) as exc:
        print("Desktop Word replay unavailable:", type(exc).__name__, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
