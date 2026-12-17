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
    # A draft that reached page inspection has cleared evidence and integrity.
    # Prefer the newest such correction; otherwise retain the earliest intact
    # draft instead of a later attempt that failed before inspection.
    def priority(n):
        stages={r["stage"] for r in state.get("problems",[]) if r["attempt"]==n}
        inspected="inspection" in stages
        return (inspected, n if inspected else -n)
    for n in sorted((1,2),key=priority,reverse=True):
        name=f"review-only-{n}.docx"
        source=job/name
        if name not in state.get("drafts",[]) or not source.is_file():
            continue
        try:
            folder=job/f"complete-{n}"
            complete_run.load(folder)
            digest=compose.sha(source)
            if digest!=state.get("draft_hashes",{}).get(name) or digest!=json.loads(compose.read(folder/"render.json"))["sha256"]:
                continue
            if any(p["attempt"]==n and p["stage"]=="integrity" for p in state.get("problems",[])):
                continue
        except (ValueError,TypeError,OSError,KeyError):
            continue
        destination.mkdir(parents=True,exist_ok=True)
        target=destination/f"Reproduction_{datetime.now():%Y-%m-%d_%H-%M-%S_%f}_Solar_Mini_4.5_MAX_Review.docx"
        with source.open("rb") as src,target.open("xb") as dst:
            shutil.copyfileobj(src,dst)
        if compose.sha(target)!=digest:
            raise ValueError("Review copy digest mismatch")
        return target
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true",
                        help="Request a new report via authenticated Upstage Solar Mini 4.5 MAX. May incur charges.")
    args = parser.parse_args(argv)
    for name in ("skill", "experiment", "data"):
        if not (ROOT / name).is_dir():
            parser.error(f"Missing input folder: {name}")
    import scratch
    workspace = scratch.configure()
    if args.generate:
        import bootstrap
        selected = bootstrap.ensure(workspace)
        if selected.absolute() != Path(sys.executable).absolute():
            forwarded = list(sys.argv[1:] if argv is None else argv)
            result = subprocess.run([str(selected), "-B", "-X", "utf8", __file__, *forwarded],
                                    cwd=ROOT)
            return result.returncode
    job = Path(tempfile.mkdtemp(prefix="solar-reproduction-"))
    print("Work directory:", job, flush=True)
    mode = "write" if args.generate else "check"
    result = subprocess.run([sys.executable, "-B", "-X", "utf8", str(PIPELINE), mode, str(job)],
                            cwd=ROOT)
    if result.returncode:
        if args.generate:
            draft=deliver_review(job,ROOT/"report")
            if draft:
                print("REVIEW ONLY. Not approved:",draft,flush=True)
                print("See validation details:",job/"completion.json",flush=True)
                return 2
        print("No approved report. Inspect work directory:", job, file=sys.stderr)
        return result.returncode
    if args.generate:
        print("Verified report:", deliver(job, ROOT / "report"))
    else:
        print("Offline check passed. No generation requested.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
