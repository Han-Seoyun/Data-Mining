"""Rebuild in an empty output tree and compare with the frozen analysis manifest."""
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

import matplotlib
import numpy
import pandas
import PIL
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SEEDS = {"candidate_assessment.csv", "literature_evidence.csv", "human_observations.csv"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify():
    manifest = ROOT / "experiment/tables/analysis_manifest.csv"
    with manifest.open(encoding="utf-8-sig") as f:
        expected = {r["relative_path"]: r["sha256"] for r in csv.DictReader(f)}
    errors = []
    for name, value in expected.items():
        path = ROOT / name
        if not path.is_file() or digest(path) != value:
            errors.append("baseline: " + name)
    if errors:
        raise SystemExit("\n".join(errors))
    with tempfile.TemporaryDirectory(prefix="figure-replay-") as temp:
        work = Path(temp)
        for name in expected:
            src = ROOT / name
            if name.startswith("experiment/figures/") or (
                name.startswith("experiment/tables/") and src.name not in SEEDS
            ):
                continue
            dest = work / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        env = dict(os.environ, MPLBACKEND="Agg", MPLCONFIGDIR=str(work / "mpl"))
        subprocess.run([sys.executable, "-B", "-X", "utf8", "skill/scripts/analysis/analyze_data_links.py"],
                       cwd=work, env=env, check=True)
        results = {}
        for folder, suffix, count in [("tables", "csv", 33), ("figures", "png", 14)]:
            prefix = "experiment/" + folder + "/"
            names = {n for n in expected if n.startswith(prefix) and Path(n).name not in SEEDS}
            actual = {p.relative_to(work).as_posix() for p in (work / prefix).glob("*." + suffix)
                      if p.name not in SEEDS | {"analysis_manifest.csv"}}
            if names != actual or len(names) != count:
                errors.append(f"{folder} inventory: {len(names)} expected, {len(actual)} found, diff {names ^ actual}")
            for name in sorted(names & actual):
                path = work / name
                equal = digest(path) == expected[name]
                results[name] = {"sha256_match": equal}
                if suffix == "png":
                    with Image.open(path) as im, Image.open(ROOT / name) as ref:
                        pixels = im.size == ref.size and im.convert("RGBA").tobytes() == ref.convert("RGBA").tobytes()
                        results[name].update(size=im.size, pixels_match=pixels)
                        equal = equal and pixels
                if not equal:
                    errors.append("replay: " + name)
        print(json.dumps(dict(python=platform.python_version(), matplotlib=matplotlib.__version__,
                              numpy=numpy.__version__, pandas=pandas.__version__, pillow=PIL.__version__,
                              manifest_sha256=digest(manifest), results=results, errors=errors), indent=2))
        if errors:
            raise SystemExit(1)


if __name__ == "__main__":
    verify()
