"""Agent entry point for an explicitly requested, independent Solar MAX run."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime


ROOT = Path(__file__).resolve().parents[2]
PIPELINE = ROOT / "skill" / "scripts" / "pipeline.py"


def deliver(job, destination):
    state = json.loads((job / "completion.json").read_text(encoding="utf8"))
    source = job / "report.docx"
    if state.get("status") != "passed" or state.get("output") != source.name:
        raise ValueError("Only a verified Solar report can be delivered")
    if hashlib.sha256(source.read_bytes()).hexdigest() != state.get("sha256"):
        raise ValueError("Report digest mismatch")
    destination.mkdir(parents=True,exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S_%f")
    target = destination / f"Reproduction_{stamp}_Solar_Mini_4.5_MAX.docx"
    with source.open("rb") as src, target.open("xb") as dst:
        shutil.copyfileobj(src, dst)
    if hashlib.sha256(target.read_bytes()).hexdigest() != state["sha256"]:
        raise ValueError("Delivery digest mismatch")
    return target


def deliver_review(job, destination):
    """Expose only an intact, independently authored draft. Never promote it."""
    state_file=job/"completion.json"
    if not state_file.is_file():
        return None
    state=json.loads(state_file.read_text(encoding="utf8"))
    if state.get("status")!="review_only":
        return None
    import complete_run
    import compose
    import release_review
    import partial
    candidates = []
    for n in (1, 2, 3):
        name=f"review-only-{n}.docx"
        source=job/name
        if name not in state.get("drafts",[]) or not source.is_file():
            continue
        try:
            folder=job/f"complete-{n}"
            plan, sections = complete_run.load(folder)
            digest=compose.sha(source)
            meta=json.loads(compose.read(folder/"render.json"))
            if (digest!=state.get("draft_hashes",{}).get(name) or
                    digest not in (meta["sha256"],meta.get("standard_sha256"))):
                continue
            if any(p["attempt"]==n and p["stage"]=="integrity" for p in state.get("problems",[])):
                continue
        except (ValueError,TypeError,OSError,KeyError,RuntimeError):
            continue
        inspected = any(p["attempt"] == n and p["stage"] == "inspection"
                        for p in state.get("problems", []))
        decision_ok = False
        missing = set(partial.REQUIRED)
        if sections:
            missing.difference_update(b[1] for items in sections for b in items if b[0] != "P")
            decision_ok = not release_review.decision_targets(plan,sections)
        score = (inspected, decision_ok, -len(missing), n)
        candidates.append((score, source, digest))
    if not candidates:
        return None
    score, source, digest = max(candidates)
    # Run only on the chosen full draft, after any Solar correction. Preserve the
    # signed original if Word, the comparison or the integrity check is unavailable.
    folder = job/f"complete-{score[-1]}"
    pending = folder/"pending.docx"
    if pending.is_file() and (folder/"evidence-review.json").is_file():
        try:
            import pipeline
            evidence = json.loads(compose.read(folder/"evidence-review.json"))
            meta = json.loads(compose.read(folder/"render.json"))
            if (evidence.get("status") == "needs_correction" and
                    digest == meta.get("standard_sha256", meta["sha256"]) and
                    compose.sha(pending) == meta["sha256"]):
                pipeline.optimize_review(folder)
                meta = json.loads(compose.read(folder/"render.json"))
                if (meta.get("standard_sha256") == digest and meta.get("layout_mode") == "compact"
                        and compose.sha(pending) == meta["sha256"]):
                    complete_run.record(job, **{**state, "review_layout": "compact",
                        "review_delivery_sha256": meta["sha256"], "review_source": source.name})
                    source, digest = pending, meta["sha256"]
        except (OSError, ValueError, TypeError, KeyError, RuntimeError, ImportError,
                subprocess.SubprocessError) as exc:
            print("Original review draft retained after layout check:", type(exc).__name__)
    destination.mkdir(parents=True,exist_ok=True)
    flag = "" if score[1] else "_CheckConclusion"
    target=destination/f"Reproduction_{datetime.now():%Y-%m-%d_%H-%M-%S_%f}_Solar_Mini_4.5_MAX{flag}_Review.docx"
    with source.open("rb") as src,target.open("xb") as dst:
        shutil.copyfileobj(src,dst)
    if compose.sha(target)!=digest:
        raise ValueError("Review copy digest mismatch")
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true",
                        help="Request a new report via authenticated Upstage Solar Mini 4.5 MAX. May incur charges.")
    args = parser.parse_args(argv)
    job = None
    stage = "input preparation"
    try:
        for name in ("skill", "experiment", "data"):
            if not (ROOT / name).is_dir():
                raise FileNotFoundError(f"Missing input folder: {name}")
        import scratch
        workspace = scratch.configure()
        if args.generate:
            stage = "Python environment"
            import bootstrap
            selected = bootstrap.ensure(workspace)
            if selected.absolute() != Path(sys.executable).absolute():
                forwarded = list(sys.argv[1:] if argv is None else argv)
                result = subprocess.run([str(selected), "-B", "-X", "utf8", __file__, *forwarded],
                                        cwd=ROOT)
                return result.returncode
        job = Path(tempfile.mkdtemp(prefix="solar-reproduction-"))
        print("Work directory:", job, flush=True)
        stage = "pipeline"
        mode = "write" if args.generate else "check"
        result = subprocess.run([sys.executable, "-B", "-X", "utf8", str(PIPELINE), mode, str(job)],
                                cwd=ROOT)
        if not args.generate:
            if not result.returncode:
                print("Offline check passed. No generation requested.")
            return result.returncode
        if not result.returncode:
            stage = "approved document delivery"
            print("Verified report:", deliver(job, ROOT / "report"))
            return 0
    except Exception as exc:
        if not args.generate:
            raise
        print(stage, type(exc).__name__, file=sys.stderr)

    if job:
        try:
            draft = deliver_review(job, ROOT / "report")
            if draft:
                print("REVIEW ONLY. Not approved:", draft, flush=True)
                print("See validation details:", job / "completion.json", flush=True)
                return 2
            state = json.loads((job / "completion.json").read_text(encoding="utf8"))
            if state.get("problems"):
                stage = state["problems"][-1]["stage"]
        except Exception as exc:
            print("Review unavailable:", type(exc).__name__, file=sys.stderr)
    import recovery
    return recovery.deliver(job, ROOT / "report", stage)


if __name__ == "__main__":
    raise SystemExit(main())
